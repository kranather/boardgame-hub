# Deploy: script sul server

Come gli script di [`cicd/`](../cicd/) installano backend e sito su un server. **La produzione** (CT 170, nginx, Woodpecker, DB `boardgame_hub`, traffico da Cloudflare) è descritta in [`PRODUCTION.md`](PRODUCTION.md); gli ambienti e i loro nomi in [`ENVIRONMENTS.md`](ENVIRONMENTS.md).

## Stato (2026-11-28)

| Cosa | Stato |
|---|---|
| Produzione | CT 170 (`192.168.1.170`), pipeline Woodpecker [`.woodpecker/production.yaml`](../.woodpecker/production.yaml) ([`PRODUCTION.md`](PRODUCTION.md)) |
| Testing (`-test`) | **da ricreare** da zero, in un CT dedicato con la sua pipeline Woodpecker |
| VM 104 (`192.168.1.104`, "bgg2") | **spenta** il 2026-11-28, non parte al boot, fuori dal backup notturno; ultimo backup `vzdump-qemu-104-2026_11_28-02_07_59` sul NAS. Da eliminare |
| Drone (CT 105) | **fermo**: container rimossi; restano `/srv/drone`, immagini, OAuth App e segreti. Da pulire (F9-05) |
| Ambiente "coll" (VM 104, porte 8002/3001) | **non esiste più**: spento con la VM 104 |

Sulla VM 104 giravano il vecchio `cloudflared`, la vecchia produzione (chiamata "testing", porte 8001 e 3000, servizio `boardgame-frontend` con `serve`) e "coll". La descrizione completa di quel deploy è nella storia git: `git show 56dfc96:docs/DEPLOYMENT.md`.

## Il deploy del backend

La pipeline copia sul server il codice sorgente del backend e il `.env`, poi gli strumenti di deploy nella cartella `deploy/backend/`, ed esegue lì:

```
bash <radice>/deploy/backend/deploy-backend.sh <servizio> <cartella> <porta> <utente>
```

In produzione: `boardgame /opt/boardgame-hub/backend 8001 boardgame`, con `BIND_HOST=127.0.0.1` ([`remote-deploy.sh`](../cicd/ci/remote-deploy.sh)).

1. Rimette il `.env` a `600` e controlla che `python3` sia **3.12**. Se uno dei due controlli fallisce si ferma **prima** di toccare il servizio, che resta attivo con la versione precedente.
2. Ferma il servizio, se la unit è installata (con il nome completo: un controllo per prefisso troverebbe anche altri servizi).
3. Crea il venv e installa `requirements.txt` (serve accesso a internet dal server).
4. Genera la unit dal modello [`cicd/systemd/backend.service`](../cicd/systemd/backend.service) e la **installa a ogni deploy**, con `daemon-reload` (F8-04).
5. `enable` e `restart`, poi aspetta che `GET http://127.0.0.1:<porta>/api/health` risponda (F8-05). Se non risponde, il deploy fallisce.

Lo script rifiuta argomenti mancanti o con spazi e caratteri speciali, perché finiscono nella unit e nei comandi `sudo`.

Le migrazioni girano **prima** del deploy del codice, mentre la versione precedente è ancora attiva: una migrazione deve restare compatibile con il codice vecchio per qualche minuto. Sul server non arrivano né le migrazioni né le loro credenziali.

## Il deploy del sito

Il frontend è una cartella di file statici serviti da nginx: [`deploy-nginx.sh`](../cicd/deploy-nginx.sh) genera il sito da [`cicd/nginx/site.conf`](../cicd/nginx/site.conf), lo controlla con `nginx -t` (rimettendo la configurazione precedente se fallisce) e ricarica nginx. Dettagli in [`PRODUCTION.md`](PRODUCTION.md#nginx).

## Strumenti di deploy sul server

| Cartella (CT 170) | Contenuto |
|---|---|
| `/opt/boardgame-hub/deploy/backend/` | `deploy-backend.sh`, `deploy-lib.sh`, `systemd/` (modelli), `boardgame.service` (unit generata all'ultimo deploy) |
| `/opt/boardgame-hub/deploy/nginx/` | `deploy-nginx.sh`, `deploy-lib.sh`, `nginx/` (modello), `boardgame-hub.conf` e `boardgame-hub.conf.previous` |

- La pipeline li copia a ogni deploy: gli script non arrivano da stdin (F8-04).
- Le cartelle le crea l'utente `boardgame`, che deve poter scrivere in `/opt/boardgame-hub`.
- Per cambiare la unit o il sito si modifica il modello in `cicd/`: il deploy successivo lo riscrive. Una modifica fatta a mano sul server viene sovrascritta.
- La unit aspetta `network-online.target` (il 2026-11-25 un login Google è fallito per un DNS non ancora pronto), riparte dopo 5 s (`RestartSec=5`) e ha `NoNewPrivileges`, `PrivateTmp` e `ProtectSystem=full` (`/usr`, `/boot` ed `/etc` in sola lettura per il servizio; il backend non scrive su disco).

## sudoers

[`cicd/sudoers/boardgame-hub`](../cicd/sudoers/boardgame-hub) elenca gli **unici** comandi che i deploy eseguono come root ([`PRODUCTION.md`](PRODUCTION.md#sudoers)). Un test `bats` fallisce se uno script usa un comando `sudo` non elencato, o se nel file resta un comando che gli script non usano più.

Si installa a mano, controllando sempre la sintassi con `visudo -cf` prima di copiarlo: un file sudoers con un errore blocca **tutti** i comandi `sudo` della macchina. Va reinstallato ogni volta che cambia.

Limite noto: chi può installare una unit systemd o un sito nginx può anche scriverne uno che esegue codice come root. Il file riduce gli errori e rende espliciti i comandi, ma l'utente di deploy resta un utente di fiducia.

## Cosa resta del vecchio deploy nel repository

Fino alla dismissione di Drone (F9-05) restano, senza essere usati:

- [`.drone.yml`](../.drone.yml), con `SERVER: 192.168.1.104` e `http://192.168.1.104:3001` in `CORS_ORIGINS`: non arriva a nessun server, perché Drone è fermo e la VM spenta;
- `cicd/deploy-frontend.sh` e `cicd/systemd/frontend.service` (frontend con `serve`), i test `bats` e le fixture `cicd/tests/fixtures/boardgame-frontend.*` e `boardgame-coll*`;
- il valore predefinito `BIND_HOST=0.0.0.0` di `deploy-lib.sh`, pensato per la VM 104 (la pipeline di produzione passa sempre `127.0.0.1`).

`backend/Dockerfile` e `frontend/Dockerfile` non sono usati da nessuna pipeline. Quello del backend è allineato a Python 3.12 (F2-05); quello del frontend usa ancora Node 18, mentre la CI usa Node 24.

## Problemi comuni

Quelli della pipeline sono in [`PRODUCTION.md`](PRODUCTION.md#problemi-comuni). Sul server:

| Sintomo | Causa probabile | Cosa fare |
|---|---|---|
| `python3 sul server è X.Y, serve 3.12` | Python del server diverso da quello della CI | allinea Python sul server; il servizio è rimasto attivo con la versione precedente |
| `sudo: a password is required` o `... is not allowed to execute ...` | uno script usa un comando non elencato in `/etc/sudoers.d/boardgame-hub` | reinstalla il file dal repository (sezione [sudoers](#sudoers)) |
| Una modifica fatta a mano alla unit o al sito sparisce | vengono riscritti dai modelli a ogni deploy | modifica `cicd/systemd/` o `cicd/nginx/` nel repository |
