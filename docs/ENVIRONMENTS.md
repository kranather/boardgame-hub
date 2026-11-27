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

Fino al 2026-11-25 l'ambiente servito dall'utente `boardgame` sulla `192.168.1.104` si chiamava "testing". Da oggi **è la produzione**. Diversi nomi di quel periodo non seguono la regola:

| Oggi | Ambiente reale | Cosa farne |
|---|---|---|
| `ENVIRONMENT=testing`, `REACT_APP_ENV=testing` nella pipeline | production | → `production` |
| DB `boardgame_hub_testing`, ruoli `boardgame_hub_app_testing`, `boardgame_hub_migrations_testing` | production (oggi) | **diventa il DB dell'ambiente testing**, con il nome attuale (decisione utente, Q16: eccezione alla desinenza `_test`, che resta riservata a `pytest`). La produzione avrà un **DB nuovo** senza desinenza, creato dall'utente |
| segreti Drone `*_TESTING` (e `SSH_KEY_DEPLOY_STAGING`, `TOKEN_ENCRYPTION_KEY_COLL`) | production | rinominare senza desinenza quando si ricreano per Woodpecker (F9). `TOKEN_ENCRYPTION_KEY_COLL` è la chiave **usata oggi dalla produzione**: si rinomina mantenendo il valore, altrimenti i refresh token Google salvati diventano illeggibili |
| APK `com.boardgame.hub.testing`, versione `-testing` | production | → `com.boardgame.hub` (decisione utente): è un'app nuova da installare, con un nuovo client OAuth Android e `assetlinks.json` aggiornato |
| servizio `boardgame-frontend` (`serve` su Node) | production | sostituito da nginx nel nuovo container |
| ambiente "coll" (`boardgame-coll`, `boardgame-coll-frontend`, utente `boardgame-coll`, `/opt/boardgame-hub-coll`, porte 8002/3001) | testing | **diventa l'ambiente testing** (decisione utente, Q17): ogni nome con `coll` diventa `test` (`boardgame-test`, `/opt/boardgame-hub-test`, ...) |

## Macchine e database

| Ambiente | Applicazione | Database (`192.168.1.106`) |
|---|---|---|
| production | CT 170 (`192.168.1.170`), Ubuntu 24.04, nginx; pipeline [`.woodpecker/production.yaml`](../.woodpecker/production.yaml) ([`PRODUCTION.md`](PRODUCTION.md)) | `boardgame_hub`, ruoli `boardgame_hub_migrations` e `boardgame_hub_app` (creato il 2026-11-26, vuoto) |
| testing | da creare | `boardgame_hub_testing` (finora il DB del server `boardgame`) |
| development | macchina dello sviluppatore | `boardgame_hub_dev`, ruoli `boardgame_hub_migrations_dev` e `boardgame_hub_app_dev` |

CI: Woodpecker su CT 105. Dettagli sui database: [`database/README.md`](database/README.md).

## Da quale branch si pubblica (Q15)

| Ambiente | Branch git | Come parte |
|---|---|---|
| production | `main` | build sul branch `main` |
| testing | `development` | build sul branch `development` |
| qualsiasi | un altro branch | **avvio manuale** con variabili impostate al lancio del build (per esempio l'ambiente di destinazione), che sostituiscono la scelta automatica. Serve a pubblicare un branch di prova senza fare merge |

Le modifiche si fanno con i task del [piano](plans/IMPROVEMENT_PLAN.md) (riscrittura di F8 e F9), non tutte insieme. Fino ad allora i documenti che descrivono il deploy di oggi ([`DEPLOYMENT.md`](DEPLOYMENT.md), [`ANDROID.md`](ANDROID.md), [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md)) usano ancora "testing" per l'ambiente che ora è la produzione.
