# Setup locale

Come avviare backend e frontend sul proprio PC. Comandi per **PowerShell** (Windows); su Linux/macOS cambiano solo i percorsi del venv (`venv/bin/...` invece di `venv\Scripts\...`).

Requisiti: Python 3.12 (come la CI; 3.11 funziona), Node.js 22 e Yarn 1, Git.

## 1. Backend: dipendenze

Da `backend/`:

```powershell
python -m venv venv
.\venv\Scripts\python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` include le dipendenze dell'app (`requirements.txt`), gli strumenti di test e il PostgreSQL portatile usato al punto 2A.

## 2. Database

Lo schema lo crea **sempre Alembic** (punto 3). Scegli una delle tre opzioni.

### 2A. PostgreSQL locale senza installazione (consigliata)

Il pacchetto `pgserver` (dev) contiene i binari di PostgreSQL. I dati stanno in una cartella a tua scelta, fuori dal repository (qui `D:\pg\bgh-local`), sulla porta 5433 per non urtare altre installazioni:

```powershell
$pg = ".\venv\Lib\site-packages\pgserver\pginstall\bin"
& "$pg\initdb.exe" -D D:\pg\bgh-local -U postgres -A trust -E UTF8
& "$pg\pg_ctl.exe" -D D:\pg\bgh-local -o "-p 5433" -l D:\pg\bgh-local\server.log start
& "$pg\createdb.exe" -h 127.0.0.1 -p 5433 -U postgres boardgamehub_local
```

- `initdb` e `createdb` si eseguono una volta sola; `pg_ctl ... start` a ogni riavvio del PC, `pg_ctl -D D:\pg\bgh-local stop` per fermarlo.
- `-A trust` = nessuna password: il server accetta solo connessioni da `localhost`, va bene per un DB di sviluppo.
- URL da usare nel `.env`: `postgresql+asyncpg://postgres@127.0.0.1:5433/boardgamehub_local` (già così in `backend/env.example`).

### 2B. PostgreSQL già installato

Crea un database e un ruolo (con `psql` come superutente), per esempio:

```sql
CREATE ROLE bgh LOGIN PASSWORD 'scegli-una-password';
CREATE DATABASE boardgamehub_local OWNER bgh;
```

In locale lo stesso ruolo può fare sia da utente dell'app sia da utente delle migrazioni. Sui server sono due ruoli diversi, creati con [`database/boardgame_hub.sql`](database/boardgame_hub.sql): procedura e verifica in [`database/README.md`](database/README.md).

### 2C. Database condiviso (`dev` o `test`)

Sul server `192.168.1.106`: `boardgame_hub_dev` con i ruoli `boardgame_hub_app_dev` e `boardgame_hub_migrations_dev` (rinominati il 2026-11-26: prima erano senza `_dev`). Elenco completo in [`database/README.md`](database/README.md).

Possibile per una prova veloce, con tre cautele:

1. `DEADLINE_SCHEDULER_DISABLED=1` nel `.env`: sul server gira già uno scheduler, due scheduler sulle stesse sessioni chiudono e notificano due volte.
2. **Non** lanciare `alembic upgrade` dal PC su `test`: lo fa la pipeline Woodpecker al deploy. Controlla piuttosto che lo schema sia allineato al codice: `SELECT version_num FROM alembic_version;` deve dare la revisione `head` del branch (`alembic heads`).
3. Utenti, gruppi e notifiche creati durante la prova restano nel DB condiviso.

## 3. Backend: configurazione, migrazioni, avvio

```powershell
Copy-Item env.example .env        # poi modifica .env (vedi sotto)
.\venv\Scripts\python -m alembic upgrade head
.\venv\Scripts\python -m uvicorn server:app --reload --port 8001
```

- In `.env` imposta `DATABASE_URL_APP` e `DATABASE_URL_MIGRATIONS` (stesso URL in locale). Le password con caratteri speciali vanno codificate nell'URL (`@`→`%40`, `#`→`%23`, `:`→`%3A`).
- `ENVIRONMENT=development`: la registrazione **non invia email** e attiva subito l'account; nessun vincolo sulla password; `JWT_SECRET` facoltativo.
- Email (Resend), BoardGameGeek e Google restano spenti finché le rispettive variabili sono vuote. Tutte le variabili: [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md).
- `--reload` ricarica i file `.py`, **non** il `.env`: dopo averlo cambiato, ferma (`Ctrl+C`) e riavvia uvicorn.
- Verifica: `curl http://localhost:8001/api/health` → `{"status":"healthy"}`. Documentazione interattiva delle API: `http://localhost:8001/docs`.

## 4. Frontend

Da `frontend/`, in un secondo terminale:

```powershell
yarn install
Copy-Item env.example .env.development.local
yarn start                          # http://localhost:3000
```

Le variabili `REACT_APP_*` si leggono solo all'avvio: dopo una modifica riavvia `yarn start`. Dettagli nel [README del frontend](../frontend/README.md).

## 5. Test e controlli

Gli stessi che esegue la pipeline Woodpecker prima del deploy.

```powershell
# backend (da backend/) — non serve alcun DB: i test avviano un PostgreSQL incorporato
.\venv\Scripts\python -m pytest
.\venv\Scripts\python -m ruff check .
.\venv\Scripts\python -m mypy app

# frontend (da frontend/): test Jest e build come nella pipeline (ogni warning ESLint = errore)
$env:CI = "true"; yarn test --watchAll=false; yarn build; Remove-Item Env:CI
```

Per un solo file di test: `yarn test --watchAll=false src/pages/CreateSessionPage`. Le pagine che leggono con TanStack Query si renderizzano con `renderWithClient` (`src/test-utils.js`): un client nuovo per ogni test, senza ritentativi. Nei test delle pagine, la funzione `api` del finto `AuthContext` deve essere **la stessa a ogni render**, come nell'app: altrimenti la pagina ricarica i dati a ogni render e i test si comportano in modo strano (vedi `CreateSessionPage.test.js`).

In locale, senza `CI`, gli avvisi ESLint compaiono nel terminale di `yarn start` e `yarn build` ma non bloccano nulla. Nella pipeline fermano la build e il deploy: conviene correggerli prima del merge.

I test del backend ignorano `backend/.env` (lo neutralizza `tests/conftest.py`): non toccano mai il tuo database.

## Problemi comuni

| Sintomo | Causa | Soluzione |
|---|---|---|
| `KeyError: 'DATABASE_URL_APP'` all'avvio | manca `backend/.env` o la variabile | copia `env.example` in `.env` |
| `InvalidPasswordError: password authentication failed` | credenziali o host errati, oppure caratteri speciali non codificati | correggi l'URL e **riavvia uvicorn** |
| `RuntimeError: JWT_SECRET is not set` | `ENVIRONMENT` diverso da `development` senza segreto | in locale `ENVIRONMENT=development` |
| Il browser segnala errori CORS | `CORS_ORIGINS` non contiene `http://localhost:3000` | aggiungila e riavvia uvicorn |
| Le chiamate vanno a `.../undefined/api/...` | `REACT_APP_BACKEND_URL` mancante | crea `frontend/.env.development.local` e riavvia `yarn start` |
| Il modulo di registrazione non compare | `REACT_APP_ENABLE_REGISTRATION` non è `true` | impostala e riavvia `yarn start` |
| Warning `Failed to parse source map ... capacitor-google-auth` | source map incomplete della libreria | innocuo, l'app compila (`Compiled with warnings`); in CI viene ignorato |
| In Woodpecker `frontend-build` fallisce con `Treating warnings as errors because process.env.CI = true` | un warning ESLint (es. variabile inutilizzata, dipendenza mancante in `useEffect`) | correggilo (riga indicata nel log); riproducibile in locale con `$env:CI="true"; yarn build` |
| Ricerca/import BGG: "token not configured" | `BGG_API_TOKEN` vuoto | vedi [`BGG_API_SETUP.md`](BGG_API_SETUP.md) |
