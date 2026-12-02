# BoardGame Hub

Web app (e app Android) per organizzare serate di giochi da tavolo tra amici: gruppi di gioco, proposte di sessione con votazione di data e gioco, librerie di giochi condivise con import da BoardGameGeek, notifiche e sincronizzazione con Google Calendar o feed ICS.

## Funzionalità

- **Gruppi**: inviti con codice o diretti (per nickname/email), ruoli admin e membro, colore per membro.
- **Sessioni**: data e gioco fissi oppure messi ai voti; scadenza opzionale; chiusura automatica quando tutti hanno votato o alla scadenza, spareggio deciso da un admin, annullamento.
- **Libreria**: giochi ed espansioni importati da BoardGameGeek, deduplica, giochi disponibili per il gruppo in base ai giocatori.
- **Account**: email e password con verifica, oppure Google (web e Android).
- **Calendario**: eventi su un calendario Google dedicato, oppure feed ICS personale.

## Stack

| Area | Tecnologie |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 async + asyncpg, Alembic, APScheduler |
| Database | PostgreSQL 15 |
| Frontend | React 19 (Create React App + craco), Tailwind CSS, shadcn/ui, axios |
| Mobile | Capacitor 8 (Android), Google Sign-In nativo |
| Integrazioni | BoardGameGeek XML API2, Google OAuth e Calendar, Resend (email) |
| CI/CD | Woodpecker (`.woodpecker/production.yaml`): controlli, migrazioni, deploy (systemd e nginx), APK e release GitHub |

## Avvio rapido

Guida completa, con le opzioni per il database: [`docs/LOCAL_SETUP.md`](docs/LOCAL_SETUP.md).

```powershell
# backend (da backend/)
python -m venv venv
.\venv\Scripts\python -m pip install -r requirements-dev.txt
Copy-Item env.example .env          # poi imposta DATABASE_URL_APP / DATABASE_URL_MIGRATIONS
.\venv\Scripts\python -m alembic upgrade head
.\venv\Scripts\python -m uvicorn server:app --reload --port 8001

# frontend (da frontend/)
yarn install
Copy-Item env.example .env.development.local
yarn start                          # http://localhost:3000
```

Test: `python -m pytest` in `backend/` (avvia da solo un PostgreSQL incorporato) e i test Jest in `frontend/`; comandi completi in [`docs/LOCAL_SETUP.md`](docs/LOCAL_SETUP.md#5-test-e-controlli).

## Struttura

```
backend/    API FastAPI: app/api (router), app/repositories (accesso ai dati), app/services, alembic/ (migrazioni), tests/
frontend/   SPA React e progetto Android (Capacitor)
cicd/       script di deploy richiamati da Woodpecker
docs/       documentazione (indice in docs/README.md)
```

## Documentazione

- [`docs/README.md`](docs/README.md) — indice dei documenti
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — branch, commit, test e stile
- [`CLAUDE.md`](CLAUDE.md) — istruzioni per agenti AI
- [`docs/PRD.md`](docs/PRD.md) — funzionalità, limiti noti, backlog
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — architettura
- [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md) — modello dati
- [`docs/GAME_SESSIONS.md`](docs/GAME_SESSIONS.md) — regole delle sessioni
- [`docs/AUTH.md`](docs/AUTH.md) — autenticazione
- [`docs/INTEGRATIONS.md`](docs/INTEGRATIONS.md) — BGG, Google Calendar, ICS, email
- [`docs/API.md`](docs/API.md) — endpoint e permessi
- [`docs/LOCAL_SETUP.md`](docs/LOCAL_SETUP.md) — setup locale
- [`docs/PRODUCTION.md`](docs/PRODUCTION.md) — produzione: pipeline Woodpecker, CT 170, traffico, segreti
- [`docs/TESTING_ENV.md`](docs/TESTING_ENV.md) — testing: pipeline Woodpecker, CT 171 in LAN, segreti `_TEST`
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — script di deploy sul server
- [`docs/ANDROID.md`](docs/ANDROID.md) — app Android (Capacitor, firma, App Link)
- [`docs/RELEASE.md`](docs/RELEASE.md) — versioni e release
- [`docs/ENVIRONMENT_VARIABLES.md`](docs/ENVIRONMENT_VARIABLES.md) — tutte le variabili d'ambiente
- [`docs/plans/IMPROVEMENT_PLAN.md`](docs/plans/IMPROVEMENT_PLAN.md) — piano di lavoro in corso e convenzioni (un task = un branch, Conventional Commits imposti da `.githooks/commit-msg`)
- API: Swagger su `http://localhost:8001/docs` con il backend avviato

