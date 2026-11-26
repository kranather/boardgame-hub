# Log del backend

Dove vanno i log del backend, come si configurano e cosa non ci deve finire mai. Il resto di F7 nel [piano](plans/IMPROVEMENT_PLAN.md) aggiunge il log delle richieste (F7-02) e degli eventi importanti (F7-03).

## Dove vanno (F7-01)

`server.py` chiama all'avvio `configure_logging()` (`app/logging_config.py`):

- **console** sempre, con il formato `data - logger - livello - messaggio`. Sui server la console finisce in journald: `journalctl -u boardgame`;
- **Seq** solo se `SEQ_URL` è impostata: `http://192.168.1.169:5341`, la porta di ingestione ([`infra/SEQ_SETUP.md`](infra/SEQ_SETUP.md)). In testing la pipeline scrive `SEQ_URL` nel `.env` e prende la chiave dal segreto Drone `SEQ_API_KEY`.

| Variabile | Default | Effetto |
|---|---|---|
| `LOG_LEVEL` | `INFO` | livello minimo, per console e Seq |
| `SEQ_URL` | vuoto | server Seq; vuoto = solo console |
| `SEQ_API_KEY` | vuoto | API key con il solo permesso `Ingest` |
| `SEQ_MIN_LEVEL` | `INFO` | livello minimo degli eventi inviati a Seq |
| `APP_VERSION` | `dev` | proprietà `Version`; in testing è il commit del build |

Arrivano a Seq i log dell'app (`app.*`), di uvicorn (avvio, arresto, errori), di APScheduler e delle librerie. `sqlalchemy` resta a `WARNING` anche con `LOG_LEVEL=DEBUG`, perché a `INFO` scriverebbe ogni query con i parametri. Il log di accesso di uvicorn (`uvicorn.access`) è spento: ogni richiesta la registra l'app, con più dettagli (vedi sotto).

### Richieste ed errori non gestiti (F7-02)

`RequestLoggingMiddleware` (`app/request_logging.py`) scrive un evento per ogni richiesta, con il logger `app.requests`:

```
HTTP GET /api/users/{user_id} responded 200 in 12.4 ms
```

| Proprietà | Valore |
|---|---|
| `Method` | metodo HTTP |
| `Path` | **modello** della route (`/api/users/{user_id}`), mai l'URL con id e query string. Per un URL che non corrisponde a nessuna route (404): il percorso senza query |
| `StatusCode` | status della risposta |
| `ElapsedMs` | durata, in millisecondi, compresi gli eventuali `BackgroundTasks` della richiesta |
| `UserId` | solo se la richiesta è autenticata (impostato da `get_current_user`); come `RequestId`, finisce su ogni log della richiesta scritto dopo l'autenticazione |
| `RequestId` | vedi sotto |

- Il livello dipende dallo status: `INFO` per 2xx e 3xx, `WARNING` per 4xx, `ERROR` per 5xx.
- `/api/health` non viene registrata.
- Le richieste preflight `OPTIONS` non vengono registrate: le risponde il middleware CORS, che sta all'esterno.

**`RequestId`**

- È l'header `X-Request-ID` della richiesta, se è un valore sicuro (fino a 64 caratteri tra lettere, cifre, `.`, `_` e `-`); altrimenti viene generato.
- Torna nella risposta come `X-Request-ID`, leggibile anche dal frontend (`expose_headers` del CORS).
- Viene aggiunto a **ogni** log scritto durante la richiesta, compresi gli errori dei service e dei repository. In Seq `RequestId = '...'` mostra tutto quello che è successo in una richiesta.
- Lo scheduler non ce l'ha: non nasce da una richiesta. L'import BGG in background (`asyncio.create_task`) invece eredita il contesto della richiesta che l'ha avviato, quindi i suoi log hanno il `RequestId` e lo `UserId` di quella richiesta.

**Errori non gestiti.** Un'eccezione che nessuno gestisce viene registrata **una volta**, a livello `ERROR`, con il traceback e il `RequestId`: `Unhandled error on GET /api/auth/me`. Poi riceve la stessa risposta di prima, `500 Internal Server Error` in testo semplice, con gli header CORS, così il browser vede la risposta invece di un errore CORS. uvicorn non vede più l'eccezione, quindi non ne scrive una seconda copia senza `RequestId`. La transazione della richiesta viene comunque annullata (`get_request_session`).

### Cosa arriva a Seq

Ogni evento ha queste proprietà:

| Proprietà | Valore |
|---|---|
| `Application` | `BoardGameHub` |
| `Environment` | `$ENVIRONMENT` (`testing`, `development`, ...) |
| `Version` | `$APP_VERSION` |
| `SourceContext` | nome del logger, es. `app.services.deadline_scheduler` |

I messaggi diventano **modelli**: `logger.info("reconciling %d expired session(s)", 3)` arriva come `reconciling {Arg0} expired session(s)` con `Arg0 = 3`. Seq raggruppa gli eventi con lo stesso modello e permette di filtrare per valore.

**Come si scrive un log nel codice** (F7-03): segnaposto con nome e un dizionario, così ogni valore diventa una proprietà con un nome. I valori che non stanno nel messaggio vanno in `extra`:

```python
logger.info(
    "Game session %(SessionId)s closed (%(Trigger)s)",
    {"SessionId": str(session_id), "Trigger": "deadline"},
    extra={"BoardgameId": str(final_game)},
)
```

In Seq arriva `Game session {SessionId} closed ({Trigger})`, e si filtra con `SessionId = '...'`. Niente f-string: il modello cambierebbe a ogni evento e i valori non sarebbero proprietà. Gli errori con traceback (`logger.exception`) arrivano con l'eccezione nel campo apposito.

**Nomi delle proprietà sugli utenti**

| Proprietà | Significato |
|---|---|
| `UserId` | l'utente che ha fatto la richiesta (aggiunto in automatico) |
| `TargetUserId` | l'utente di cui parla l'evento, se può essere un altro: partecipante, account del login fallito, proprietario del calendario Google |
| `RecipientId` | il destinatario di un'email |

Un `extra` con una chiave già presente sul record (per esempio `UserId` durante una richiesta) fa fallire la chiamata di log: per questo esistono i nomi della tabella.

### Eventi nei punti critici (F7-03)

| Area | Eventi (modello del messaggio) | Livello |
|---|---|---|
| Sessioni (`app.api.gamesessions_router`) | `Game session {SessionId} closed ({Trigger})`: `all voted`, `deadline` o `forced by admin`, con `BoardgameId`; `... moved to tie-break` (`DateTie`, `GameTie`, `DeadlineExpired`); `... cancelled: nobody accepted`; `... cancelled by {By}` (`creator` o `group admin`) | INFO |
| Scheduler (`app.services.deadline_scheduler`) | `reconciling {Expired} expired session(s)`; a fine giro `tick done, {Closed} closed, {TieBreak} tie-break, {Cancelled} cancelled, {Unchanged} unchanged, {Failed} failed`; `reconcile failed for session {SessionId}` con traceback; `calendar sync failed for user {TargetUserId}, session {SessionId}` | INFO / ERROR |
| Login (`app.api.auth_router`) | `Login failed: {Reason}`: `unknown user`, `wrong password`, `email not verified`, con `TargetUserId` se l'account esiste. Mai l'identificativo digitato | WARNING |
| Email (`app.services.email_services`) | `Email {EmailType} sent` (`welcome`, `group_invite`, `group_invite_response`); `Email {EmailType} to user {RecipientId} failed` e `Failed to send verification email`, con traceback. Mai l'indirizzo | INFO / ERROR |
| Import BGG (`app.api.bgg_router`) | `BGG import job started for user {UserId}`; `... done: {Total} found, {Imported} imported, {Skipped} skipped, {Errors} errors`; `... failed` con traceback; per gioco `game {BggId} skipped/missing`; `batch of {Count} games failed` con `BggIds`. Mai lo username BGG | INFO / WARNING / ERROR |
| Google Calendar (`app.helpers.google_calendar_service`) | `Google Calendar {Operation} failed for user {TargetUserId}: HTTP {StatusCode}` con `Response` (primi 500 caratteri) e `SessionId`; `Google Calendar disconnected for user {TargetUserId}`; `Google refresh token rejected ...`; `transport error on {Method}` (senza URL, che contiene l'id del calendario) | INFO / WARNING |
| Feed ICS (`app.api.calendar_router`) | `ICS feed: game {BoardgameId} not loaded` con traceback (l'evento resta nel feed, senza il nome del gioco) | ERROR |

Non ci sono più `except Exception: pass`: le email fallite di inviti e risposte agli inviti erano ignorate in silenzio.

Query utili in Seq:

- `Environment = 'testing' and @Level = 'Error'`: gli errori del server di testing;
- `SourceContext like 'app.services.deadline_scheduler%'`: lo scheduler;
- `SessionId = '<id>'`: la storia di una sessione (chiusura, spareggio, calendario);
- `@MessageTemplate like 'Login failed%'`: i login falliti, raggruppabili per `Reason`;
- `Version = '<commit>'`: cosa è successo dopo un certo deploy.

### Se Seq non risponde

- Gli eventi passano da una coda in memoria (al massimo 10.000) a un thread che li invia a gruppi di 100, con un timeout di 5 secondi. Le richieste dell'app non aspettano mai Seq.
- Se l'invio fallisce (Seq spento, rete, API key sbagliata) gli eventi di quel gruppo si perdono e su stderr, quindi in journald, compare al massimo una riga al minuto: `seq logging: N event(s) not delivered to ...: <motivo>`. Se la coda è piena gli eventi nuovi vengono scartati e contati nella stessa riga.
- La console non dipende da Seq: in journald c'è sempre tutto.
- Allo spegnimento (`lifespan` in `server.py`) gli eventi in coda vengono inviati, aspettando al massimo 5 secondi.

Non si usa `seqlog`. È stato valutato (versione 0.4.3) e scartato per quattro motivi:

- dichiara il supporto fino a Python 3.11;
- invia senza timeout, con una coda senza limite;
- non svuota la coda alla chiusura;
- il suo logger strutturato crea i record da solo, saltando la pulizia descritta sotto.

## Dati personali e segreti (F7-04)

### Mai nei log

| Cosa | Al suo posto |
|---|---|
| password, anche sbagliate | niente: al massimo il motivo del rifiuto |
| token: JWT, verifica email, `calendar_token`, OAuth (`code`, `state`, `id_token`, access e refresh token), API key | niente |
| header `Authorization` e cookie | niente |
| corpo delle richieste e delle risposte | i campi che servono, uno per uno, se non sono tra questi |
| indirizzi email | l'id dell'utente (`UserId`) |

Le regole valgono per il codice che scrive i log: si registra l'id dell'utente, mai l'email, e i valori si passano come parametri (`logger.info("... %s", user.id)`), non dentro una f-string.

### Rete di sicurezza: `app/log_redaction.py`

Alcuni testi non li scrive il nostro codice: i messaggi delle eccezioni delle librerie, i corpi di errore delle API esterne, gli URL registrati da `httpx` e il log di accesso di uvicorn. Il log di accesso di uvicorn, spento da F7-02, stampava l'URL completo, e quindi conteneva in chiaro il token di `/api/auth/verify-email?token=…`, quello del feed `/api/calendars/feed.ics?token=…` e il `code` del callback Google.

Per questo `configure_logging()` chiama `install_log_redaction()`, che sostituisce la fabbrica dei record di `logging`, quindi ogni record viene ripulito **quando nasce**: vale per ogni logger e ogni handler, compreso quello di Seq.

| Trovato nel messaggio, negli argomenti, nel traceback o nello stack | Diventa |
|---|---|
| valore dei parametri `token`, `code`, `state`, `id_token`, `access_token`, `refresh_token`, `client_secret`, `password`, `api_key`, `apikey`, `key` in un URL (`?token=abc`) | `?token=[REDACTED]` |
| `Bearer <token>` | `Bearer [REDACTED]` |
| JWT (`eyJ….….…`), token Google (`ya29.…`, `1//…`) | `[REDACTED]` |
| indirizzi email | `[EMAIL]` |

- Il modello del messaggio resta invariato e ogni argomento viene ripulito singolarmente: il log di accesso di uvicorn mantiene metodo, percorso e status, e Seq continuerà a ricevere modello e proprietà separati.
- Le password non hanno una forma riconoscibile: le protegge solo la regola di non loggare mai i corpi delle richieste.
- Un'eccezione nota: google-auth mette l'intero `id_token` nel messaggio quando il token è malformato. `google_oauth_verifier.py` lo toglie prima di loggare, perché un token malformato non ha la forma di un JWT.
- Chi aggiunge un handler che formatta le eccezioni per conto suo (senza `exc_text`) deve controllare che non scavalchi la pulizia del traceback.

### Test

`backend/tests/test_log_redaction.py`:

- le singole regole di pulizia;
- il log di accesso di uvicorn senza il token;
- i traceback senza email;
- il token Google malformato;
- un flusso completo, cioè registrazione con invio email fallito, nuovo invio, verifica, login sbagliato e riuscito, `GET /api/auth/me`. Al termine controlla che nei log non ci siano la password, il JWT, il token di verifica e l'email.

Per un nuovo punto di log che tocca dati dell'utente, aggiungi un caso a quel file.
