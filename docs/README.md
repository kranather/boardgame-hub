# Documentazione di BoardGame Hub

Indice dei documenti attuali. La documentazione completa è in corso di riscrittura dal codice (fase F3 di [`plans/IMPROVEMENT_PLAN.md`](plans/IMPROVEMENT_PLAN.md)).

| Documento | Contenuto | Stato |
|---|---|---|
| [`plans/IMPROVEMENT_PLAN.md`](plans/IMPROVEMENT_PLAN.md) | Piano di miglioramento, protocollo di lavoro, registro avanzamento | aggiornato |
| [`BGG_API_SETUP.md`](BGG_API_SETUP.md) | Token e configurazione della BoardGameGeek XML API | valido |
| [`infra/SEQ_SETUP.md`](infra/SEQ_SETUP.md) | Installazione di Seq per i log (F7-05) | valido |
| [`database/boardgame_hub.sql`](database/boardgame_hub.sql) | Permessi (`GRANT`) per l'utente applicativo del DB; lo schema lo creano le migrazioni Alembic | da integrare in `LOCAL_SETUP.md` (D1) |
| [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md) | Variabili d'ambiente | **obsoleto** (cita MongoDB): riscrittura in D1 |
| [`archive/`](archive/README.md) | Documenti della prima versione (MongoDB, Docker) | solo storico |

Il frontend ha il proprio [`README`](../frontend/README.md).
