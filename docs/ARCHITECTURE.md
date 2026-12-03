# Architettura

Come è fatto BoardGame Hub oggi, ricavato dal codice (task D2, 2026-11-23). I limiti noti rimandano ai task di [`plans/IMPROVEMENT_PLAN.md`](plans/IMPROVEMENT_PLAN.md). Il modello dati è in [`DATA_MODEL.md`](DATA_MODEL.md), le regole delle sessioni in [`GAME_SESSIONS.md`](GAME_SESSIONS.md), l'autenticazione in [`AUTH.md`](AUTH.md), le integrazioni in [`INTEGRATIONS.md`](INTEGRATIONS.md), gli endpoint in [`API.md`](API.md).

## Componenti

```mermaid
flowchart LR
    subgraph Client
        WEB[SPA React<br/>browser]
        APK[App Android<br/>Capacitor]
    end
    subgraph Server["Server applicativo (systemd)"]
        API[FastAPI + uvicorn<br/>porta 8001]
        SCHED[APScheduler<br/>tick scadenze]
    end
    DB[(PostgreSQL 15)]
    BGG[BoardGameGeek<br/>XML API2]
    GOOG[Google OAuth<br/>e Calendar]
    RES[Resend<br/>email]

    WEB -- "HTTPS /api (JWT Bearer o cookie)" --> API
    APK -- "HTTPS /api (JWT Bearer)" --> API
    API --> DB
    SCHED --> DB
    API --> BGG
    API --> GOOG
    API --> RES
    SCHED --> GOOG
```

- **Frontend web** e **app Android** sono lo stesso build React; l'app aggiunge il Google Sign-In nativo e i deep link.
- **Backend**: un solo processo FastAPI (`backend/server.py`) che espone tutto sotto `/api` e, nello stesso event loop, esegue lo scheduler delle scadenze.
- **Calendario**: oltre alla sincronizzazione con Google, ogni utente ha un feed ICS personale (`GET /api/calendars/feed.ics?token=...`) che qualsiasi client calendario può sottoscrivere.

## Backend

### Livelli

```mermaid
flowchart TD
    R["app/api/*_router.py<br/>endpoint + logica di dominio"] --> M["app/models<br/>DTO dell'API (Pydantic)"]
    R --> H["app/helpers, app/services<br/>auth, dedup giochi, Google, email, scheduler"]
    R -- "Depends(get_*_repository)" --> D["app/dependencies.py<br/>factory dei repository"]
    D --> A["app/repositories/abstractions<br/>interfacce"]
    A --> P["app/repositories/postgresqldb<br/>implementazioni"]
    P --> RM["app/repositories/models<br/>DTO del livello DB (Pydantic)"]
    P --> O["app/orm_models<br/>tabelle SQLAlchemy"]
    O --> DB[(PostgreSQL)]
```

| Cartella | Ruolo |
|---|---|
| `app/api/` | 10 router (`auth`, `google_auth`, `users`, `playgroups`, `boardgames`, `library`, `notifications`, `gamesessions`, `bgg`, `calendar`). Oltre alla validazione contengono **logica di dominio** (es. chiusura delle sessioni in `gamesessions_router.py`); l'estrazione in service è F4-03. |
| `app/models/` | Request/response dell'API. |
| `app/repositories/abstractions/` | Interfacce astratte, una per aggregato. |
| `app/repositories/postgresqldb/` | Implementazioni PostgreSQL; traducono tra ORM e DTO del livello DB. |
| `app/repositories/models/` | DTO del livello DB, inclusa la forma delle colonne JSONB. |
| `app/orm_models/` | Tabelle SQLAlchemy 2 (`Mapped[...]`), fonte per `alembic check`. |
| `app/helpers/` | Autenticazione (`helper_user_service.get_current_user`), hash password e JWT (`helper_service`), deduplica giochi, Google OAuth e Calendar, cifratura token. |
| `app/services/` | Invio email (Resend), scheduler delle scadenze, `game_session_service.py` (regole delle sessioni: conteggio dei voti, chiusura, spareggio, notifiche, sincronizzazione del calendario; lo usano router, scheduler, uscita da un gruppo e cancellazione dell'account) e `account_deletion.py`. |
| `alembic/versions/` | Migrazioni; lo schema si crea solo da qui. |

### Sessioni del database

`app/db.py` crea un engine asincrono (asyncpg, pool 10 + 20) e due modi di aprire una transazione (F4-01):

- **`get_request_session`**, dipendenza FastAPI: **una sessione, e quindi una transazione, per richiesta**. Le funzioni di `app/dependencies.py` passano questa sessione a ogni repository, e FastAPI risolve la dipendenza una sola volta per richiesta: tutti i repository di un endpoint lavorano nella stessa transazione. Commit alla fine; **qualsiasi eccezione, `HTTPException` compresa, annulla tutte le scritture della richiesta**. Un flusso a più passi (registrazione: utente + libreria; eliminazione di un gruppo con le sue sessioni; voto + chiusura + notifiche) viene quindi salvato tutto o niente (`tests/test_unit_of_work.py`). Per scrivere e rispondere comunque con un errore bisogna restituire la risposta invece di sollevarla: è il caso di `verify-email` con link scaduto, che cancella il token e risponde 410.
- **`get_db_session()`**, context manager: commit all'uscita, rollback su eccezione. Lo usano lo scheduler (una transazione per ogni sessione chiusa, così un errore non annulla le altre) e i repository **senza sessione**.

I repository (`app/repositories/postgresqldb/base.py`) funzionano in due modi: `Repo(session)` lavora nella transazione ricevuta e fa solo `flush` alla fine di ogni metodo, così le violazioni di vincoli emergono nel metodo che le causa; `Repo()` apre e committa una transazione per ogni chiamata. Il secondo modo serve a ciò che gira fuori da una richiesta o dopo la sua fine: i task in background (che ricevono i repository da `standalone_*` in `app/dependencies.py`), il job di import BGG, lo scheduler per le chiamate a Google Calendar dopo il commit, i test.

FastAPI 0.110 esegue il commit dopo che l'endpoint ha restituito la risposta e **prima di inviarla**: il client non riceve mai un successo per dati che non sono stati salvati. Le chiamate esterne fatte dentro l'endpoint, invece, non si annullano: un'email inviata durante la registrazione parte anche se poi il commit fallisce.

Alcune mutazioni read-modify-write sulle colonne JSONB bloccano la riga con `SELECT ... FOR UPDATE`, e il blocco dura **fino alla fine della richiesta**. La lettura bloccata usa `populate_existing`, così lavora sul contenuto attuale della riga anche se la stessa richiesta l'aveva già letta prima. Sono bloccate **tutte** (F4-02): in `postgres_gamesessions_repository.py` ogni metodo che modifica una sessione (voti, risposte dei partecipanti, ritiro, opzioni dei poll, chiusura, annullamento), in `postgres_playgroups_repository.py` membri, inviti, ruoli, colori ed eliminazione del gruppo (blocca la riga del gruppo: le regole sull'intero gruppo, come l'ultimo admin o un codice usato una volta sola, valgono anche con richieste simultanee; dal F6-01a membri e inviti sono righe di tabelle e si modificano con l'ORM), in `postgres_user_libraries_repository.py` aggiunta, rimozione e visibilità dei giochi. Due richieste sulla stessa riga vanno quindi una dopo l'altra e nessuna perde la modifica dell'altra. La risposta a un invito usa invece un `UPDATE` condizionale atomico. Il blocco serializza anche chi cambia lo stato di una sessione mentre un altro vota: il secondo aspetta, di solito per pochi millisecondi.

### Autenticazione

- `get_current_user` accetta il JWT dall'header `Authorization: Bearer` **oppure** dal cookie HttpOnly `auth_token`; se ci sono entrambi vince l'header.
- Email e password: sul web `POST /api/auth/login` con `X-Auth-Mode: cookie` imposta il cookie HttpOnly e non restituisce il token (F5-10); senza l'header (app Android) restituisce il JWT nel corpo e il frontend lo salva in `localStorage` e lo manda come Bearer.
- Google web: redirect OAuth gestito dal backend, che alla fine imposta il cookie `auth_token` (con `COOKIE_DOMAIN`, `Secure`, `SameSite=None` fuori da development) e rimanda al frontend.
- Google Android: l'app invia l'`id_token` nativo a `POST /api/auth/google/mobile` e riceve il JWT nel corpo.
- JWT HS256 firmati con `JWT_SECRET`, validità 24 ore. Dettagli in [`AUTH.md`](AUTH.md).

### Flusso di una richiesta (esempio: voto sulla data)

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant R as gamesessions_router.vote_date
    participant GS as GameSessionsRepository
    participant PG as PlaygroupRepository
    participant BT as BackgroundTasks
    FE->>R: POST /api/gamesessions/{id}/vote/date (Bearer)
    R->>R: get_current_user (JWT)
    R->>GS: get_by_id
    R->>R: partecipante accettato? membro del gruppo? sessione in voting?
    R->>GS: replace_session_date_votes (FOR UPDATE)
    R->>R: game_session_service.check_and_close_session (può chiudere / tie_break / annullare)
    R->>BT: riconciliazione Google Calendar dei partecipanti
    R->>R: commit della transazione della richiesta (rollback se qualcosa è fallito)
    R-->>FE: 200 {"message": "Vote recorded"}
    BT->>BT: upsert / delete eventi (dopo la risposta)
```

### Lavoro in background

| Meccanismo | Cosa fa | Limiti |
|---|---|---|
| `BackgroundTasks` di FastAPI | Dopo ogni modifica di una sessione, aggiorna o rimuove gli eventi Google Calendar dei partecipanti, dopo aver risposto al client. Usano repository senza sessione: quella della richiesta è già chiusa. | Nessun retry; errori solo nel log. |
| APScheduler (`app/services/deadline_scheduler.py`) | Ogni `DEADLINE_SCHEDULER_INTERVAL_SECONDS` chiude le sessioni in `voting` con scadenza passata e sincronizza il calendario. Disattivabile con `DEADLINE_SCHEDULER_DISABLED=1`. | Presuppone **un solo worker** (F4-12). Come ripiego, la chiusura avviene anche alla lettura della sessione. |
| `asyncio.create_task` (`bgg_router.py`) | Import asincrono della collezione BGG; lo stato del job è nella tabella `import_jobs` (F4-06), salvato dopo ogni blocco di 20 giochi, e il frontend lo legge in polling. Il riferimento al task è tenuto in `_running_imports`. | Il task vive nel processo: a un riavvio si interrompe, e all'avvio il job rimasto `running` diventa `error` con un messaggio (`mark_interrupted_imports`): l'utente lo vede e lo rilancia. |
| `asyncio.to_thread` (`email_services.py`) | Le email (Resend, client sincrono) si inviano in un thread: la richiesta aspetta l'esito ma l'event loop resta libero (F4-07). | Il client Resend non ha un timeout impostato da noi: un Resend lento tiene occupata solo la richiesta che sta inviando. |

### Un solo worker

Il backend deve girare con **un solo worker** uvicorn: `backend.service` non passa `--workers` e non va aggiunto (F4-12). Con più worker si rompono tre cose, perché vivono nella memoria del processo:

| Cosa | Dove | Cosa succederebbe con più worker |
|---|---|---|
| Scheduler delle scadenze | `deadline_scheduler.py` (APScheduler) | ogni worker avrebbe il suo: lo stesso tick girerebbe più volte insieme, con sessioni chiuse due volte e notifiche doppie |
| Limiti di frequenza (login, registrazione, inviti) | `rate_limit.py`, `_last_verification_sent` | ogni worker conta per conto suo: il limite effettivo diventa N volte più alto |
| Import della collezione BGG | il task in `bgg_router.py` (lo **stato** è in `import_jobs`, F4-06) | lo stato si legge da qualsiasi worker; ma all'avvio un worker segnerebbe come interrotti gli import ancora vivi negli altri (`mark_interrupted_imports`) |

Gli altri read-modify-write sono già sicuri: i `FOR UPDATE` sui JSONB (F4-02) sono nel database e valgono per tutti i worker. Finché c'è un solo utente non serve altro. Se un giorno servissero più worker: per lo scheduler si userebbe un advisory lock Postgres (`pg_try_advisory_lock`) all'inizio del tick, per i limiti una tabella o una cache condivisa, per l'import un controllo dell'ultimo aggiornamento al posto del segno all'avvio.

### CORS

`server.py` ammette solo le origini di `CORS_ORIGINS`, con credenziali (necessarie per il cookie). Le richieste che modificano dati e sono autenticate **solo dal cookie** devono avere l'header `X-Requested-With: BoardGameHub` (`get_current_user`, F4-04; vedi [AUTH.md](AUTH.md#csrf)); il frontend lo aggiunge a ogni chiamata.

Dentro il CORS c'è `RequestLoggingMiddleware`: una riga di log per richiesta, `X-Request-ID` su ogni risposta e il 500 generico per le eccezioni non gestite ([`LOGGING.md`](LOGGING.md)).

## Frontend

| Elemento | Dove | Note |
|---|---|---|
| Routing | `src/App.tsx` | Pubbliche: `/`, `/auth`, `/auth/google` (callback). Protette, dentro `Layout`: `/dashboard`, `/groups`, `/groups/:groupId`, `/sessions`, `/sessions/create`, `/sessions/:sessionId`, `/library`, `/settings`, `/notifications`. |
| Stato di autenticazione | `src/contexts/AuthContext.tsx` | Utente corrente (e il token in `localStorage` solo su Android), `api()` che crea un'istanza axios con `withCredentials`, l'header CSRF e, sul web, `X-Auth-Mode: cookie`. Al caricamento prova sempre `GET /auth/me` (copre il login via cookie). |
| Layout | `src/components/Layout.tsx` | Navigazione, menu utente, notifiche: polling ogni 30 s con TanStack Query, che lo sospende a scheda nascosta e ricarica quando si torna (F5-02). |
| Cache dei dati | `src/lib/queryClient.ts` | TanStack Query (F5-02): un solo `QueryClient`, le chiavi in `queryKeys`. Le pagine leggono con `useQuery` e dopo una modifica invalidano la chiave (`invalidateQueries`). 4xx non si ritenta, 5xx e rete una volta. `AuthContext` svuota la cache a logout e a 401, così il prossimo utente non vede i dati del precedente. |
| Pagine | `src/pages/` | Una per route; le tre più grandi sono scomposte (F5-03…F5-05): creazione sessione (`src/components/create-session/`), dettaglio sessione (`src/components/session-detail/`) e libreria (`src/components/library/`). Ciascuna ha un hook con stato e azioni (`useCreateSessionForm`, `useSessionDetail`, `useLibrary`) e un componente per passo o sezione; la pagina compone. |
| Helper puri | `src/lib/` | Testati con Vitest (giochi disponibili, destinazione delle notifiche, client API, stati delle sessioni). |
| Test delle pagine | `src/pages/*.test.jsx` | React Testing Library e user-event (F5-11): la pagina e i componenti ui veri, l'API finta. Vitest risolve l'alias `@` come Vite (`vite.config.js`); `src/setupTests.js` carica `jest-dom` e i polyfill che servono ai componenti Radix in jsdom. Il primo è il wizard di creazione sessione (`CreateSessionPage.test.jsx`): controlla la richiesta che parte alla fine. |
| Android | `capacitor.config.js`, `src/helpers/` | Google Sign-In nativo, deep link. Dettagli in [`ANDROID.md`](ANDROID.md). |

Ogni pagina chiama l'API con `api()`, che restituisce **un solo client** (`src/lib/api.ts`, F5-01): CSRF, Bearer, chiusura della sessione sul 401 e messaggi d'errore leggibili (`errorMessage`) stanno lì. Non c'è ancora una cache condivisa dei dati (F5-02). I profili di membri e partecipanti arrivano già dentro le risposte di gruppi e sessioni (nickname, avatar, colore: F4-08), e le pagine li usano con `toMember` (`src/lib/members.ts`, F5-06): niente `GET /users/{id}` per persona.

## Ambienti e deploy

| Ambiente | Dove | Note |
|---|---|---|
| Locale | PC dello sviluppatore | [`LOCAL_SETUP.md`](LOCAL_SETUP.md); `ENVIRONMENT=development`. |
| Produzione | CT 170 + DB `boardgame_hub` | Pipeline Woodpecker su `main`, `ENVIRONMENT=production`. |
| Testing | CT 171, solo LAN | [`TESTING_ENV.md`](TESTING_ENV.md). |
| Dev | DB `dev` | Usato da PC per prove e migrazioni manuali. |

La pipeline Woodpecker ([`.woodpecker/production.yaml`](../.woodpecker/production.yaml)) esegue i controlli (ruff, mypy, pytest contro un PostgreSQL usa-e-getta, test Vitest e ESLint del frontend), applica le migrazioni al DB `boardgame_hub`, distribuisce il codice e riavvia il servizio systemd; per il frontend fa bump di versione, build, deploy dei file statici su nginx, APK firmato e release GitHub. Dettagli in [`PRODUCTION.md`](PRODUCTION.md), [`DEPLOYMENT.md`](DEPLOYMENT.md) e [`RELEASE.md`](RELEASE.md).
