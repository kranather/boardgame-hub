# Deploy

> **La produzione nuova** (CT 170, nginx, Woodpecker, DB `boardgame_hub`) è descritta in [`PRODUCTION.md`](PRODUCTION.md). Questo documento descrive il vecchio server `192.168.1.104` con Drone, che resta come riserva finché la produzione nuova non è verificata (F9-04) e poi verrà dismesso (F9-05). Gli script `cicd/deploy-*.sh` e i test valgono per entrambi.

Come il codice arriva sui server. Tutto è derivato da `.drone.yml` e dagli script in `cicd/`; dove una parte vive fuori dal repository è detto esplicitamente.

Questo documento descrive lo stato attuale. I miglioramenti pianificati (script unificati, rilasci versionati con rollback, controllo di salute, backup prima delle migrazioni, tag solo a build riuscito) sono la fase F8 del [piano](plans/IMPROVEMENT_PLAN.md#f8--pipeline-e-deploy-richiesta-utente-2026-11-25); la migrazione a Woodpecker CI è F9.

## Panoramica

```mermaid
flowchart LR
    dev[branch development su GitHub] -->|build manuale 'custom'| drone[Drone]
    drone -->|pipeline backend-ci| be[192.168.1.104<br/>boardgame.service :8001]
    drone -->|alembic upgrade head| db[(PostgreSQL 192.168.1.106<br/>boardgame_hub_testing)]
    drone -->|pipeline react-cicd| fe[192.168.1.104<br/>boardgame-frontend.service :3000]
    drone -->|tag + release con APK| gh[GitHub Releases]
    proxy[Cloudflare Tunnel<br/>fuori dal repository] --> be
    proxy --> fe
    utenti((browser e app)) -->|api.kranather.eu<br/>boardgamehub.kranather.eu| proxy
```

| Cosa | Dove | Come gira |
|---|---|---|
| Backend | `192.168.1.104:/opt/boardgame-hub/backend/` | unit systemd `boardgame`, `uvicorn server:app` su `0.0.0.0:8001`, utente `boardgame` |
| Frontend web | `192.168.1.104:/opt/boardgame-hub/frontend/` | unit systemd `boardgame-frontend`, `serve` 14.2.4 (`-s . -l 3000`) installato in `/opt/boardgame-hub/deploy/frontend/serve-14.2.4/` |
| Database | `192.168.1.106:5432`, DB `boardgame_hub_testing` | ruoli `boardgame_hub_app_testing` (applicazione) e `boardgame_hub_migrations_testing` (migrazioni) |
| URL pubblici | `https://api.kranather.eu`, `https://boardgamehub.kranather.eu` | tramite Cloudflare Tunnel, descritto sotto |

L'unico ambiente distribuito da Drone si chiama **testing** (`ENVIRONMENT=testing`, `REACT_APP_ENV=testing`, APK `com.boardgame.hub.testing`). Non esiste ancora una pipeline di produzione.

## Come si lancia

Le tre pipeline (`cicd-checks`, `backend-ci` e `react-cicd`) partono **solo** con un evento `custom` sul branch `development`: un push non avvia nulla. `backend-ci` e `react-cicd` aspettano `cicd-checks` e non partono se fallisce.

1. Porta su GitHub quello che vuoi distribuire: `git push origin development`. Drone clona il repository remoto, non la tua copia locale.
2. In Drone apri il repository e premi **New Build**.
3. Branch: `development`. Parametri: nessuno (il filtro `target` nel trigger è commentato, quindi partono sempre entrambe le pipeline).
4. Dopo il build `bump-version` ha aggiunto un commit `chore(release): vX.Y.Z` e un tag su `development`: fai `git pull` in locale prima di creare un nuovo branch.

## Pipeline `cicd-checks`

Controlla gli script di deploy e rilascio prima che qualcosa tocchi il server (F8-02).

| Step | Immagine | Cosa fa |
|---|---|---|
| `shellcheck` | `koalaman/shellcheck-alpine:v0.10.0` | `shellcheck` su `cicd/*.sh`, `frontend/scripts/*.sh`, `.githooks/commit-msg` e sui file dei test |
| `bats` | `bats/bats:1.11.0` | test di `cicd/tests/`: gli script girano con `systemctl`, `sudo`, `python3`, `pip` e `npm` finti, in un filesystem finto con le cartelle del server |

Se fallisce, `backend-ci` e `react-cicd` non partono: niente migrazioni, niente bump di versione, niente deploy. Come lanciare gli stessi controlli in locale è scritto in [`CONTRIBUTING.md`](../CONTRIBUTING.md#test-e-controlli-prima-del-merge).

## Pipeline `backend-ci`

Usa un servizio `postgres-test` (`postgres:15`, credenziali valide solo dentro la pipeline) per i test.

| Step | Immagine | Cosa fa | Se fallisce |
|---|---|---|---|
| `backend-checks` | `python:3.12.3` | venv in `/tmp`, `requirements-dev.txt`, `ruff check .`, `mypy app`, attesa di `postgres-test`, `pytest -q` (incluso `alembic check` contro lo schema ORM, F2-06) | niente migrazioni, niente deploy |
| `backend-ci` | `python:3.12.3` | venv, `requirements.txt`, `compileall -b -f .` (i `.pyc` stanno accanto ai sorgenti), copia in `/deploy` di tutti i `.pyc` e di `requirements.txt`, scrive un `.env` **solo locale allo step** con le due URL del DB, `alembic upgrade head` contro il DB testing | niente deploy |
| `backend-cd` | `debian:12` | SSH su `192.168.1.104`, `rm -rf` e ricreazione della cartella, scrive `/deploy/.env` con la configurazione (sotto) con permessi `600`, `scp` di tutto, copia gli [strumenti di deploy](#strumenti-di-deploy-sul-server) in `/opt/boardgame-hub/deploy/backend/` ed esegue `deploy-backend.sh boardgame /opt/boardgame-hub/backend 8001 boardgame` | — |

Punti da sapere:

- **Sul server vanno solo i `.pyc`**, compilati con Python 3.12: il Python del server (`python3`, usato per il venv) deve essere 3.12, altrimenti i `.pyc` non si caricano. Le migrazioni Alembic non vengono copiate: si applicano solo in CI.
- Le migrazioni girano **prima** del deploy del codice e mentre la versione precedente è ancora attiva: una migrazione deve restare compatibile con il codice vecchio per qualche minuto.
- La cartella viene cancellata prima della copia mentre il servizio è ancora acceso; lo stop avviene dentro `deploy-backend.sh`. C'è quindi un breve disservizio a ogni deploy.
- `deploy-backend.sh <servizio> <cartella> <porta> <utente>` sul server (stessi passi per ogni ambiente):
  1. rimette `.env` a `600` e controlla che `python3` sia **3.12**. Se uno dei due controlli fallisce si ferma **prima** di toccare il servizio, che resta attivo con la versione precedente;
  2. ferma il servizio se la unit è installata (nome completo, `boardgame.service`: un controllo per prefisso trovava anche `boardgame-frontend.service`);
  3. crea il venv e installa `requirements.txt` (serve accesso a internet dal server);
  4. genera la unit dal modello `cicd/systemd/backend.service` e la **installa a ogni deploy**, con `daemon-reload` (F8-04: prima veniva creata solo se mancava, quindi le modifiche non arrivavano mai);
  5. `enable` e `restart`.

  Rifiuta argomenti mancanti o con spazi e caratteri speciali, perché finiscono nella unit e nei comandi `sudo`.
- L'utente `boardgame` deve poter eseguire come root, senza password, i comandi elencati in [`cicd/sudoers/boardgame-hub`](../cicd/sudoers/boardgame-hub) (vedi [sudoers](#sudoers)).

### Configurazione scritta sul server

`backend-cd` genera `/opt/boardgame-hub/backend/.env` (permessi `600`, leggibile solo dall'utente `boardgame` che esegue il servizio: contiene password del DB, `JWT_SECRET` e chiavi Google), letto da `app/config.py` (`load_dotenv` sulla cartella del backend). Valori fissi nel `.drone.yml`: `ENVIRONMENT=testing`, `CORS_ORIGINS`, `APP_URL=https://boardgamehub.kranather.eu`, `API_URL=https://api.kranather.eu`, `GOOGLE_REDIRECT_URI`, `COOKIE_DOMAIN=.kranather.eu`, `SENDER_EMAIL_FROM`, `HAVEIBEENPWNED_URL`, `DEADLINE_SCHEDULER_DISABLED=0`, `DEADLINE_SCHEDULER_INTERVAL_SECONDS=600`, `LOG_LEVEL=INFO`, `SEQ_URL=http://192.168.1.169:5341`, `SEQ_MIN_LEVEL=INFO`, `APP_VERSION` (commit del build). Il significato di ogni variabile, e quelle scritte ma mai lette, sono in [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md).

`CORS_ORIGINS` include `https://localhost` e `capacitor://localhost` per le WebView Capacitor di Android e iOS.

## Pipeline `react-cicd`

| Step | Dipende da | Cosa fa |
|---|---|---|
| `bump-version` | — | `cicd/bump-version.sh`: nuova versione in `frontend/package.json`, commit, tag `vX.Y.Z`, push su `development` (vedi [`RELEASE.md`](RELEASE.md)) |
| `build-react` | `bump-version` | scrive `frontend/.env` (`REACT_APP_BACKEND_URL=https://api.kranather.eu`, `REACT_APP_ENABLE_REGISTRATION=false`, `REACT_APP_ENV=testing`, client id Google), `yarn install --frozen-lockfile`, test Jest, `yarn build` |
| `deploy` | `build-react` | `rsync --delete` della build su `/opt/boardgame-hub/frontend/`, poi copia gli strumenti in `/opt/boardgame-hub/deploy/frontend/` ed esegue `deploy-frontend.sh boardgame-frontend /opt/boardgame-hub/frontend 3000 boardgame` |
| `build-apk` | `build-react` | APK firmato, vedi [`ANDROID.md`](ANDROID.md) |
| `github-release` | `build-apk` | release GitHub sul tag con l'APK allegato |

- Drone imposta `CI=true` in ogni step: in `build-react` **ogni warning ESLint fa fallire la build** (F2-08), e quindi non c'è deploy né APK. Per riprodurre in locale: da `frontend/`, `CI=true yarn build` (Git Bash).
- `cicd/deploy-frontend.sh`, con gli stessi argomenti: installa `serve` con versione fissata (14.2.4, una volta sola, nella cartella degli strumenti; la prima volta servono `npm` sul server e accesso a internet), installa la unit da `cicd/systemd/frontend.service` a ogni deploy, poi `enable` e `restart`. `serve -s` rimanda a `index.html` le route di React. Prima la unit usava `npx serve`, che a ogni avvio scaricava da npm l'ultima versione.
- `deploy` e `build-apk` partono in parallelo: il sito può essere già aggiornato anche se poi l'APK fallisce.

## Segreti Drone

Da configurare nelle impostazioni del repository su Drone. I valori non sono mai nel repository.

| Segreto | Usato da | Contenuto |
|---|---|---|
| `SSH_KEY_DEPLOY_STAGING` | `backend-cd`, `deploy` | chiave privata SSH dell'utente `boardgame` su `192.168.1.104` |
| `POSTGRES_DB_APP_PASSWORD_TESTING` | `backend-ci`, `backend-cd` | password di `boardgame_hub_app_testing` |
| `POSTGRES_DB_MIGRATIONS_PASSWORD_TESTING` | `backend-ci` | password di `boardgame_hub_migrations_testing` |
| `JWT_SECRET` | `backend-cd` | firma dei JWT |
| `TOKEN_ENCRYPTION_KEY_COLL` | `backend-cd` | chiave Fernet per i refresh token Google (vedi [`AUTH.md`](AUTH.md)) |
| `BGG_TOKEN` | `backend-cd` | token BoardGameGeek ([`BGG_API_SETUP.md`](BGG_API_SETUP.md)) |
| `EMAIL_API_TOKEN` | `backend-cd` | API key Resend |
| `SEQ_API_KEY` | `backend-cd` | API key di Seq con il solo permesso `Ingest` ([`LOGGING.md`](LOGGING.md)) |
| `GOOGLE_CLIENT_ID_TESTING` | `backend-cd`, `build-react`, `build-apk` | client OAuth **Web** di Google |
| `GOOGLE_CLIENT_SECRET_TESTING` | `backend-cd` | secret dello stesso client |
| `GITHUB_TOKEN_TESTING` | `bump-version`, `github-release` | token GitHub con scrittura sui contenuti del repository (push di commit e tag, creazione release e upload asset) |
| `ANDROID_KEYSTORE_BASE64_TESTING`, `ANDROID_KEYSTORE_PASSWORD_TESTING`, `ANDROID_KEY_ALIAS_TESTING`, `ANDROID_KEY_PASSWORD_TESTING` | `build-apk` | firma dell'APK, vedi [`ANDROID.md`](ANDROID.md) |

## Proxy HTTPS: Cloudflare Tunnel

I servizi ascoltano in HTTP su `192.168.1.104` (`:8001` e `:3000`). I domini pubblici `api.kranather.eu` e `boardgamehub.kranather.eu` passano da un **Cloudflare Tunnel** (decisione Q4): il certificato HTTPS lo gestisce Cloudflare e `cloudflared` apre la connessione verso Cloudflare dalla rete locale, quindi non servono porte aperte sul router. **La configurazione del tunnel (host pubblici e servizi di destinazione) non è nel repository**: sta nel pannello Cloudflare o nel file di configurazione di `cloudflared`. Il tunnel deve:

- inoltrare `api.kranather.eu` → `192.168.1.104:8001` e `boardgamehub.kranather.eu` → `192.168.1.104:3000`;
- esporre i due domini solo in HTTPS: fuori da `development` i cookie di autenticazione sono `Secure` e `SameSite=None` sul dominio `.kranather.eu` ([`AUTH.md`](AUTH.md)), e Google accetta solo il redirect `https://api.kranather.eu/api/auth/google/callback`;
- far arrivare al frontend `https://boardgamehub.kranather.eu/.well-known/assetlinks.json`, necessario per gli App Link Android.

Controllo rapido: `curl https://api.kranather.eu/api/health` deve rispondere `{"status":"healthy"}`.

## Ambiente "coll" (manuale)

Un secondo ambiente, attivo ma **distribuito a mano**: Drone non lo tocca. Usa gli stessi script del testing, con altri argomenti.

| | Backend | Frontend |
|---|---|---|
| Cartella | `/opt/boardgame-hub-coll/backend` | `/opt/boardgame-hub-coll/frontend` |
| Unit systemd | `boardgame-coll` | `boardgame-coll-frontend` |
| Porta | `8002` | `3001` |
| Utente | `boardgame-coll` | `boardgame-coll` |

Per questo `CORS_ORIGINS` del testing include `http://192.168.1.104:3001`.

Come distribuirlo:

1. Copia sul server i file dell'ambiente: per il backend i `.pyc`, `requirements.txt` e il `.env` (lo script si ferma se il `.env` manca e lo rimette a `600`); per il frontend la build.
2. Dalla radice del repository, in Git Bash, con un utente SSH proprietario dei file e con i permessi `sudo` di [sudoers](#sudoers) adattati all'ambiente (servizi `boardgame-coll*`, percorsi `/opt/boardgame-hub-coll`). Backend, un comando alla volta:

   ```
   ssh <utente>@192.168.1.104 "mkdir -p /opt/boardgame-hub-coll/deploy/backend"
   ```
   ```
   scp -r cicd/deploy-backend.sh cicd/deploy-lib.sh cicd/systemd <utente>@192.168.1.104:/opt/boardgame-hub-coll/deploy/backend/
   ```
   ```
   ssh <utente>@192.168.1.104 "bash /opt/boardgame-hub-coll/deploy/backend/deploy-backend.sh boardgame-coll /opt/boardgame-hub-coll/backend 8002 boardgame-coll"
   ```

   Frontend:

   ```
   ssh <utente>@192.168.1.104 "mkdir -p /opt/boardgame-hub-coll/deploy/frontend"
   ```
   ```
   scp -r cicd/deploy-frontend.sh cicd/deploy-lib.sh cicd/systemd <utente>@192.168.1.104:/opt/boardgame-hub-coll/deploy/frontend/
   ```
   ```
   ssh <utente>@192.168.1.104 "bash /opt/boardgame-hub-coll/deploy/frontend/deploy-frontend.sh boardgame-coll-frontend /opt/boardgame-hub-coll/frontend 3001 boardgame-coll"
   ```

I test `bats` controllano che questi comandi e quelli di `.drone.yml` usino gli argomenti giusti e, per ognuno dei quattro ambienti, quali comandi eseguono gli script e quale unit installano (`cicd/tests/fixtures/`).

## Strumenti di deploy sul server

Gli script non arrivano più da stdin (`bash -s`): la pipeline li copia, con i modelli delle unit, in una cartella per componente e li esegue da lì (F8-04).

| Cartella | Contenuto |
|---|---|
| `/opt/boardgame-hub/deploy/backend/` | `deploy-backend.sh`, `deploy-lib.sh`, `systemd/` (modelli), `boardgame.service` (unit generata all'ultimo deploy) |
| `/opt/boardgame-hub/deploy/frontend/` | `deploy-frontend.sh`, `deploy-lib.sh`, `systemd/`, `boardgame-frontend.service`, `serve-14.2.4/` |

- Una cartella per componente perché le due pipeline girano in parallelo: così non si sovrascrivono a vicenda gli script mentre sono in esecuzione.
- Le cartelle le crea l'utente `boardgame`, che deve poter scrivere in `/opt/boardgame-hub` (serve già per il `rm -rf` e il `mkdir` del backend).
- Per cambiare una unit si modifica il modello in `cicd/systemd/`: il deploy successivo la riscrive e fa `daemon-reload`. Una modifica fatta a mano in `/etc/systemd/system/` viene sovrascritta.
- Le unit aspettano `network-online.target` (il 2026-11-25 un login Google è fallito per un DNS non ancora pronto), ripartono dopo 5 s (`RestartSec=5`) e hanno `NoNewPrivileges`, `PrivateTmp` e `ProtectSystem=full` (`/usr`, `/boot` ed `/etc` in sola lettura per il servizio; il backend non scrive su disco).

## sudoers

[`cicd/sudoers/boardgame-hub`](../cicd/sudoers/boardgame-hub) elenca gli **unici** comandi che i deploy di testing eseguono come root: `systemctl stop|enable|restart` dei due servizi, `daemon-reload` e `install` delle due unit dai percorsi fissi della tabella sopra. Un test `bats` fallisce se uno script usa un comando `sudo` non elencato, o se nel file resta un comando che gli script non usano più.

Si installa a mano (F8-04, AZIONE UTENTE nel registro del piano), controllando sempre la sintassi con `visudo -cf` prima di copiarlo: un file sudoers con un errore blocca **tutti** i comandi `sudo` della macchina. Va reinstallato ogni volta che cambia.

Limite noto: chi può installare una unit systemd può anche scriverne una che gira come root. Il file riduce gli errori e rende espliciti i comandi, ma l'utente di deploy resta un utente di fiducia. Prima di F8-04 gli script usavano `sudo tee` e `sudo systemctl` senza limiti.

## File non usati dal deploy

`backend/Dockerfile` e `frontend/Dockerfile` non sono usati da nessuna pipeline. Quello del backend è allineato a Python 3.12 (F2-05); quello del frontend usa ancora Node 18, mentre la CI usa Node 22.

## Problemi comuni

| Sintomo | Causa probabile | Cosa fare |
|---|---|---|
| `bump-version` fallisce su `git push` o `git fetch` con 401/403 | `GITHUB_TOKEN_TESTING` scaduto o senza permessi; l'intera `react-cicd` si ferma | rigenera il token su GitHub e aggiorna il segreto in Drone |
| `github-release` stampa `Errore creazione release` | stesso token, oppure tag già usato da una release | come sopra; controlla le release esistenti |
| `build-react`: `Treating warnings as errors because process.env.CI = true` | un warning ESLint | correggi le righe `Line ...` del log; prova in locale con `CI=true yarn build` |
| `backend-checks` fallisce su `alembic check` | modello ORM cambiato senza migrazione | genera la migrazione ([`LOCAL_SETUP.md`](LOCAL_SETUP.md)) |
| Il servizio non parte dopo il deploy: `bad magic number` | `python3` sul server non è 3.12 | allinea Python sul server (vedi F2-05 nel piano) |
| Deploy fallito: `python3 sul server è X.Y, serve 3.12` | Python del server diverso da quello della CI | allinea Python sul server; il servizio è rimasto attivo con la versione precedente |
| Deploy fallito: `sudo: a password is required` o `... is not allowed to execute ...` | uno script usa un comando non elencato in `/etc/sudoers.d/boardgame-hub` | reinstalla il file dal repository (sezione [sudoers](#sudoers)) |
| Una modifica fatta a mano alla unit sparisce | la unit viene riscritta dal modello a ogni deploy | modifica `cicd/systemd/*.service` nel repository |
