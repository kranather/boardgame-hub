# Ambienti e nomi

Regola decisa dall'utente il 2026-11-26. Vale per tutto ciò che ha un nome legato a un ambiente: servizi systemd, utenti, cartelle, database e ruoli, container, segreti della CI, valori di `ENVIRONMENT` e `REACT_APP_ENV`, pacchetti Android, proprietà dei log.

## La regola

| Ambiente | Dove vive | Desinenza | Esempi |
|---|---|---|---|
| **development** | sulla macchina dello sviluppatore, con un database apposito | `-dev` | `ENVIRONMENT=development`, DB `boardgame_hub_dev` |
| **testing** | un container (CT) suo, con una pipeline sua; per ora visibile **solo in LAN**. **Non esiste ancora** | `-test` | servizio `boardgame-test`, utente `boardgame-test`, `/opt/boardgame-hub-test` |
| **production** | esposto al pubblico tramite Cloudflare | **nessuna** | servizio `boardgame`, utente `boardgame`, `/opt/boardgame-hub` |

**Un nome senza desinenza è sempre produzione.**

Dove il trattino non è ammesso si usa lo stesso suffisso con il separatore del contesto:

| Contesto | development | testing | production |
|---|---|---|---|
| servizi, utenti, cartelle, host | `-dev` | `-test` | — |
| database e ruoli PostgreSQL | `_dev` | `_test` | — |
| segreti della CI | `_DEV` | `_TEST` | — |
| pacchetto Android | `.dev` | `.test` | `com.boardgame.hub` |
| `ENVIRONMENT`, `REACT_APP_ENV`, proprietà `Environment` in Seq | `development` | `testing` | `production` |

`_test` è anche il suffisso obbligatorio del database di `pytest` (`TEST_DATABASE_URL`, che `tests/conftest.py` svuota a ogni test). Il database dell'ambiente testing e quello di `pytest` vanno quindi tenuti distinti: il secondo, se non è quello incorporato, va chiamato per esempio `boardgame_hub_pytest_test`.

## Cosa cambia rispetto a prima

Fino al 2026-11-25 l'ambiente servito dall'utente `boardgame` sulla VM 104 (`192.168.1.104`) si chiamava "testing": era la produzione. Dal 2026-11-28 la produzione è sul CT 170 e la VM 104 è spenta, con Drone e l'ambiente "coll" (F9-04). La tabella dice cosa è successo ai nomi di quel periodo:

| Prima | Ambiente reale | Esito |
|---|---|---|
| `ENVIRONMENT=testing`, `REACT_APP_ENV=testing` nella pipeline | production | **fatto**: `production` nella pipeline Woodpecker |
| DB `boardgame_hub_testing`, ruoli `boardgame_hub_app_testing`, `boardgame_hub_migrations_testing` | production (oggi) | **diventa il DB dell'ambiente testing**, con il nome attuale (decisione utente, Q16: eccezione alla desinenza `_test`, che resta riservata a `pytest`). La produzione ha un **DB nuovo**, `boardgame_hub` |
| segreti Drone `*_TESTING` (e `SSH_KEY_DEPLOY_STAGING`, `TOKEN_ENCRYPTION_KEY_COLL`) | production | **fatto**: in Woodpecker senza desinenza (`TOKEN_ENCRYPTION_KEY` con il valore di `TOKEN_ENCRYPTION_KEY_COLL`). I segreti di Drone sono da cancellare con Drone (F9-05) |
| APK `com.boardgame.hub.testing`, versione `-testing` | production | → `com.boardgame.hub` (decisione utente), firmato con un keystore di produzione nuovo: è un'app nuova da installare. `assetlinks.json` **fatto**; client OAuth Android da creare prima del primo rilascio da `main` ([`ANDROID.md`](ANDROID.md)). `.testing` resta al futuro ambiente testing, con il vecchio keystore |
| servizio `boardgame-frontend` (`serve` su Node) | production | **fatto**: sostituito da nginx sul CT 170 |
| ambiente "coll" (`boardgame-coll`, `boardgame-coll-frontend`, utente `boardgame-coll`, `/opt/boardgame-hub-coll`, porte 8002/3001) | testing | **non esiste più**: spento con la VM 104 il 2026-11-28. Il testing si ricrea da zero in un CT suo con i nomi `-test` (`boardgame-test`, `/opt/boardgame-hub-test`, ...: Q17). I valori dei `.env` di "coll" e della vecchia produzione sono nel password manager dell'utente |

## Macchine e database

| Ambiente | Applicazione | Database (`192.168.1.106`) |
|---|---|---|
| production | CT 170 (`192.168.1.170`), Ubuntu 24.04, nginx; pipeline [`.woodpecker/production.yaml`](../.woodpecker/production.yaml) ([`PRODUCTION.md`](PRODUCTION.md)) | `boardgame_hub`, ruoli `boardgame_hub_migrations` e `boardgame_hub_app` (creato il 2026-11-26, vuoto) |
| testing | **da ricreare**: un CT dedicato, solo LAN, con la sua pipeline Woodpecker | `boardgame_hub_testing` (il DB della vecchia produzione sulla VM 104) |
| development | macchina dello sviluppatore | `boardgame_hub_dev`, ruoli `boardgame_hub_migrations_dev` e `boardgame_hub_app_dev` |

CI: Woodpecker su CT 105; Drone, sullo stesso CT, è fermo e da pulire (F9-05). Traffico pubblico: Cloudflare → `cloudflared` e Nginx Proxy Manager sul CT 168 → CT 170 ([`PRODUCTION.md`](PRODUCTION.md#traffico-in-ingresso)). Dettagli sui database: [`database/README.md`](database/README.md).

## Da quale branch si pubblica (Q15)

| Ambiente | Branch git | Come parte |
|---|---|---|
| production | `main` | avvio manuale della pipeline di produzione sul branch `main` |
| testing | `development` | quando l'ambiente testing esisterà |
| qualsiasi | un altro branch | **avvio manuale** con variabili impostate al lancio del build (per esempio l'ambiente di destinazione), che sostituiscono la scelta automatica. Serve a pubblicare un branch di prova senza fare merge |

In produzione, da un altro branch: `DEPLOY_ANY_BRANCH=yes` ([`PRODUCTION.md`](PRODUCTION.md#come-si-lancia)).

Alcuni documenti parlano ancora di Drone e chiamano "testing" la vecchia produzione ([`RELEASE.md`](RELEASE.md), [`ANDROID.md`](ANDROID.md), [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md), [`ARCHITECTURE.md`](ARCHITECTURE.md), [`LOCAL_SETUP.md`](LOCAL_SETUP.md)): si aggiornano con la dismissione di Drone (F9-05).
