> **OBSOLETO — archiviato il 2026-11-23 (task D0).** Basato sulla prima versione del progetto (MongoDB, Docker Compose, Supervisor), non sul codice attuale (PostgreSQL, Drone, systemd).
> Era `docs/README.md`; i documenti che elencava (incluso `DOCKER_DEPLOYMENT.md`, mai esistito) non descrivono il progetto attuale.

# BoardGame Hub - Deployment Guide

## Overview

BoardGame Hub è un'applicazione web full-stack per organizzare serate di giochi da tavolo.

### Stack Tecnologico

| Componente | Tecnologia | Versione Minima |
|------------|------------|-----------------|
| Backend | Python + FastAPI | Python 3.10+ |
| Frontend | React + Tailwind CSS | Node.js 18+ |
| Database | MongoDB | 6.0+ |
| Process Manager | Supervisor (Linux) / PM2 (alternativa) | - |

### Architettura

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│                 │     │                 │     │                 │
│  React Frontend │────▶│  FastAPI Backend│────▶│    MongoDB      │
│    (Port 3000)  │     │    (Port 8001)  │     │   (Port 27017)  │
│                 │     │                 │     │                 │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

## Documentazione Disponibile

- [**Struttura Progetto e File Necessari**](./PROJECT_STRUCTURE.md) - ⚠️ Leggi se hai errori di build
- [Deployment con Docker](./DOCKER_DEPLOYMENT.md) - Consigliato per semplicità
- [Deployment su Linux (RHEL/CentOS)](./LINUX_DEPLOYMENT.md)
- [Deployment su Windows Server](./WINDOWS_DEPLOYMENT.md)
- [Configurazione Variabili d'Ambiente](./ENVIRONMENT_VARIABLES.md)

## Quick Start (Docker)

```bash
# Clone e avvia
git clone <repository-url>
cd boardgame-hub
docker-compose up -d

# Accedi all'applicazione
# Frontend: http://localhost:3000
# Backend API: http://localhost:8001/api
```

## Requisiti di Sistema

### Minimi
- CPU: 2 core
- RAM: 2 GB
- Storage: 10 GB

### Consigliati (Produzione)
- CPU: 4 core
- RAM: 4 GB
- Storage: 50 GB SSD
