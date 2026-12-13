# Produzione: Woodpecker e CT 170

Come il codice arriva in produzione dal 2026-11-27 (task F9-03 del [piano](plans/IMPROVEMENT_PLAN.md)). La pipeline è [`.woodpecker/production.yaml`](../.woodpecker/production.yaml); la logica è negli script di [`cicd/ci/`](../cicd/ci/) e in quelli di deploy di [`cicd/`](../cicd/). Nomi e ambienti: [`ENVIRONMENTS.md`](ENVIRONMENTS.md); cosa fanno gli script sul server: [`DEPLOYMENT.md`](DEPLOYMENT.md). Il traffico pubblico arriva al CT 170 dal 2026-11-28 (F9-04); il vecchio server (VM 104, Drone) è spento.

## Panoramica

```mermaid
flowchart LR
    main[branch main su GitHub] -->|avvio manuale| wp[Woodpecker<br/>CT 105]
    wp -->|alembic upgrade head<br/>+ verifica permessi| db[(PostgreSQL 192.168.1.106<br/>boardgame_hub)]
    wp -->|ssh + rsync| ct
    wp -->|tag + release con APK| gh[GitHub Releases]
    subgraph ct[CT 170 · 192.168.1.170]
      nginx[nginx :80] -->|boardgamehub.kranather.eu| fe[/opt/boardgame-hub/frontend/]
      nginx -->|api.kranather.eu| be[boardgame.service<br/>uvicorn 127.0.0.1:8001]
    end
    subgraph ct168[CT 168 · 192.168.1.168 · /opt/npm]
      cf[cloudflared<br/>tunnel homelab-npm] -->|http://npm:80| npm[Nginx Proxy Manager]
    end
    npm -->|Host invariato| nginx
    utenti((browser e app)) -->|HTTPS| cloudflare[Cloudflare] --> cf
```

| Cosa | Dove | Come gira |
|---|---|---|
| CI | Woodpecker 3.21, `https://cicd.lan.kranather.eu` (CT 105, solo LAN) | un workflow alla volta, backend Docker, solo avvio manuale |
| Backend | CT 170, `/opt/boardgame-hub/backend/` | unit systemd `boardgame`, uvicorn su **`127.0.0.1:8001`**: raggiungibile solo da nginx |
| Frontend | CT 170, `/opt/boardgame-hub/frontend/` | file statici serviti da nginx (niente Node né `serve` sul server) |
| nginx | CT 170, `/etc/nginx/sites-enabled/boardgame-hub.conf` | generato da [`cicd/nginx/site.conf`](../cicd/nginx/site.conf) a ogni deploy |
| Database | `192.168.1.106`, DB `boardgame_hub` | ruoli `boardgame_hub_migrations` e `boardgame_hub_app` ([`database/README.md`](database/README.md)) |
| Log | Seq `http://192.168.1.169:5341` | `Environment = 'production'` ([`LOGGING.md`](LOGGING.md)) |

### Traffico in ingresso

Cloudflare → `cloudflared` (CT 168) → **Nginx Proxy Manager** (CT 168) → nginx sul CT 170, porta 80 → file statici, o uvicorn su `127.0.0.1:8001`. L'HTTPS termina a Cloudflare: da lì in poi è HTTP in LAN, con l'header `Host` originale (`boardgamehub.kranather.eu` o `api.kranather.eu`), che è quello che sceglie il `server` di nginx. Attivo dal 2026-11-28 (F9-04, Q10).

Tutto questo è configurato dall'utente fuori dal repository:

| Pezzo | Configurazione |
|---|---|
| Tunnel Cloudflare | `homelab-npm`, **gestito dalla dashboard** Cloudflare. Route pubbliche `boardgamehub.kranather.eu` e `api.kranather.eu` → `http://npm:80` (il servizio NPM nella rete del compose), impostazioni avanzate predefinite. I record DNS sono quelli di tipo Tunnel creati con le route |
| `cloudflared` | container `cloudflare/cloudflared:latest` (`tunnel --no-autoupdate run`) nello stesso `compose.yaml` di NPM, in `/opt/npm` sul CT 168. Il token del tunnel è in `/opt/npm/.env` (permessi `600`) e nel password manager |
| Nginx Proxy Manager | due proxy host, `boardgamehub.kranather.eu` e `api.kranather.eu` → `http://192.168.1.170:80`, **senza SSL**; *Websockets Support* e *Block Common Exploits* attivi, *Cache Assets* spento (le regole di cache le decide nginx sul CT 170) |

- Il vecchio tunnel `kranather-backend` era gestito localmente (`config.yml` sulla VM 104). Resta nella dashboard, `Down`, come paracadute, ed è da eliminare.
- Sul CT 170 l'unico client atteso è `192.168.1.168` (NPM): la connessione arriva sempre da lì.
- **IP reale degli utenti** (F8-13; serve al rate limit F4-11 e a indagare sugli abusi). Cloudflare mette l'indirizzo dell'utente in `CF-Connecting-IP`; `cloudflared` e NPM lasciano passare l'header, mentre `X-Forwarded-For` lo riscrive ogni salto. Il modello [`site.conf`](../cicd/nginx/site.conf) fa così:
  - `set_real_ip_from 192.168.1.168;` (parametro `TRUSTED_PROXY` dello step `deploy-frontend`) e `real_ip_header CF-Connecting-IP;`: **solo** NPM può dire chi è l'utente. Da lì in poi `$remote_addr` è l'IP dell'utente, nel log di accesso di nginx e nel resto della configurazione; l'indirizzo di NPM resta in `$realip_remote_addr`. Senza l'header (o da un'altra macchina) nginx lascia l'indirizzo della connessione;
  - verso il backend, `X-Forwarded-For` vale `$remote_addr` e basta, senza accodarsi a quello che un client avesse scritto;
  - la unit di uvicorn ha `--proxy-headers --forwarded-allow-ips 127.0.0.1`: il backend accetta `X-Forwarded-For` solo da nginx locale, e `request.client.host` è l'IP dell'utente.
  - L'IP **non** è ancora scritto nei log applicativi (Seq): l'informativa privacy elenca per i log tecnici data, operazione, esito e identificativo interno, non l'indirizzo IP. Prima di registrarlo (F4-11, o per le indagini) va aggiornata l'informativa ([`legal/`](legal/README.md)). Il log di nginx lo contiene già, per circa 14 giorni.
  - **Come verificarlo** dopo il deploy: dal telefono **senza Wi-Fi** apri `https://boardgamehub.kranather.eu`, poi sul CT 170 `sudo tail -n 5 /var/log/nginx/access.log`: il primo campo di ogni riga deve essere l'IP pubblico del telefono (lo vedi cercando "il mio ip"), non `192.168.1.168`. Se è ancora `192.168.1.168`, l'header non arriva a nginx: guarda con `sudo tcpdump -A -i any -s0 port 80 | grep -i cf-connecting-ip` (richiede `tcpdump`; solo lettura) o scrivimi cosa trovi.
- La porta 80 del CT 170 è raggiungibile da tutta la LAN. `allow`/`deny` di nginx non servono a limitarla a NPM: dopo `real_ip` confrontano l'indirizzo **dell'utente**, non quello di NPM. Se la si vuole chiudere, il posto giusto è il firewall del CT (per esempio `ufw allow from 192.168.1.168 to any port 80`, oltre all'accesso locale), non fatto.
- Controllo rapido: `curl https://api.kranather.eu/api/health` risponde `{"status":"healthy"}`.

## Come si lancia

In Woodpecker: repository → **Run pipeline** (evento `manual`) → branch **`main`**. Non c'è nessun workflow da scegliere: parte da solo quello giusto.

- **Perché parte solo questo.** In `.woodpecker/` ci sono due file che accettano l'evento `manual` (`production.yaml` e [`testing.yaml`](../.woodpecker/testing.yaml)), e un avvio manuale fa partire tutti quelli la cui condizione è vera. Per questo ognuno ha un `when` con `evaluate` in cima al file: `production` parte su `main`, `testing` su `development` ([`TESTING_ENV.md`](TESTING_ENV.md#come-si-lancia)). Un branch qualsiasi non fa partire nessuno dei due, a meno di usare le variabili qui sotto.
- Da `main` la pipeline fa tutto: nuova versione, deploy, APK e release GitHub.
- Da un altro branch non parte niente, a meno di aggiungere nella finestra di avvio **due** variabili: **`DEPLOY_TARGET=production`** (sceglie il workflow) e **`DEPLOY_ANY_BRANCH=yes`** (la guardia del primo step la chiede). Il branch viene distribuito in produzione, ma **senza** nuova versione, APK o release (decisione Q15). Per provare una correzione senza fare merge c'è ora il testing: `DEPLOY_TARGET=testing` più `DEPLOY_ANY_BRANCH=yes`.
- I segreti sono limitati all'evento `manual`.

## Gli step

Dal F9-08 gli step girano come un **grafo** (`depends_on`, come nel testing): dopo `branch` partono insieme `notify-start`, `shellcheck`, `bats`, `backend-checks` e `version`; `frontend-build` parte quando `version` ha finito; `db-backup` parte solo quando tutti i controlli e la build sono passati; da lì in poi uno dopo l'altro (`db-backup-store`, `migrate`, `db-privileges`, `deploy-backend`, `deploy-frontend`, `build-apk`, `release`). Woodpecker avvia subito ogni step senza `depends_on`, quindi ogni step lo dichiara. `version` non ha `when`: fuori da `main` si salta da solo ([`version.sh`](../cicd/ci/version.sh)), perché la build ci dipende e un passo saltato da cui dipende un altro è meglio non usarlo. `migrate` installa le dipendenze con `uv`.

| Step | Immagine | Cosa fa | Se fallisce |
|---|---|---|---|
| `branch` | `alpine:3.20` | [`guard-branch.sh`](../cicd/ci/guard-branch.sh): `main`, oppure `DEPLOY_ANY_BRANCH=yes`; il CT 170 deve essere in [`cicd/known_hosts`](../cicd/known_hosts) | nulla è stato toccato |
| `notify-start` | `alpine:3.20` | messaggio Telegram "started" ([Notifiche Telegram](#notifiche-telegram)) | niente: la pipeline prosegue |
| `shellcheck`, `bats` | versioni fissate | script di deploy e di CI, test di `cicd/tests/` (anche il calcolo della versione, su un repository git temporaneo: lo step installa `git`) | nulla è stato toccato |
| `backend-checks` | `python:3.12.3` | `ruff`, `mypy`, `pytest` su un PostgreSQL usa e getta (servizio `postgres-test`, con `fsync` spento da `fast_test_database.py`: la suite fa migliaia di commit), con i test divisi in processi paralleli (`cicd/ci/run_backend_tests.py`, `BACKEND_TEST_PROCESSES`, un database per processo, gruppi bilanciati con `backend-test-weights.json`) | nulla è stato toccato |
| `version` (fa qualcosa solo su `main`) | `node:24.11` | [`version.sh prepare`](../cicd/ci/version.sh): nuova versione in `frontend/package.json` (Conventional Commits, [`RELEASE.md`](RELEASE.md)), **senza commit** | nulla è stato toccato |
| `frontend-build` | `node:24.11` | `frontend/.env` di produzione ([`write-frontend-env.sh`](../cicd/ci/write-frontend-env.sh)), `pnpm install`, `pnpm typecheck`, `pnpm lint`, `pnpm test`, `pnpm build` | nulla è stato toccato |
| `db-backup` | `postgres:15` | [`db-backup.sh`](../cicd/ci/db-backup.sh): `pg_dump -Fc` di `boardgame_hub` in rete, come `boardgame_hub_migrations`; controlla l'archivio con `pg_restore --list`. Il file resta nello spazio di lavoro (`db-backup/`, modo 600) | nulla è stato toccato: il DB non si migra |
| `db-backup-store` | `alpine:3.20` | [`db-backup-store.sh`](../cicd/ci/db-backup-store.sh): copia il dump sul CT 170 in `/opt/boardgame-hub/backups/` con la chiave di deploy, confronta lo `sha256`, poi cancella i dump oltre gli ultimi 5; cancella la copia nello spazio di lavoro | nulla è stato toccato: il DB non si migra |
| `migrate` | `python:3.12.3` | [`migrate.sh`](../cicd/ci/migrate.sh): `alembic upgrade head` come `boardgame_hub_migrations`, con `DATABASE_URL_APP` impostata (la richiede la migrazione `20260418`) | DB forse migrato a metà: vedi [Problemi comuni](#problemi-comuni) |
| `db-privileges` | `postgres:15` | [`check-db-privileges.sh`](../cicd/ci/check-db-privileges.sh): `boardgame_hub_app` legge e scrive ogni tabella | DB migrato, codice vecchio ancora in servizio |
| `deploy-backend` | `alpine:3.20` | [`remote-deploy.sh backend`](../cicd/ci/remote-deploy.sh): `.env` ([`write-backend-env.sh`](../cicd/ci/write-backend-env.sh)), `rsync` del codice, poi [`deploy-backend.sh`](../cicd/deploy-backend.sh) sul CT 170 con `BIND_HOST=127.0.0.1`, fino al controllo `GET /api/health` | servizio vecchio attivo se il problema è prima del riavvio; altrimenti il servizio nuovo non risponde: journald |
| `deploy-frontend` | `alpine:3.20` | [`remote-deploy.sh frontend`](../cicd/ci/remote-deploy.sh): `rsync` della build, poi [`deploy-nginx.sh`](../cicd/deploy-nginx.sh): configurazione, `nginx -t`, reload, controllo dei due host | configurazione non valida → rimessa la precedente |
| `build-apk` (solo `main`) | `mingc/android-build-box` (fissata per digest, F8-11) | [`build-apk.sh`](../cicd/ci/build-apk.sh): APK firmato `com.boardgame.hub` dalla build dello step `frontend-build`, in `dist/` | sito già aggiornato, nessun tag |
| `release` (solo `main`) | `node:24.11` | [`version.sh publish`](../cicd/ci/version.sh) (commit `chore(release)`, tag, push su `main`), poi [`github-release.sh`](../cicd/ci/github-release.sh) con l'APK | sito già aggiornato, versione non pubblicata |
| `notify-end` (su `main`, dopo `release`), `notify-end-branch` (altri branch, dopo `deploy-frontend`) | `alpine:3.20` | messaggio Telegram "success" o "failure" | niente |

- L'ordine è voluto. Prima vengono i controlli, che non toccano nulla. Il database si migra solo quando codice e build sono buoni, e solo dopo che un backup è stato fatto, controllato e copiato sul CT 170: se `db-backup` o `db-backup-store` falliscono, la pipeline si ferma lì. La versione si pubblica solo dopo un deploy riuscito (F8-09): un build fallito non lascia tag.
- Nel file YAML non c'è nessun `$`. Woodpecker sostituisce le variabili nel file prima di eseguirlo, e una sconosciuta diventa vuota senza errori. Un test `bats` lo controlla.
- Lo step `release` fa un commit su `main`. Il merge successivo `development` → `main` non va in conflitto, perché `development` non tocca la riga della versione.

## Notifiche Telegram

Il bot "HomeLab alert" scrive quando una pipeline, di produzione o di testing, parte e quando finisce (issue GH-25, [`notify-telegram.sh`](../cicd/ci/notify-telegram.sh)). Il messaggio ha ambiente, branch, commit (SHA corto e titolo), esito (`started`, `success`, `failure`) e link alla pipeline; il link si apre solo dalla LAN.

- **Segreti:** `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID`, **gli stessi per le due pipeline** (senza `_TEST`), limitati all'evento `manual`. Devono esistere **prima** di lanciare una pipeline: con un segreto mancante Woodpecker non la compila e non parte nessuno step.
- **Mai bloccante:** lo script esce sempre con 0, `curl` aspetta al massimo 10 secondi e gli step hanno `failure: ignore`. Se il messaggio non parte, il motivo è nel log dello step, con la descrizione dell'errore data da Telegram (per esempio `400: Bad Request: chat not found`: `TELEGRAM_CHAT_ID` sbagliato, o il bot non è nella chat).
- **Il token non finisce nei log:** `curl` legge l'URL dallo standard input e i suoi messaggi d'errore sono scartati.
- **Fine dopo un errore:** gli step di fine hanno `status: [success, failure]` e leggono `CI_PIPELINE_STATUS`. Se la pipeline viene uccisa (*killed*) o annullata, il messaggio di fine può non arrivare.

## Configurazione e segreti

I valori non segreti sono scritti nel file YAML: host, porte, nomi del DB e dei ruoli, URL pubblici, `CORS_ORIGINS`, `SEQ_URL`. Il `.env` del backend ha tutte le variabili di [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md), tra cui `ENVIRONMENT=production` e `APP_VERSION` = commit. Lo scrive `write-backend-env.sh`, con le regole seguenti:

- **si ferma** se manca un segreto indispensabile, prima di toccare il server;
- scrive i valori tra apici singoli, così `$`, `#` e gli spazi restano letterali per python-dotenv;
- codifica le password nell'URL del DB, quindi va bene qualsiasi carattere;
- non mette mai sul server le credenziali delle migrazioni.

Segreti di Woodpecker, tutti limitati all'evento `manual`. Un test `bats` controlla che la pipeline usi esattamente questi:

| Segreto | Usato da | Contenuto |
|---|---|---|
| `POSTGRES_DB_APP_PASSWORD` | `migrate`, `deploy-backend` | password di `boardgame_hub_app` |
| `POSTGRES_DB_MIGRATIONS_PASSWORD` | `db-backup`, `migrate`, `db-privileges` | password di `boardgame_hub_migrations` |
| `SSH_KEY_DEPLOY` | `db-backup-store`, `deploy-backend`, `deploy-frontend` | chiave privata dell'utente `boardgame` sul CT 170 |
| `JWT_SECRET`, `TOKEN_ENCRYPTION_KEY` | `deploy-backend` | firma dei JWT, chiave Fernet dei token Google |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | `deploy-backend` (il client id anche in `frontend-build`) | client OAuth **Web** |
| `BGG_API_TOKEN`, `EMAIL_API_TOKEN`, `SEQ_API_KEY` | `deploy-backend` | BoardGameGeek, Resend, Seq (`boardgamehub-backend`, solo `Ingest`) |
| `GITHUB_TOKEN` | `version`, `release` | push di commit e tag, release |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | `notify-start`, `notify-end`, `notify-end-branch` | bot e chat delle [notifiche](#notifiche-telegram), condivisi con il testing |
| `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD` | `build-apk` | keystore PKCS12 di produzione (le due password coincidono) |

Un segreto che finisce nel `.env` del backend ha lo **stesso nome** della variabile letta dall'app (per esempio `BGG_API_TOKEN`, come in `backend/env.example`); un test `bats` lo controlla. Fanno eccezione le due password del DB, che entrano negli URL `DATABASE_URL*`, e la chiave SSH e il keystore, che nel `.env` non ci vanno.

## Backup del database prima delle migrazioni

Ogni avvio della pipeline fa un backup di `boardgame_hub` **prima** di `alembic upgrade head` (F8-07, decisione Q12). Se non riesce, le migrazioni non partono.

- **Dump:** `pg_dump -Fc` (formato custom, compresso) dal runner, in rete, con il ruolo `boardgame_hub_migrations` (possiede le tabelle, quindi le legge tutte; stesso segreto delle migrazioni). Il client è quello dell'immagine `postgres:15`, come il server.
- **Dove:** CT 170, `/opt/boardgame-hub/backups/`, cartella `700` e file `600` dell'utente `boardgame`, copiati con la chiave di deploy (con controllo della chiave host). Nome: `boardgame_hub-<AAAAMMGGTOOMMSSZ>-<commit>.dump` (data in UTC).
- **Quanti:** gli ultimi 5 (`BACKUP_KEEP` nello step `db-backup-store`). I più vecchi si cancellano solo dopo che il nuovo è copiato e il suo `sha256` coincide con l'originale. Si toccano solo i file con quel formato di nome.
- **Cosa non copre:** è un backup *prima di ogni rilascio*, non un backup periodico. Tra due rilasci i dati nuovi non sono protetti. I dump stanno sul CT 170, che è una macchina diversa da quella del DB (`192.168.1.106`) ma è la stessa che ospita l'app: se si perde il CT 170 si perdono anche i dump. Una copia fuori dalla LAN, o un `pg_dump` notturno, sono un'estensione possibile.
- **Il dump contiene tutti i dati degli utenti** (email, token cifrati...): resta sul CT 170 con permessi stretti, non va copiato in giro né committato (`db-backup/` è in `.gitignore`).

### Ripristino

Prima di sostituire qualcosa, **prova** il dump su un database di prova. I dump sono sul CT 170. `pg_restore` e `psql` servono con il client PostgreSQL 15 su una macchina che raggiunga `192.168.1.106` (per esempio il CT 170, se vi installi `postgresql-client`); la password di `boardgame_hub_migrations` è nel tuo password manager, mai in chat:

```bash
# 1. scegli il dump
ls -1 /opt/boardgame-hub/backups/

# 2. contenuto leggibile? (nessuna modifica)
pg_restore --list /opt/boardgame-hub/backups/<file>.dump | head

# 3. prova su un database a parte (MODIFICA: crea un database nuovo; lo elimini a fine prova)
createdb -h 192.168.1.106 -U boardgame_hub_migrations boardgame_hub_restore_test
pg_restore -h 192.168.1.106 -U boardgame_hub_migrations -d boardgame_hub_restore_test --no-owner --no-acl /opt/boardgame-hub/backups/<file>.dump
psql -h 192.168.1.106 -U boardgame_hub_migrations -d boardgame_hub_restore_test -c "SELECT count(*) FROM users;"
dropdb -h 192.168.1.106 -U boardgame_hub_migrations boardgame_hub_restore_test
```

Per **ripristinare la produzione** (**MODIFICA**: sostituisce i dati; fai prima un dump nuovo di quello che c'è, se il DB risponde):

1. `sudo systemctl stop boardgame` sul CT 170: nessuno deve scrivere durante il ripristino.
2. `pg_restore -h 192.168.1.106 -U boardgame_hub_migrations -d boardgame_hub --clean --if-exists --single-transaction /opt/boardgame-hub/backups/<file>.dump`: ricrea tabelle, dati e permessi come nel dump; con `--single-transaction`, se qualcosa fallisce non cambia nulla.
3. Controlla i permessi con `docs/database/check_app_privileges.sql` ([`database/README.md`](database/README.md)).
4. `sudo systemctl start boardgame`. Se il dump è di una versione dello schema più vecchia del codice in servizio, riporta il codice alla versione corrispondente (nuovo avvio della pipeline su quel commit con `DEPLOY_ANY_BRANCH=yes`) oppure applica `alembic upgrade head`.

## Durata dei log

Tutti i log tecnici si cancellano dopo **circa 14 giorni**, come dice l'informativa privacy ([`legal/PRIVACY_POLICY.md`](legal/PRIVACY_POLICY.md)). Configurazioni fatte dall'utente il 2026-11-29, fuori dal repository:

| Dove | Log | Configurazione |
|---|---|---|
| CT 170 | journald (servizio `boardgame`, sistema) | `/etc/systemd/journald.conf.d/retention.conf`: `MaxRetentionSec=14day`, `SystemMaxUse=200M` (prima nessun limite di tempo) |
| CT 170 | nginx (`/var/log/nginx/`) | logrotate di Ubuntu: giornaliero, 14 copie |
| CT 168 | Nginx Proxy Manager, log di accesso e di errore | `/opt/npm/logrotate-npm.conf`, montato su `/etc/logrotate.d/nginx-proxy-manager` dal `compose.yaml`, **non** in sola lettura: lo script di avvio di NPM fa un `chmod` su quel file, e con `:ro` NPM non parte. Giornaliero, 14 copie (prima settimanale, 4 e 10 copie). `backend.log` di NPM invariato |
| CT 169 | Seq | retention di 14 giorni ([`infra/SEQ_SETUP.md`](infra/SEQ_SETUP.md)) |

Se cambi una di queste durate, aggiorna anche l'informativa.

## Chiave host del CT 170

La pipeline si connette al CT 170 con `StrictHostKeyChecking=yes` e con la chiave scritta in [`cicd/known_hosts`](../cicd/known_hosts) ([`ssh-setup.sh`](../cicd/ci/ssh-setup.sh)). Una macchina che in LAN si spacciasse per il CT 170 non riceverebbe né il codice né il `.env`. Prima, `ssh-keyscan` accettava qualsiasi chiave (F8-08).

- La riga si legge **sul CT 170**, mai con `ssh-keyscan` dalla rete: `cat /etc/ssh/ssh_host_ed25519_key.pub`. In `known_hosts` va preceduta dall'indirizzo (`192.168.1.170 ssh-ed25519 AAAA...`).
- Chiave attuale (inserita il 2026-11-27): impronta `SHA256:z0U5c1yBhZKxZBqkELdrigFO1GO/+8skvXFcM+dJP74`. Sul CT si verifica con `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`.
- Se il CT viene reinstallato la chiave cambia. Il deploy si ferma con `REMOTE HOST IDENTIFICATION HAS CHANGED` finché il file non viene aggiornato con un commit.
- Lo step `branch` controlla subito che il server sia nel file, così la pipeline si ferma prima delle migrazioni.

## nginx

[`cicd/nginx/site.conf`](../cicd/nginx/site.conf) definisce due `server`, entrambi sulla porta 80. TLS termina a Cloudflare, e NPM arriva con il nome pubblico nell'header `Host`.

- **`boardgamehub.kranather.eu`**:
  - serve i file di `/opt/boardgame-hub/frontend`;
  - `/static/` in cache per un anno (nomi con hash);
  - `index.html` sempre aggiornato;
  - `/.well-known/assetlinks.json` come file vero;
  - ogni altra route va a `index.html`, perché le route sono di React.
- **`api.kranather.eu`**:
  - proxy verso `127.0.0.1:8001`, con `X-Forwarded-For` (l'IP dell'utente, vedi sopra) e `X-Forwarded-Proto` (che uvicorn accetta solo da `127.0.0.1`);
  - timeout di 300 secondi: ricerca e import di un gioco da BGG ritentano fino a circa un minuto e mezzo.

`deploy-nginx.sh` installa la configurazione a ogni deploy e poi esegue `nginx -t`. Se il controllo fallisce rimette la configurazione precedente, salvata accanto agli strumenti come `boardgame-hub.conf.previous`, e il deploy fallisce. Una modifica fatta a mano sul server viene sovrascritta: si cambia il modello nel repository.

## sudoers

Sul CT 170, l'utente `boardgame` può eseguire come root solo i comandi di [`cicd/sudoers/boardgame-hub`](../cicd/sudoers/boardgame-hub):
- `systemctl` del servizio `boardgame`;
- `daemon-reload`;
- `install` della unit e del sito nginx, dai percorsi fissi degli strumenti;
- `nginx -t`;
- `systemctl reload nginx`.

Un test `bats` controlla che corrispondano esattamente ai comandi `sudo` degli script. Il file va reinstallato sul server ogni volta che cambia, sempre dopo `visudo -cf`.

Sul CT 170 ci sono solo `root` e `boardgame`, e nessun amministratore con `sudo`. Le operazioni manuali si fanno come `root` dalla console di Proxmox (`pct enter 170`), quindi senza `sudo` e senza `scp` dal PC.

## Problemi comuni

| Sintomo | Causa probabile | Cosa fare |
|---|---|---|
| Step `branch`: `la produzione si pubblica da main` | avviata su un altro branch | riavviare su `main`, o con `DEPLOY_ANY_BRANCH=yes` |
| Step `branch`: `non è in cicd/known_hosts` | chiave del CT 170 non ancora nel repository | vedi [Chiave host del CT 170](#chiave-host-del-ct-170) |
| `Host key verification failed` / `REMOTE HOST IDENTIFICATION HAS CHANGED` | CT reinstallato, o una macchina diversa risponde a quell'IP | verificare **sul CT** la chiave, poi aggiornare `cicd/known_hosts` |
| `la variabile X è vuota (segreto mancante in Woodpecker?)` | segreto non creato o non disponibile per l'evento `manual` | controllare i segreti del repository in Woodpecker |
| `db-privileges`: permessi mancanti | una tabella creata senza i permessi di default | `GRANT` indicato in [`database/README.md`](database/README.md) (**MODIFICA**, dopo un backup) |
| `db-backup` fallito (`pg_dump: error`) | DB non raggiungibile dal runner, password sbagliata, ruolo senza `SELECT` su una tabella | le migrazioni non sono partite: correggere e riavviare. Il messaggio di `pg_dump` è nel log |
| `db-backup-store`: `non coincide` o `Permission denied` | scrittura su `/opt/boardgame-hub/backups/` non riuscita (disco pieno, cartella di un altro utente) | sul CT 170: `df -h /opt`, `ls -ld /opt/boardgame-hub/backups`; deve essere dell'utente `boardgame` |
| `migrate` fallito a metà | migrazione con errore | `alembic current` sul DB, poi correggere la migrazione; le migrazioni sono transazionali, tranne gli indici `CONCURRENTLY`. Il dump di prima è in `/opt/boardgame-hub/backups/` ([Ripristino](#ripristino)) |
| `deploy-backend`: `http://127.0.0.1:8001/api/health non risponde` | il servizio non parte (`.env`, dipendenze) | sul CT 170: `sudo journalctl -u boardgame -n 100 --no-pager` |
| `deploy-frontend`: `ripristino la precedente` | `site.conf` non valido | l'output di `nginx -t` è nel log dello step |
| `sudo: a password is required` | sudoers non installato o non aggiornato | reinstallare `cicd/sudoers/boardgame-hub` |
| pipeline *killed* durante o dopo `build-apk`, step senza log; nel log dell'agent `database is locked`, `failed to extend workflow lease`, `queue: task expired` | il database SQLite di Woodpecker (CT 105) resta bloccato per decine di secondi mentre Gradle satura il disco: il lease scade e il server uccide la pipeline (2026-11-30) | `build-apk` scrive poco nel log (F8-17); sul server `WOODPECKER_DATABASE_DATASOURCE=/var/lib/woodpecker/woodpecker.sqlite?_busy_timeout=30000&_journal_mode=WAL` (impostato dall'utente). Se si ripete: database di Woodpecker su PostgreSQL o su un disco più veloce. Log: `docker logs woodpecker-agent --since 40m` sul CT 105 |
