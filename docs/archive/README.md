# Archivio documentazione obsoleta

Questi file descrivono la prima versione di BoardGame Hub (MongoDB, Docker Compose, Supervisor/PM2) e **non** corrispondono al codice attuale (PostgreSQL, Alembic, deploy Drone + systemd). Sono conservati solo come riferimento storico (task D0, 2026-11-23): non usarli per installare, configurare o sviluppare.

| File | Origine | Sostituito da |
|---|---|---|
| `PRD.md` | `memory/PRD.md` | [`docs/PRD.md`](../PRD.md) |
| `design_guidelines.json` | radice del repository | linee guida UI da ridefinire se servono |
| `DEPLOYMENT_GUIDE_README.md` | `docs/README.md` | `README.md` in radice (D1), `docs/DEPLOYMENT.md` (D4) |
| `LINUX_DEPLOYMENT.md` | `docs/` | `docs/DEPLOYMENT.md` (D4) |
| `WINDOWS_DEPLOYMENT.md` | `docs/` | `docs/DEPLOYMENT.md` (D4) |
| `PROJECT_STRUCTURE.md` | `docs/` | `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md` (D2) |
| `ADD_CALENDAR_EVENT_FROM_GET.md` | `docs/` | `docs/INTEGRATIONS.md` (D3), se il link "aggiungi a Google Calendar" serve |

`design_guidelines.json` non ha l'intestazione "OBSOLETO" perché è JSON: vale questa pagina.
