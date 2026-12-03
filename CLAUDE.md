# CLAUDE.md

Guida per agenti AI che lavorano su questo repository. Le persone trovano le stesse informazioni in [`README.md`](README.md) e [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Progetto

BoardGame Hub: gruppi di gioco, sessioni con votazione di data e gioco, librerie condivise con import da BoardGameGeek, notifiche, Google Calendar e feed ICS. Web app più app Android.

- `backend/`: FastAPI, SQLAlchemy 2 async (asyncpg), Alembic, APScheduler, PostgreSQL 15. Python 3.12.
- `frontend/`: React 19 (Vite + pnpm, Vitest, TypeScript), shadcn/ui, Tailwind; Android con Capacitor 8.
- `cicd/` e `.woodpecker/`: script di deploy (systemd, nginx) e pipeline di produzione Woodpecker ([`docs/PRODUCTION.md`](docs/PRODUCTION.md)). Nel YAML di Woodpecker niente `$`: la logica sta in `cicd/ci/*.sh`.
- `docs/`: documentazione in italiano, derivata dal codice. Indice: [`docs/README.md`](docs/README.md).

**Ambienti** ([`docs/ENVIRONMENTS.md`](docs/ENVIRONMENTS.md)): development (`-dev`, macchina dello sviluppatore), testing (`-test`, CT 171 in LAN, pipeline `.woodpecker/testing.yaml`, [`docs/TESTING_ENV.md`](docs/TESTING_ENV.md)), production (**nessuna desinenza**, pubblico via Cloudflare). Un nome senza desinenza è produzione. La produzione è sul CT 170 (`192.168.1.170`) dietro Cloudflare e Nginx Proxy Manager; la vecchia VM `192.168.1.104` è spenta dal 2026-11-28 e il vecchio Drone è dismesso.

**La documentazione in `docs/archive/` è obsoleta** (parla di MongoDB e Docker): non usarla come fonte.

## Piano di lavoro

Il lavoro in corso è in [`docs/plans/IMPROVEMENT_PLAN.md`](docs/plans/IMPROVEMENT_PLAN.md). Leggi per prima la sezione "Protocollo di ripresa": dice da dove ripartire, come si chiamano i branch e cosa fare a fine task. In sintesi:

- un task = un branch `<tipo>/<ID>-<descrizione>` creato da `development`;
- a fine task: segna il task nel piano, aggiungi la riga al registro, fai il commit e **fermati**: il merge lo fa l'utente in locale;
- mai `git push`, `git merge`, PR o modifiche dirette a `main` o `development`;
- query, migrazioni, prove manuali o operazioni su DB e server le esegue l'utente: proponile in un blocco "⚠️ AZIONE RICHIESTA" (Dove / Quando / Cosa / Risultato atteso). Le query che modificano dati vanno marcate **MODIFICA** e precedute da un backup. Se non serve nulla, scrivi "Nessuna azione richiesta su DB o server.";
- comandi da dare all'utente uno alla volta, non script `.ps1`;
- con l'utente si parla in italiano.

## Comandi

Backend, da `backend/` (Windows: `.\venv\Scripts\python -m ...`):

```
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m mypy app
python -m pytest                 # PostgreSQL incorporato (pgserver), nessun setup
python -m alembic revision --autogenerate -m "..."
python -m uvicorn server:app --reload --port 8001
```

Frontend, da `frontend/`:

```
pnpm install
pnpm start
pnpm typecheck           # tsc --noEmit (TypeScript, F6-03)
pnpm lint                # ogni warning ESLint è un errore, come in CI
pnpm test
pnpm build
```

Script di deploy (`cicd/`), dalla radice in Git Bash; in Woodpecker li controllano gli step `shellcheck` e `bats`, prima di qualsiasi deploy:

```
shellcheck cicd/*.sh cicd/ci/*.sh frontend/scripts/*.sh .githooks/commit-msg cicd/tests/*.bash cicd/tests/*.bats
npx --yes bats@1.11.0 cicd/tests  # systemctl/sudo/pip finti nel PATH (cicd/tests/test_helper.bash)
```

## Architettura in breve

- Router in `backend/app/api/` (HTTP, permessi) → helper e service in `app/helpers/`, `app/services/` → repository in `app/repositories/postgresqldb/` (SQL). I router non importano SQLAlchemy.
- **Una transazione per richiesta** (`get_request_session` in `app/db.py`): tutti i repository di `app/dependencies.py` condividono la sessione, commit alla fine, rollback su qualsiasi eccezione, `HTTPException` compresa. Per scrivere e rispondere con un errore, restituisci la risposta invece di sollevarla. I task in background e il codice fuori dalle richieste usano repository senza sessione (`Postgres*Repository()`, `standalone_*`), che committano a ogni chiamata.
- Le modifiche di gruppi, sessioni e librerie bloccano la riga con `FOR UPDATE` e `populate_existing` (F4-02).
- Membri, inviti, partecipanti e sondaggi sono tabelle (F6-01: `playgroup_members`, `playgroup_invitations`, `session_participants`, `session_polls`, `poll_options`, `poll_votes`); i giochi di una libreria sono ancora un array **JSONB**.
- Gli enum sono salvati per **nome** maiuscolo (`status = 'VOTING'`), i valori dentro il JSONB sono minuscoli (`p->>'status' = 'accepted'`).
- Lo scheduler delle scadenze (`app/services/deadline_scheduler.py`) gira dentro il processo uvicorn: un solo worker.
- Log ([`docs/LOGGING.md`](docs/LOGGING.md)): console + Seq opzionale (`SEQ_URL`), `RequestId` e `UserId` su ogni record della richiesta, pulizia automatica di token ed email. Nel codice: `logger.info("... %(SessionId)s ...", {"SessionId": ...})`, mai f-string, mai dati personali, mai `except Exception: pass`.
- Frontend: route in `src/App.tsx`, autenticazione in `src/contexts/AuthContext.tsx`, client HTTP unico in `src/lib/api.ts` (`api()`, messaggi d'errore con `errorMessage`), logica testabile in `src/lib/`.

Dettagli: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md), [`docs/GAME_SESSIONS.md`](docs/GAME_SESSIONS.md), [`docs/AUTH.md`](docs/AUTH.md).

## Convenzioni

- Conventional Commits in inglese, imposti da `.githooks/commit-msg`. Il prefisso di branch `ci/` non funziona (esiste un branch `ci`): usa `build/`.
- Ogni correzione di bug ha un test che fallisce sul codice vecchio (`git stash push -- app/` per verificarlo).
- Se cambi un modello ORM serve una migrazione: `tests/test_schema_drift.py` esegue `alembic check`.
- Testi dell'interfaccia: mai scritti nei componenti, ma in `frontend/src/i18n/locales/en.json` (lingua di riferimento) e `it.json`; i test girano sempre in inglese (`pnpm i18n:untranslated` elenca i testi rimasti nel codice) ([`docs/I18N.md`](docs/I18N.md)).
- Documentazione in italiano; quando cambi un comportamento, aggiorna il documento di `docs/` che lo descrive.

## Dati sensibili

- **Non leggere né committare i file `.env*`**: le regole di permesso li bloccano. I modelli si chiamano `backend/env.example` e `frontend/env.example`, senza punto iniziale.
- Non chiedere mai segreti o password in chat; niente email o dati personali nei log o nei test.
- I segreti di deploy sono solo nella CI: Woodpecker per la produzione ([`docs/PRODUCTION.md`](docs/PRODUCTION.md)).
