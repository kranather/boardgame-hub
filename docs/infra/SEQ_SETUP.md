# Installazione di Seq su Proxmox

Guida per preparare il server di log [Seq](https://datalust.co/seq) usato dal backend (piano di lavoro, task **F7-05**).
Comandi da eseguire **uno alla volta**, nell'ordine indicato.

> Verificato sulla documentazione Datalust il 2026-11-22 (Getting started with Docker, Environment variables, System requirements, Docker memory, Retention policies, API keys, Pricing) e sui tag di Docker Hub.

---

## Scelte

| Voce | Valore | Motivo |
|---|---|---|
| Dove | LXC dedicato (Debian 12) con Docker | Seq su Linux è distribuito solo come immagine Docker; separato da `droneci` così un build pesante non toglie memoria ai log |
| RAM LXC | 4096 MB (limite, non prenotazione) | La documentazione indica 3.5 GB per "light workloads" |
| RAM container Seq | `--memory=3g --memory-swap=3g` | Seq dimensiona il proprio uso di memoria sul limite del container; senza limite usa quello dell'host |
| CPU | 2 vCPU | Requisito "light workloads" |
| Disco | 32 GB | La documentazione indica 50 GB per 30 giorni di retention; qui il volume è molto più basso e la retention è 14 giorni |
| Retention | 14 giorni | Configurata dalla UI (vedi passo 5) |
| Versione | `datalust/seq:2026.1.17526` | Ultima stabile al 2026-11-22; versione fissata, mai `latest` o `preview` |
| Licenza | Individual (gratuita) | 1 utente, fino a 50 GB di storage |
| Porte | 80 = UI + API, 5341 = sola ingestione | Il backend usa la 5341; la UI resta sulla 80 |

---

## 1. Creare il container LXC (interfaccia Proxmox)

**Create CT**, con:

- **General**: CT ID libero (es. `169`), hostname `seq`, **Unprivileged container** spuntato, password di root.
- **Template**: `debian-12-standard`.
- **Disks**: 32 GB.
- **CPU**: 2 core.
- **Memory**: 4096 MB, swap 512 MB.
- **Network**: IP statico nella LAN (o prenotazione DHCP), es. `192.168.1.169/24`, gateway del router.
- **DNS**: lasciare l'host o puntare a `pihole-dns`.
- **Confirm**: **non** spuntare "Start after created".

Poi abilitare le feature necessarie a Docker (dalla shell del nodo Proxmox, sostituendo `169` con il CT ID scelto):

```bash
pct set 169 --features nesting=1,keyctl=1
```

```bash
pct start 169
```

```bash
pct enter 169
```

I comandi seguenti sono **dentro** il container.

## 2. Installare Docker

```bash
apt update
```

```bash
apt -y upgrade
```

```bash
apt install -y docker.io
```

```bash
systemctl enable --now docker
```

Verifica (deve stampare "Hello from Docker!"):

```bash
docker run --rm hello-world
```

> Se questo comando fallisce con errori di `overlay` o permessi, fermarsi e annotare l'errore: dipende dallo storage di Proxmox (es. ZFS) e va risolto prima di proseguire.

## 3. Avviare Seq

Cartella dei dati (persistente, fuori dal container Docker):

```bash
mkdir -p /srv/seq/data
```

Avvio. Sostituire `<PASSWORD_TEMPORANEA>`: Seq la usa **solo al primo avvio** e **obbliga a cambiarla al primo login**, quindi non resta valida anche se finisce nella cronologia della shell.

```bash
docker run --name seq -d --restart unless-stopped --memory=3g --memory-swap=3g -e ACCEPT_EULA=Y -e SEQ_FIRSTRUN_ADMINPASSWORD='<PASSWORD_TEMPORANEA>' -v /srv/seq/data:/data -p 80:80 -p 5341:5341 datalust/seq:2026.1.17526
```

Verifiche:

```bash
docker ps --filter name=seq
```

```bash
docker logs --tail 30 seq
```

Atteso: container `Up`, nei log nessun errore.

## 4. Primo accesso

Dal browser di un PC nella LAN: `http://<IP_DEL_CONTAINER>/`

- Utente `admin`, password temporanea → Seq chiede di impostarne una nuova. Salvarla nel password manager (o in `vault`).
- L'autenticazione è attiva perché è stata impostata una password al primo avvio (senza password Seq partirebbe **senza autenticazione**).

## 5. Retention a 14 giorni

Nella UI di Seq:

1. Assicurarsi che esista un signal **condiviso** (Shared) che corrisponda a tutti gli eventi (es. "All events"); se non esiste, crearlo senza filtri e marcarlo come Shared.
2. **Data → Storage → ADD RETENTION POLICY**.
3. *Matching*: il signal "All events"; durata: **14 giorni** → **Save**.

## 6. API key per il backend

**Data → Ingestion → Add API key**:

- Title: una chiave per ambiente, con i nomi di [`ENVIRONMENTS.md`](../ENVIRONMENTS.md): `boardgamehub-backend` (produzione), `boardgamehub-backend-test`, `boardgamehub-backend-dev`.
- Permissions: **solo `Ingest`**.
- Save → copiare la chiave **subito** (viene mostrata una volta) e salvarla in `vault`.

La chiave di produzione va nel segreto `SEQ_API_KEY` della CI, che la pipeline scrive nel `.env` del server; in locale va in `backend/.env`. Configurazione e comportamento del backend: [`LOGGING.md`](../LOGGING.md).

## 7. Prova di invio (facoltativa)

Da un'altra macchina della LAN (es. il container `droneci` o il server del backend), sostituendo IP e chiave:

```bash
curl -i -X POST "http://<IP_DEL_CONTAINER>:5341/ingest/clef" -H "Content-Type: application/vnd.serilog.clef" -H "X-Seq-ApiKey: <API_KEY>" --data-binary '{"@t":"2026-11-22T12:00:00Z","@mt":"Test from {Host}","Host":"manual-check"}'
```

Atteso: risposta `201 Created` e, nella UI, l'evento "Test from manual-check".
Se la risposta non è 201: `401` = chiave sbagliata o senza permesso `Ingest`; nessuna risposta = porta 5341 non raggiungibile dalla macchina di prova.

## 8. Sicurezza di rete

- Seq deve essere raggiungibile **solo dalla LAN**: nessun port forwarding sul router, nessuna esposizione tramite il reverse proxy `nginx`.
- Il backend deve raggiungere la porta **5341** del container `seq`; la porta **80** (UI) serve solo ai PC da cui si consultano i log.

---

## Cosa comunicare all'agente

- IP (o hostname) del container Seq.
- Esito di `docker run --rm hello-world`, `docker ps` e della prova del passo 7.
- Conferma che l'API key è stata creata (la chiave **non** va incollata in chat).
