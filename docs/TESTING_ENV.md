# Ambiente di testing: Woodpecker e CT 171

Come il codice di `development` arriva sul CT di testing (task F9-07 del [piano](plans/IMPROVEMENT_PLAN.md)). È la copia in piccolo della produzione ([`PRODUCTION.md`](PRODUCTION.md)): stessi script, stesso ordine degli step, nomi con la desinenza `-test` ([`ENVIRONMENTS.md`](ENVIRONMENTS.md)). La pipeline è [`.woodpecker/testing.yaml`](../.woodpecker/testing.yaml).

**A cosa serve:** provare le migrazioni e le modifiche su un database e un server che non sono la produzione, prima di mergiare su `main`. Si usa soprattutto prima di una migrazione dello schema (F4-14…F4-18).

## Panoramica

```mermaid
flowchart LR
    dev[branch development su GitHub] -->|avvio manuale| wp[Woodpecker<br/>CT 105]
    wp -->|alembic upgrade head<br/>+ verifica permessi| db[(PostgreSQL 192.168.1.106<br/>boardgame_hub_testing)]
    wp -->|ssh + rsync| ct
    subgraph ct[CT 171 · 192.168.1.171]
      nginx[nginx :80] -->|boardgamehub-test.lan.kranather.eu| fe[/opt/boardgame-hub-test/frontend/]
      nginx -->|api-test.lan.kranather.eu| be[boardgame-test.service<br/>uvicorn 127.0.0.1:8001]
    end
    npm[Nginx Proxy Manager<br/>CT 168, HTTPS] --> nginx
    utente((browser in LAN)) -->|HTTPS| npm
```

| Cosa | Dove | Come gira |
|---|---|---|
| CI | Woodpecker, `https://cicd.lan.kranather.eu` (CT 105) | `.woodpecker/testing.yaml`, solo avvio manuale |
| Backend | CT 171, `/opt/boardgame-hub-test/backend/` | unit systemd `boardgame-test`, uvicorn su `127.0.0.1:8001` |
| Frontend | CT 171, `/opt/boardgame-hub-test/frontend/` | file statici serviti da nginx |
| nginx | CT 171, `/etc/nginx/sites-enabled/boardgame-hub-test.conf` | generato da [`cicd/nginx/site.conf`](../cicd/nginx/site.conf) a ogni deploy |
| Database | `192.168.1.106`, DB `boardgame_hub_testing` | ruoli `boardgame_hub_migrations_testing` e `boardgame_hub_app_testing` |
| Log | Seq `http://192.168.1.169:5341` | `Environment = 'testing'` |

Nomi in LAN: `boardgamehub-test.lan.kranather.eu` (app) e `api-test.lan.kranather.eu` (API), serviti in HTTPS da Nginx Proxy Manager (CT 168). Il cookie di accesso ha dominio `.lan.kranather.eu`.

## Come si lancia

In Woodpecker: repository → **Run pipeline** (evento `manual`) → branch **`development`**. Non c'è nessun workflow da scegliere: parte da solo `testing`.

Un avvio manuale fa partire **tutti** i workflow la cui condizione è vera, e `production.yaml` accetta lo stesso evento. Per questo ogni file ha in cima un `when` con `evaluate` (verificato dai test `bats`):

| Branch | Variabili del lancio | Parte |
|---|---|---|
| `development` | nessuna | solo `testing` |
| `main` | nessuna | solo `production` |
| un altro branch | nessuna | **niente** |
| un altro branch | `DEPLOY_TARGET=testing` e `DEPLOY_ANY_BRANCH=yes` | solo `testing`: il branch si distribuisce in testing |
| un altro branch | `DEPLOY_TARGET=production` e `DEPLOY_ANY_BRANCH=yes` | solo `production`, senza versione, APK e release |

La guardia del primo step ([`guard-branch.sh`](../cicd/ci/guard-branch.sh)) resta come seconda difesa: chiede `DEPLOY_ANY_BRANCH=yes` per ogni branch diverso da quello dell'ambiente. Se Woodpecker non rendesse `DEPLOY_TARGET` visibile alla condizione, `main` e `development` partirebbero comunque nel modo giusto e gli altri branch non partirebbero affatto (si sbaglia dal lato sicuro).

## Differenze dalla produzione

| | Produzione | Testing |
|---|---|---|
| Branch | `main` | `development` |
| Versione, tag, `CHANGELOG`, release GitHub | sì | **no**: nessun commit e nessun tag |
| APK | sì | **no**, per decisione dell'utente |
| Segreti | senza desinenza | con `_TEST` |
| Email (Resend) | sì | **no**: niente chiave, nessuna email parte |
| Login Google | client OAuth di produzione | un client OAuth Web **separato**, nello stesso progetto Google Cloud, con la stessa schermata di consenso (pubblicata) |
| Database | `boardgame_hub`, vuoto alla nascita | `boardgame_hub_testing`: i dati della vecchia produzione |

Gli step sono gli stessi: `branch`, `notify-start`, `shellcheck`, `bats`, `backend-checks`, `frontend-build`, `db-backup`, `db-backup-store`, `migrate`, `db-privileges`, `deploy-backend`, `deploy-frontend`, `notify-end` (i due `notify-*` mandano le [notifiche Telegram](PRODUCTION.md#notifiche-telegram), senza mai bloccare la pipeline). Dal F9-08 il testing li esegue come un grafo (`depends_on`): dopo `branch` i quattro controlli (`shellcheck`, `bats`, `backend-checks`, `frontend-build`) partono insieme, e `db-backup` parte solo quando sono passati tutti e quattro; da lì in poi uno dopo l'altro. Woodpecker fa partire subito ogni step senza `depends_on` appena uno lo usa, quindi ogni step lo dichiara; un test `bats` controlla il grafo. `backend-checks` installa le dipendenze con `uv` invece di `pip`. La produzione resta in sequenza finché il grafo non ha girato bene sul testing. Il backup prima delle migrazioni finisce in `/opt/boardgame-hub-test/backups/` (ultimi 5), come in produzione.

### Niente email

Il database di testing contiene le email vere degli utenti della vecchia produzione. Per questo il testing **non ha una chiave di Resend** (decisione dell'utente, 2026-12-02): [`write-backend-env.sh`](../cicd/ci/write-backend-env.sh) per `ENVIRONMENT=testing` accetta `EMAIL_API_TOKEN` vuoto e scrive un avviso. L'invio fallisce, l'errore finisce nel log (`Failed to send verification email`) e la registrazione o l'invito riescono lo stesso.

Conseguenze:
- gli **utenti si creano a mano** (decisione dell'utente, 2026-12-02): la registrazione dall'app non è la via per averne di nuovi, perché non arriva il link di verifica. Si entra con gli account già presenti nel database, o con il login Google;
- gli inviti e le notifiche in-app funzionano; solo le email non partono.

Se un giorno servisse l'email nel testing: una chiave di Resend con un dominio di prova che consegna solo a indirizzi tuoi, e `EMAIL_API_TOKEN_TEST` in `testing.yaml`. Va fatto insieme a una scelta sui dati (database svuotato dalle email vere).

### Rete e limiti di frequenza

Dalla LAN non c'è Cloudflare, quindi nessun `CF-Connecting-IP`: il backend vede l'indirizzo di NPM per tutti. I **limiti di frequenza** ([`AUTH.md`](AUTH.md#rate-limit)) contano quindi un solo "utente": 10 tentativi di login falliti da chiunque bloccano il login di tutti per 10 minuti. Per un ambiente di prova è accettabile; se dà fastidio, `app/helpers/rate_limit.py` ha i limiti in cima.

### Niente APK

Nel testing non si costruisce l'APK (decisione dell'utente, 2026-12-02). Per questo `CORS_ORIGINS` contiene solo l'app web, senza `https://localhost` e `capacitor://localhost`, e non serve un client OAuth Android di testing.

## Segreti di Woodpecker

Tutti limitati all'evento `manual`, tutti con `_TEST` tranne i due di Telegram, condivisi con la produzione. Un test `bats` ([`testing_pipeline.bats`](../cicd/tests/testing_pipeline.bats)) controlla che la pipeline usi esattamente questi e nessun segreto di produzione.

| Segreto | Usato da | Contenuto |
|---|---|---|
| `POSTGRES_DB_APP_PASSWORD_TEST` | `migrate`, `deploy-backend` | password di `boardgame_hub_app_testing` |
| `POSTGRES_DB_MIGRATIONS_PASSWORD_TEST` | `db-backup`, `migrate`, `db-privileges` | password di `boardgame_hub_migrations_testing` |
| `SSH_KEY_DEPLOY_TEST` | `db-backup-store`, `deploy-backend`, `deploy-frontend` | chiave privata dell'utente `boardgame-test` sul CT 171 |
| `JWT_SECRET_TEST`, `TOKEN_ENCRYPTION_KEY_TEST` | `deploy-backend` | firma dei JWT, chiave Fernet dei token Google. **Valori nuovi**, diversi da quelli di produzione |
| `GOOGLE_CLIENT_ID_TEST`, `GOOGLE_CLIENT_SECRET_TEST` | `deploy-backend` (il client id anche in `frontend-build`) | client OAuth **Web** di testing |
| `BGG_API_TOKEN_TEST` | `deploy-backend` | BoardGameGeek (può avere lo stesso valore di produzione) |
| `SEQ_API_KEY_TEST` | `deploy-backend` | chiave di Seq con solo `Ingest`. Se manca, i log vanno solo alla console (avviso nel deploy) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | `notify-start`, `notify-end` | bot e chat delle notifiche ([`PRODUCTION.md`](PRODUCTION.md#notifiche-telegram)) |

`TOKEN_ENCRYPTION_KEY_TEST` deve essere quella con cui sono stati cifrati i token Google già presenti in `boardgame_hub_testing`, **se** si vuole che quei token funzionino; altrimenti i token vanno ricreati rifacendo il login. Non è un problema per il resto dell'app.

## Login Google nel testing

Un **nuovo client OAuth di tipo Web nello stesso progetto Google Cloud** della produzione. La schermata di consenso è quella di sempre, **pubblicata**: non si passa a "Testing" (decisione dell'utente, 2026-12-02).

- **URI di reindirizzamento autorizzato** del nuovo client: `https://api-test.lan.kranather.eu/api/auth/google/callback`. Il client di produzione non cambia.
- Il client id e il segreto del nuovo client sono `GOOGLE_CLIENT_ID_TEST` e `GOOGLE_CLIENT_SECRET_TEST`.
- Con la schermata pubblicata non valgono i limiti della modalità Testing: nessun elenco di utenti di prova e i token di aggiornamento **non** scadono dopo 7 giorni.
- Chi arriva ad `app-test` può accedere con **qualsiasi** account Google (e se l'email è già nel database, entra nell'account esistente). Il testing è raggiungibile solo dalla LAN, ma è bene saperlo: sul database ci sono i dati della vecchia produzione.

## Chiave host e sudoers del CT 171

- **Chiave host:** la riga di `cicd/known_hosts` è quella letta sulla console del CT il 2026-12-02, impronta `SHA256:ZdNCSs2mscikQlkDzXPbs5fQ2oZuy1Rq4iAIHYM31m4`. Verifica sul CT con `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. Se il CT viene reinstallato la chiave cambia e il deploy si ferma finché il file non viene aggiornato con un commit ([`PRODUCTION.md`](PRODUCTION.md#chiave-host-del-ct-170)).
- **sudoers:** [`cicd/sudoers/boardgame-hub-test`](../cicd/sudoers/boardgame-hub-test) elenca gli unici comandi che `boardgame-test` esegue come root: sono quelli di produzione con i nomi `-test`. Si installa sul CT 171 come `/etc/sudoers.d/boardgame-hub-test`, **sempre dopo `visudo -cf`**. Un test `bats` controlla che corrisponda ai comandi degli script.

## nginx e NPM

[`cicd/nginx/site.conf`](../cicd/nginx/site.conf) è lo stesso modello della produzione: due `server` sulla porta 80, uno per `boardgamehub-test.lan.kranather.eu` (file statici) e uno per `api-test.lan.kranather.eu` (proxy verso `127.0.0.1:8001`). Su NPM (CT 168) servono due proxy host verso `http://192.168.1.171:80`, con il certificato del dominio `lan.kranather.eu`, *Websockets Support* e *Block Common Exploits* attivi e *Cache Assets* spento. `TRUSTED_PROXY` è `192.168.1.168`.

## Problemi comuni

- **`192.168.1.171 non è in cicd/known_hosts`**: lo step `branch` si ferma subito, prima di toccare qualsiasi cosa. Controlla il file.
- **`REMOTE HOST IDENTIFICATION HAS CHANGED`**: il CT è stato reinstallato, aggiorna la riga di `known_hosts`.
- **Il login Google non parte o dà `redirect_uri_mismatch`**: l'URI nel client OAuth di testing non coincide con `GOOGLE_REDIRECT_URI`.
- **Il cookie non viene salvato**: il sito va aperto in HTTPS e il nome deve finire con `.lan.kranather.eu` (il cookie ha `Secure` e dominio `.lan.kranather.eu`).
- **Il deploy dice `variabile … è vuota`**: manca un segreto `_TEST` in Woodpecker, oppure non è limitato all'evento `manual`.
