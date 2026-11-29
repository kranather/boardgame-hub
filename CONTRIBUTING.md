# Contribuire a BoardGame Hub

Come si lavora su questo repository: branch, commit, test e stile. Per avviare il progetto in locale vedi [`docs/LOCAL_SETUP.md`](docs/LOCAL_SETUP.md).

## Branch

| Branch | Ruolo |
|---|---|
| `development` | integrazione: tutto il lavoro entra qui. Distribuirà l'ambiente testing quando sarà ricreato ([`docs/ENVIRONMENTS.md`](docs/ENVIRONMENTS.md)) |
| `main` | stabile; si aggiorna solo da `development` |
| `<tipo>/<ID>-<descrizione>` | un branch per ogni modifica, creato da `development` aggiornato |

Il nome del branch inizia con un tipo dei Conventional Commits (`fix`, `feat`, `docs`, `test`, `refactor`, `chore`, `build`), poi l'ID del task del [piano](docs/plans/IMPROVEMENT_PLAN.md) se esiste, poi una descrizione in kebab-case: `fix/F1-19-former-member-sessions`, `docs/D4-operations`.

Il prefisso `ci/` **non si può usare**: esiste già un branch chiamato `ci`, e git non permette di avere anche `ci/qualcosa`. Per i lavori sulla CI usa `build/`.

Il merge in `development` si fa con `git merge --no-ff <branch>`, così ogni modifica resta raggruppata nella storia.

## Commit

I messaggi seguono [Conventional Commits](https://www.conventionalcommits.org/), in inglese:

```
<tipo>[(<scope>)][!]: <descrizione>

[corpo: perché, non cosa]

[BREAKING CHANGE: ...]
[Nota: frase in italiano per chi usa l'app]
```

- Tipi ammessi: `build`, `chore`, `ci`, `docs`, `feat`, `fix`, `perf`, `refactor`, `revert`, `style`, `test`.
- Lo scope è facoltativo e in minuscolo: `fix(playgroups): ...`.
- L'hook `.githooks/commit-msg` rifiuta i messaggi fuori formato (salta i merge e i `chore(release)` della CI). Si attiva da solo con `yarn install` in `frontend/` (`postinstall` imposta `core.hooksPath`); a mano: `git config core.hooksPath .githooks`.
- Il tipo decide la versione al rilascio: `feat` → minor, `fix`/`perf`/`refactor` → patch, `!` o `BREAKING CHANGE:` a inizio riga → major ([`docs/RELEASE.md`](docs/RELEASE.md)).
- L'oggetto diventa una riga delle note di rilascio per chi sviluppa. Se la modifica si vede nell'app, aggiungi nel corpo una riga `Nota: ...` in italiano, scritta per chi usa l'app ("ora puoi ordinare i giochi per nome"): è l'unico testo che finisce nella parte per gli utenti ([`docs/RELEASE.md`](docs/RELEASE.md#note-di-rilascio)).

## Test e controlli prima del merge

Gli stessi che esegue la pipeline Woodpecker: se falliscono in CI non c'è deploy.

**Backend** (da `backend/`, con il venv attivo e `requirements-dev.txt` installato):

```
ruff check .
mypy app
python -m pytest
```

- `pytest` avvia da solo un PostgreSQL incorporato (`pgserver`); in alternativa `TEST_DATABASE_URL` punta a un DB il cui nome finisce in `_test`. Non serve nessun `.env`.
- `tests/test_schema_drift.py` esegue `alembic check`: se cambi un modello ORM serve una migrazione.

**Frontend** (da `frontend/`):

```
CI=true yarn test --watchAll=false
CI=true yarn build
```

Con `CI=true` ogni warning ESLint è un errore, come nella pipeline. Su Windows lancia questi comandi da Git Bash.

**Script di deploy e rilascio** (dalla radice del repository, in Git Bash; servono solo se tocchi `cicd/`, `frontend/scripts/` o `.githooks/`):

```
python -m pip install shellcheck-py==0.10.0.1
shellcheck cicd/*.sh cicd/ci/*.sh frontend/scripts/*.sh .githooks/commit-msg cicd/tests/*.bash cicd/tests/*.bats
npx --yes bats@1.11.0 cicd/tests
```

- I test `bats` (`cicd/tests/`) eseguono gli script veri con `systemctl`, `sudo`, `python3`, `pip` e `npm` finti nel `PATH`, in un filesystem finto con le cartelle del server: nessun server, nessun root. Ogni chiamata finta finisce in un log che il test controlla.
- I file di `cicd/tests/fixtures/` sono i comandi eseguiti e le unit installate per ogni ambiente. Se cambi apposta il comportamento di uno script, rigenerali con `UPDATE_FIXTURES=1 npx --yes bats@1.11.0 cicd/tests` e rileggi il diff prima del commit.
- Se cambi un comando `sudo` in uno script, aggiorna anche `cicd/sudoers/boardgame-hub`: un test lo controlla, e il file va reinstallato sul server (`docs/DEPLOYMENT.md`, sezione sudoers).
- Su Windows i due test sui permessi del `.env` vengono saltati (NTFS non ha permessi Unix); nella pipeline girano.
- `.gitattributes` tiene gli script in LF anche nelle copie Windows: con CRLF né `bash` né `shellcheck` li leggono.

### Regole per i test

- Ogni correzione di bug ha un test che **fallisce sul codice vecchio** e passa con la correzione. Per verificarlo: `git stash push -- app/` (backend) o `git stash push -- cicd/*.sh` (script), lancia il test, poi `git stash pop`.
- Test backend in `backend/tests/test_<area>.py`, con le factory di `conftest.py`.
- Test frontend accanto al file (`src/lib/foo.test.js`). La logica testabile va in funzioni pure in `src/lib/`, fuori dai componenti.

## Migrazioni

- Si generano da `backend/` con `alembic revision --autogenerate -m "<descrizione>"`; il nome del file segue `AAAAMMGG_<rev>_<slug>`. Rileggi sempre la migrazione generata.
- Le migrazioni sui server le applica solo la pipeline Woodpecker, prima del deploy del codice: devono restare compatibili con la versione precedente del codice per qualche minuto.
- Il DB salva gli enum per **nome** (`'VOTING'`), mentre dentro le colonne JSONB i valori sono minuscoli (`'accepted'`). Dettagli in [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md).

## Stile

**Backend**

- Python 3.12, ruff con le regole predefinite (`backend/ruff.toml`), mypy non strict (`backend/mypy.ini`).
- Livelli: router (HTTP e permessi) → service e helper → repository (SQL). I router non usano SQLAlchemy direttamente. Vedi [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
- I controlli di permesso restituiscono 404 quando la risorsa non deve nemmeno risultare esistente (per esempio il profilo di un utente con cui non condividi un gruppo), altrimenti 403.
- Log: segnaposto con nome e un dizionario (`logger.info("Session %(SessionId)s closed", {"SessionId": ...})`), mai f-string, mai email o token, mai `except Exception: pass`. Lista di controllo in [`docs/LOGGING.md`](docs/LOGGING.md#aggiungere-un-log).

**Frontend**

- React 19 con Create React App + craco, componenti shadcn/ui in `src/components/ui/`, Tailwind.
- ESLint: regole di Create React App più quelle degli hook (`craco.config.js`). Un `eslint-disable` va accompagnato da un commento che dice perché.
- Le chiamate al backend passano da `AuthContext` (`api()`).

**Generale**

- Codice, commenti e messaggi di commit in inglese; documentazione in `docs/` in italiano.
- Commenti solo dove il codice non si spiega da solo, e mai riferimenti temporanei ("fix di ieri").

## Dati sensibili

- I file `.env` non si committano. Per documentare le variabili si aggiornano i modelli `backend/env.example` e `frontend/env.example` e [`docs/ENVIRONMENT_VARIABLES.md`](docs/ENVIRONMENT_VARIABLES.md).
- Mai password, token o email reali nei log, nei test o nella documentazione.
- I segreti di deploy stanno solo nei segreti di Woodpecker.
