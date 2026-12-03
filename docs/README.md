# Documentazione di BoardGame Hub

Indice dei documenti attuali, scritti dal codice durante la fase F3 di [`plans/IMPROVEMENT_PLAN.md`](plans/IMPROVEMENT_PLAN.md). Quando cambi un comportamento, aggiorna il documento che lo descrive.

| Documento | Contenuto | Stato |
|---|---|---|
| [`PRD.md`](PRD.md) | Funzionalità attuali, limiti noti, backlog | aggiornato (D5) |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Componenti, livelli del backend, sessioni DB, autenticazione, lavoro in background, frontend | aggiornato (D2) |
| [`DATA_MODEL.md`](DATA_MODEL.md) | Tabelle, colonne JSONB, diagramma ER, note per le query | aggiornato (D2) |
| [`GAME_SESSIONS.md`](GAME_SESSIONS.md) | Stati, voto, chiusura automatica, scadenze, azioni admin, notifiche | aggiornato (D3) |
| [`AUTH.md`](AUTH.md) | Email/password, Google web e Android, riautorizzazione calendario, limiti | aggiornato (D3) |
| [`INTEGRATIONS.md`](INTEGRATIONS.md) | BoardGameGeek, Google Calendar, feed ICS, email Resend | aggiornato (D3) |
| [`API.md`](API.md) | Indice degli endpoint con i permessi (schemi su `/docs`) | aggiornato (D3) |
| [`ENVIRONMENTS.md`](ENVIRONMENTS.md) | Ambienti development, testing, production e regola dei nomi (desinenze `-dev`, `-test`, nessuna) | aggiornato (2026-11-26) |
| [`PRODUCTION.md`](PRODUCTION.md) | Produzione: pipeline Woodpecker, CT 170 con nginx, segreti, chiave host, sudoers, problemi comuni | aggiornato (F9-03) |
| [`TESTING_ENV.md`](TESTING_ENV.md) | Testing: pipeline Woodpecker, CT 171 solo LAN, segreti `_TEST`, niente email, login Google separato | nuovo (F9-07) |
| [`DEPLOYMENT.md`](DEPLOYMENT.md) | Script di deploy sul server (backend, sito nginx, unit systemd, sudoers), stato dei vecchi server, problemi comuni | aggiornato (D4) |
| [`legal/PRIVACY_POLICY.md`](legal/PRIVACY_POLICY.md) | Informativa privacy per gli utenti (bozza, IT/EN); verifiche su dati, cookie e servizi esterni in [`legal/README.md`](legal/README.md) | bozza (2026-11-29) |
| [`ANDROID.md`](ANDROID.md) | Capacitor, Google Sign-In nativo, App Link, firma, build in CI e in locale | aggiornato (D4) |
| [`RELEASE.md`](RELEASE.md) | Calcolo della versione, tag, release GitHub con APK | aggiornato (D4) |
| [`LOCAL_SETUP.md`](LOCAL_SETUP.md) | Avvio di backend, database e frontend in locale; test; problemi comuni | aggiornato (D1) |
| [`I18N.md`](I18N.md) | Lingue dell'interfaccia: inglese di riferimento, italiano secondario, test sempre in inglese | nuovo (F6-04) |
| [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md) | Tutte le variabili d'ambiente di backend, frontend e test | aggiornato (D1) |
| [`plans/IMPROVEMENT_PLAN.md`](plans/IMPROVEMENT_PLAN.md) | Piano di miglioramento, protocollo di lavoro, registro avanzamento | aggiornato |
| [`BGG_API_SETUP.md`](BGG_API_SETUP.md) | Token e configurazione della BoardGameGeek XML API | valido |
| [`LOGGING.md`](LOGGING.md) | Log del backend: console e Seq, variabili, query utili, dati personali e segreti esclusi | aggiornato (F7-01) |
| [`infra/SEQ_SETUP.md`](infra/SEQ_SETUP.md) | Installazione di Seq per i log (F7-05) | valido |
| [`database/README.md`](database/README.md) | Database e ruoli dei server per ambiente, creazione di un nuovo DB ([`boardgame_hub.sql`](database/boardgame_hub.sql)), verifica dei permessi dopo le migrazioni ([`check_app_privileges.sql`](database/check_app_privileges.sql)) | aggiornato (2026-11-26) |
| [`archive/`](archive/README.md) | Documenti della prima versione (MongoDB, Docker) | solo storico |

Il progetto è presentato nel [`README`](../README.md) in radice; il frontend ha il proprio [`README`](../frontend/README.md). Come contribuire: [`CONTRIBUTING.md`](../CONTRIBUTING.md); istruzioni per agenti AI: [`CLAUDE.md`](../CLAUDE.md).
