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
| `app/services/` | Invio email (Resend) e scheduler delle scadenze. |
| `alembic/versions/` | Migrazioni; lo schema si crea solo da qui. |

### Sessioni del database

`app/db.py` crea un engine asincrono (asyncpg, pool 10 + 20) e il context manager `get_db_session()`: commit all'uscita, rollback su eccezione.

**Ogni metodo di repository apre la propria sessione**, quindi la propria transazione. Un endpoint che chiama più metodi (es. registrazione: utente + libreria; voto + chiusura) **non è atomico**: se un passo fallisce, quelli precedenti restano salvati. La sessione per richiesta (Unit of Work) è F4-01.

Solo alcune mutazioni read-modify-write sulle colonne JSONB bloccano la riga con `SELECT ... FOR UPDATE` dentro il metodo: voti su date e giochi, ritiro di un partecipante (`postgres_gamesessions_repository.py`), visibilità di un gioco in libreria. La risposta a un invito usa invece un `UPDATE` condizionale atomico. Le altre (membri e inviti dei gruppi, risposte alle sessioni, opzioni dei poll) possono perdere aggiornamenti concorrenti (F4-02).

### Autenticazione

- `get_current_user` accetta il JWT dall'header `Authorization: Bearer` **oppure** dal cookie HttpOnly `auth_token`; se ci sono entrambi vince l'header.
- Email e password: `POST /api/auth/login` restituisce il JWT nel corpo; il frontend lo salva in `localStorage` e lo manda come Bearer.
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
    R->>R: check_and_close_session (può chiudere / tie_break / annullare)
    R->>BT: riconciliazione Google Calendar dei partecipanti
    R-->>FE: 200 {"message": "Vote recorded"}
    BT->>BT: upsert / delete eventi (dopo la risposta)
```

### Lavoro in background

| Meccanismo | Cosa fa | Limiti |
|---|---|---|
| `BackgroundTasks` di FastAPI | Dopo ogni modifica di una sessione, aggiorna o rimuove gli eventi Google Calendar dei partecipanti, dopo aver risposto al client. | Nessun retry; errori solo nel log. |
| APScheduler (`app/services/deadline_scheduler.py`) | Ogni `DEADLINE_SCHEDULER_INTERVAL_SECONDS` chiude le sessioni in `voting` con scadenza passata e sincronizza il calendario. Disattivabile con `DEADLINE_SCHEDULER_DISABLED=1`. | Presuppone **un solo worker** (F4-12). Come ripiego, la chiusura avviene anche alla lettura della sessione. |
| `asyncio.create_task` (`bgg_router.py`) | Import asincrono della collezione BGG; stato del job in un dizionario in memoria (`_import_jobs`) interrogato dal frontend in polling. | Lo stato si perde al riavvio e non è condiviso tra worker (F4-06). |
| Chiamate sincrone | Le email (Resend) partono dentro la richiesta. | Bloccano l'event loop durante l'invio (F4-07). |

### CORS

`server.py` ammette solo le origini di `CORS_ORIGINS`, con credenziali (necessarie per il cookie). Non c'è protezione CSRF dedicata per le richieste autenticate via cookie (F4-04).

## Frontend

| Elemento | Dove | Note |
|---|---|---|
| Routing | `src/App.js` | Pubbliche: `/`, `/auth`, `/auth/google` (callback). Protette, dentro `Layout`: `/dashboard`, `/groups`, `/groups/:groupId`, `/sessions`, `/sessions/create`, `/sessions/:sessionId`, `/library`, `/settings`, `/notifications`. |
| Stato di autenticazione | `src/contexts/AuthContext.js` | Token in `localStorage`, utente corrente, `api()` che crea un'istanza axios con il Bearer e `withCredentials`. Al caricamento prova sempre `GET /auth/me` (copre il login via cookie). |
| Layout | `src/components/Layout.js` | Navigazione, menu utente, notifiche: polling di quelle non lette ogni 30 s. |
| Pagine | `src/pages/` | Una per route; alcune molto grandi (creazione sessione, dettaglio sessione, libreria: F5-03…F5-05). |
| Helper puri | `src/lib/` | Testati con Jest (giochi disponibili, destinazione delle notifiche). |
| Android | `capacitor.config.js`, `src/helpers/` | Google Sign-In nativo, deep link. Dettagli in [`ANDROID.md`](ANDROID.md). |

Ogni pagina chiama l'API direttamente con `api()`; non c'è cache condivisa né gestione centralizzata del 401 (F5-01, F5-02). I profili dei membri si caricano con una chiamata `GET /users/{id}` per membro (F4-08, F5-06).

## Ambienti e deploy

| Ambiente | Dove | Note |
|---|---|---|
| Locale | PC dello sviluppatore | [`LOCAL_SETUP.md`](LOCAL_SETUP.md); `ENVIRONMENT=development`. |
| Testing | Server applicativo + DB `test` | Pipeline Drone su `development`, `ENVIRONMENT=testing`. |
| Dev | DB `dev` | Usato da PC per prove e migrazioni manuali. |

La pipeline Drone (`.drone.yml`) esegue i controlli (ruff, mypy, pytest contro un PostgreSQL usa-e-getta, test Jest, ESLint durante la build del frontend), applica le migrazioni al DB `boardgame_hub_testing`, distribuisce i `.pyc` compilati con Python 3.12 e riavvia il servizio systemd; per il frontend fa bump di versione, build, deploy dei file statici, APK firmato e release GitHub. Dettagli in [`DEPLOYMENT.md`](DEPLOYMENT.md) e [`RELEASE.md`](RELEASE.md).
