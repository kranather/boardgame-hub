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

Arrivano a Seq i log dell'app (`app.*`), di uvicorn (avvio, arresto, errori), di APScheduler e delle librerie. `sqlalchemy` resta a `WARNING` anche con `LOG_LEVEL=DEBUG`, perché a `INFO` scriverebbe ogni query con i parametri. Il log di accesso di uvicorn (`uvicorn.access`, una riga per richiesta) resta solo sulla console: le richieste le registrerà l'app, con più dettagli (F7-02).

### Cosa arriva a Seq

Ogni evento ha queste proprietà:

| Proprietà | Valore |
|---|---|
| `Application` | `BoardGameHub` |
| `Environment` | `$ENVIRONMENT` (`testing`, `development`, ...) |
| `Version` | `$APP_VERSION` |
| `SourceContext` | nome del logger, es. `app.services.deadline_scheduler` |

I messaggi diventano **modelli**: `logger.info("reconciling %d expired session(s)", 3)` arriva come `reconciling {Arg0} expired session(s)` con `Arg0 = 3`. Seq raggruppa gli eventi con lo stesso modello e permette di filtrare per valore. Per una proprietà con un nome si usa `extra`:

```python
logger.info("session %s closed", session.id, extra={"SessionId": str(session.id)})
```

e in Seq si filtra con `SessionId = '...'`. Gli errori con traceback (`logger.exception`) arrivano con l'eccezione nel campo apposito.

Query utili in Seq:

- `Environment = 'testing' and @Level = 'Error'`: gli errori del server di testing;
- `SourceContext like 'app.services.deadline_scheduler%'`: lo scheduler;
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

Alcuni testi non li scrive il nostro codice: i messaggi delle eccezioni delle librerie, i corpi di errore delle API esterne, il log di accesso di uvicorn. Il log di accesso di uvicorn, per esempio, stampa l'URL completo, e quindi conteneva in chiaro il token di `/api/auth/verify-email?token=…`, quello del feed `/api/calendar/feed.ics?token=…` e il `code` del callback Google.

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
