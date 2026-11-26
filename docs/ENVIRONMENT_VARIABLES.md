# Variabili d'ambiente

Elenco completo, ricavato dal codice (ultimo controllo: 2026-11-26, task F7-06). Se aggiungi una variabile, aggiorna questa pagina e il relativo `env.example`.

- **Backend:** letto da `backend/.env` (con `python-dotenv`) oppure dall'ambiente del processo; le variabili già presenti nell'ambiente **vincono** sul file. Modello: [`backend/env.example`](../backend/env.example) (da copiare in `backend/.env`).
- **Frontend:** letto da Create React App **solo all'avvio/build** e incorporato nel bundle (quindi niente segreti). Modello: [`frontend/env.example`](../frontend/env.example) (in locale da copiare in `frontend/.env.development.local`).
- I file `.env` veri non si committano (`.gitignore`); in testing li genera la pipeline Drone dai secret (`.drone.yml`).

## Backend

### Database

| Variabile | Obbligatoria | Default | Letta in | Note |
|---|---|---|---|---|
| `DATABASE_URL_APP` | **sì** | — (errore all'import) | `app/db.py` | URL usato dall'app a runtime. Formato `postgresql+asyncpg://utente:password@host:5432/db`. Caratteri speciali nella password vanno codificati (`@`→`%40`, `#`→`%23`, `:`→`%3A`, `/`→`%2F`, `%`→`%25`). Letta anche dalla migrazione `20260418_add_oauth_tokens_table` per dare i permessi su `oauth_tokens` al ruolo dell'app. |
| `DATABASE_URL_MIGRATIONS` | sì, per `alembic` | — (errore) | `alembic/env.py` | URL con cui Alembic applica le migrazioni (stesso formato). Sui server è un ruolo diverso da quello dell'app; in locale può essere lo stesso URL. Non serve per avviare l'app. |

### Ambiente e sicurezza

| Variabile | Obbligatoria | Default | Note |
|---|---|---|---|
| `ENVIRONMENT` | consigliata | nessuno (= non development) | Unico valore con effetti speciali: `development`. In development: la registrazione **non invia email** e segna l'account come già verificato; nessun vincolo di lunghezza/contenuto sulla password (altrimenti 12-60 caratteri, diversa da nickname ed email); `JWT_SECRET` facoltativo; cookie di auth senza `Domain`, `Secure=false`, `SameSite=lax`. Sui server: `testing`. |
| `JWT_SECRET` | **sì** fuori da development | — | Firma dei JWT. Se vuoto o segnaposto (`...`, `changeme`, `secret`) e `ENVIRONMENT != development` il server **non parte** (`RuntimeError` da `check_required_settings`, chiamata in `server.py`); Alembic e gli script che importano solo i modelli non ne hanno bisogno. Generare con `openssl rand -hex 32`. In development, se manca, si usa un segreto locale fisso. |
| `CORS_ORIGINS` | **sì** per il frontend | vuoto = nessuna origine | Elenco separato da virgole delle origini ammesse (con credenziali), es. `http://localhost:3000`. Niente `*`. Letta in `server.py`. |
| `COOKIE_DOMAIN` | no | nessuno | Dominio del cookie di auth (login Google web), es. `.kranather.eu` quando frontend e API sono su sottodomini diversi. Ignorata in development. |
| `TOKEN_ENCRYPTION_KEY` | sì, se si usa Google | vuoto | Chiave Fernet per cifrare i refresh token OAuth salvati. Se vuota, le operazioni che salvano/leggono token Google falliscono. Generare con `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. |

### URL pubblici

| Variabile | Obbligatoria | Default | Note |
|---|---|---|---|
| `APP_URL` | sì | nessuno | URL del frontend senza `/` finale (es. `http://localhost:3000`). Usato per i redirect (verifica email → `/auth`, login Google) e per i link alle sessioni nel calendario e nel feed ICS. |
| `API_URL` | sì | nessuno | URL pubblico del backend senza `/api` (es. `http://localhost:8001`). Usato per il link di verifica nelle email. |

### Email (Resend)

| Variabile | Obbligatoria | Default | Note |
|---|---|---|---|
| `EMAIL_API_TOKEN` | sì, per inviare email | nessuno | API key di Resend. Se manca l'invio fallisce: la registrazione risponde comunque 200 (errore registrato nel log), il direct-invite ignora l'errore. In development la registrazione non invia nulla. |
| `SENDER_EMAIL_FROM` | sì, per inviare email | nessuno | Mittente (dominio verificato su Resend). Se manca, ogni invio solleva un'eccezione. |
| `TOKEN_EXPIRY_HOURS` | no | `24` | Validità in ore del link di verifica email. |

### Integrazioni

| Variabile | Obbligatoria | Default | Note |
|---|---|---|---|
| `BGG_API_TOKEN` | sì, per BoardGameGeek | vuoto | Token della BGG XML API2. Senza token ricerca e import BGG rispondono con errore "token not configured" (vedi [`BGG_API_SETUP.md`](BGG_API_SETUP.md)). |
| `GOOGLE_CLIENT_ID` | sì, per Google | vuoto | Client OAuth di Google (login web e mobile, Calendar). |
| `GOOGLE_CLIENT_SECRET` | sì, per Google | vuoto | Secret dello stesso client. |
| `GOOGLE_REDIRECT_URI` | sì, per Google | `http://localhost:8000/api/auth/google/callback` | Callback registrata in Google Cloud Console. Attenzione: il default usa la porta 8000, il backend gira sulla 8001 (pulizia prevista in F4-13). |
| `HAVEIBEENPWNED_URL` | no | nessuno | Base URL dell'API Pwned Passwords. Oggi inutilizzata: il controllo è commentato (F6-05). |

### Scheduler delle scadenze

| Variabile | Obbligatoria | Default | Note |
|---|---|---|---|
| `DEADLINE_SCHEDULER_DISABLED` | no | attivo | `1` disattiva lo scheduler che chiude le sessioni scadute. **Mettere `1` quando un backend locale punta a un DB condiviso** (dev/test): altrimenti due scheduler lavorano sulle stesse sessioni. La chiusura avviene comunque alla lettura della sessione. |
| `DEADLINE_SCHEDULER_INTERVAL_SECONDS` | no | `300` | Intervallo del tick; minimo 30, valori non numerici → 300. In testing: 600. |

### Log

| Variabile | Obbligatoria | Default | Note |
|---|---|---|---|
| `LOG_LEVEL` | no | `INFO` | Livello minimo dei log: `DEBUG`, `INFO`, `WARNING`, `ERROR`. Valori sconosciuti → `INFO`. `sqlalchemy` resta comunque a `WARNING`. |
| `SEQ_URL` | no | vuoto = solo console | Server Seq, porta di ingestione: `http://192.168.1.169:5341`. Il backend aggiunge `/ingest/clef`. Dettagli in [`LOGGING.md`](LOGGING.md). |
| `SEQ_API_KEY` | con `SEQ_URL` | vuoto | API key di Seq con il solo permesso `Ingest`. È un segreto: mai nei file committati; in testing è il segreto Drone `SEQ_API_KEY`. Se manca, Seq rifiuta gli eventi (errore su stderr, l'app continua). |
| `SEQ_MIN_LEVEL` | no | `INFO` | Livello minimo degli eventi inviati a Seq (la console segue `LOG_LEVEL`). |
| `APP_VERSION` | no | `dev` | Proprietà `Version` degli eventi. In testing la pipeline scrive il commit (`$DRONE_COMMIT_SHA`). |

### Variabili presenti nel `.env` di Drone ma non lette dal codice

`LOGIN_REDIRECT_URL` (scritta in `.drone.yml`, mai letta). I `DB_*` di `.drone.yml` servono solo a comporre gli URL sopra.

### Solo test

| Variabile | Note |
|---|---|
| `TEST_DATABASE_URL` | Facoltativa: database PostgreSQL esistente per `pytest`, il cui nome **deve** finire in `_test` (le tabelle vengono svuotate a ogni test). Se manca, i test avviano un PostgreSQL incorporato (`pgserver`). `tests/conftest.py` imposta tutte le altre variabili e ignora `backend/.env`. In Drone punta al servizio `postgres-test`. |

## Frontend

| Variabile | Obbligatoria | Default | Note |
|---|---|---|---|
| `REACT_APP_BACKEND_URL` | **sì** | — | URL del backend senza `/api` (es. `http://localhost:8001`). Se manca, tutte le chiamate vanno a `undefined/api/...` e falliscono. |
| `REACT_APP_ENABLE_REGISTRATION` | no | chiusa | Solo `true` mostra il modulo di registrazione. Nota: il backend accetta `POST /api/auth/register` anche quando il modulo è nascosto (Q6). In testing: `false`. |
| `REACT_APP_ENV` | no | nessuna | Etichetta d'ambiente mostrata nell'header (`development` = rossa, `testing` = gialla; altri valori: nessuna). |
| `REACT_APP_IMPORT_POLL_INTERVAL_MS` | no | `5000` | Intervallo di polling dell'import BGG. In testing: `3000`. |
| `REACT_APP_GOOGLE_CLIENT_ID_WEB` | solo Android | vuoto | Client ID web di Google per il Sign-In nativo; letto anche da `capacitor.config.js` durante `npx cap sync`. |

Variabili di build (non dell'app):

- `CI`: Drone la imposta a `true` in ogni step. Con `CI=true` la build di Create React App tratta **ogni warning ESLint come errore** (eccetto quelli delle source map) e Jest gira una volta sola. Lo step `build-apk` la forza a `false`, insieme a `DISABLE_ESLINT_PLUGIN=true`, perché il codice è già controllato da `build-react`.
- `ENABLE_HEALTH_CHECK`: plugin Emergent in `craco.config.js`, da rimuovere in F5-08.
