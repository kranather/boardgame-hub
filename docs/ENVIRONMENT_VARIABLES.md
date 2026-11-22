> **ATTENZIONE — documento obsoleto** (descrive la configurazione MongoDB della prima versione). Sarà riscritto dal codice nel task D1; nel frattempo la fonte di verità è il codice: `backend/app/config.py`, `backend/app/db.py` (`DATABASE_URL_APP`), `backend/server.py` (`CORS_ORIGINS`), `backend/alembic/env.py` (`DATABASE_URL_MIGRATIONS`).

# Configurazione Variabili d'Ambiente

## Overview

L'applicazione BoardGame Hub utilizza variabili d'ambiente per la configurazione. Questo approccio permette di:
- Separare la configurazione dal codice
- Avere configurazioni diverse per sviluppo/produzione
- Non esporre credenziali nel repository

---

## Backend (.env)

File: `backend/.env`

```ini
# ====================================
# DATABASE
# ====================================

# URL di connessione MongoDB
# Formato: mongodb://[username:password@]host[:port]
MONGO_URL=mongodb://localhost:27017

# Nome del database
DB_NAME=boardgame_hub

# ====================================
# AUTENTICAZIONE
# ====================================

# Chiave segreta per firmare i JWT token
# IMPORTANTE: Genera una chiave sicura per produzione!
# Esempio generazione: openssl rand -hex 32
JWT_SECRET=your-super-secret-key-change-in-production

# ====================================
# CORS (Cross-Origin Resource Sharing)
# ====================================

# Origini permesse (comma-separated)
# In sviluppo: http://localhost:3000
# In produzione: https://your-domain.com
CORS_ORIGINS=http://localhost:3000,https://your-domain.com

# ====================================
# BOARDGAMEGEEK API (Required since October 2025)
# ====================================

# API Token for BoardGameGeek
# Get your token from: BGG Profile → Edit Profile → API Access
# Required for: searching games, importing from BGG
BGG_API_TOKEN=your-bgg-api-token-here

# ====================================
# OPZIONALI
# ====================================

# Livello di logging (DEBUG, INFO, WARNING, ERROR)
# LOG_LEVEL=INFO

# Ambiente (development, production)
# ENVIRONMENT=production
```

---

## Frontend (.env)

File: `frontend/.env`

```ini
# ====================================
# API BACKEND
# ====================================

# URL del backend API
# In sviluppo: http://localhost:8001
# In produzione: https://api.your-domain.com o stesso dominio con /api
REACT_APP_BACKEND_URL=http://localhost:8001

# ====================================
# OPZIONALI
# ====================================

# Titolo applicazione (opzionale)
# REACT_APP_TITLE=BoardGame Hub

# Google Analytics ID (opzionale)
# REACT_APP_GA_ID=UA-XXXXXXXXX-X
```

---

## Generazione Chiavi Sicure

### JWT_SECRET

**Linux/macOS:**
```bash
openssl rand -hex 32
```

**Windows PowerShell:**
```powershell
[Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
```

**Python:**
```python
import secrets
print(secrets.token_hex(32))
```

---

## Configurazioni per Ambiente

### Sviluppo Locale

**backend/.env:**
```ini
MONGO_URL=mongodb://localhost:27017
DB_NAME=boardgame_hub_dev
JWT_SECRET=dev-secret-key-not-for-production
CORS_ORIGINS=http://localhost:3000
```

**frontend/.env:**
```ini
REACT_APP_BACKEND_URL=http://localhost:8001
```

### Produzione

**backend/.env:**
```ini
MONGO_URL=mongodb://mongo-user:strong-password@mongodb-server:27017
DB_NAME=boardgame_hub_prod
JWT_SECRET=a1b2c3d4e5f6...generato-con-openssl...
CORS_ORIGINS=https://boardgamehub.com,https://www.boardgamehub.com
```

**frontend/.env:**
```ini
REACT_APP_BACKEND_URL=https://boardgamehub.com
```

### Docker Compose

Nel file `docker-compose.yml` puoi usare un file `.env` nella stessa directory:

**.env (root del progetto):**
```ini
JWT_SECRET=your-production-secret
MONGO_URL=mongodb://mongodb:27017
DB_NAME=boardgame_hub
```

**docker-compose.yml:**
```yaml
services:
  backend:
    environment:
      - MONGO_URL=${MONGO_URL}
      - DB_NAME=${DB_NAME}
      - JWT_SECRET=${JWT_SECRET}
```

---

## MongoDB con Autenticazione

Per ambienti di produzione, configura MongoDB con autenticazione:

### 1. Crea Admin User

```javascript
// Connettiti a MongoDB
use admin
db.createUser({
  user: "admin",
  pwd: "strong-admin-password",
  roles: ["root"]
})
```

### 2. Crea Application User

```javascript
use boardgame_hub
db.createUser({
  user: "boardgame_app",
  pwd: "strong-app-password",
  roles: [{ role: "readWrite", db: "boardgame_hub" }]
})
```

### 3. Aggiorna MONGO_URL

```ini
MONGO_URL=mongodb://boardgame_app:strong-app-password@localhost:27017/boardgame_hub?authSource=boardgame_hub
```

---

## Sicurezza

### Checklist Produzione

- [ ] `JWT_SECRET` generato con metodo crittografico sicuro (minimo 32 bytes)
- [ ] MongoDB con autenticazione abilitata
- [ ] `CORS_ORIGINS` limitato ai domini effettivi
- [ ] File `.env` **NON** committato nel repository (aggiungi a `.gitignore`)
- [ ] Permessi file `.env` ristretti (chmod 600 su Linux)
- [ ] HTTPS abilitato in produzione

### .gitignore

Assicurati che `.gitignore` contenga:

```
# Environment files
.env
.env.local
.env.production
*.env

# Non ignorare il file di esempio
!.env.example
```

### File di Esempio

Crea un file `.env.example` da committare come riferimento:

```ini
# Copia questo file in .env e configura i valori

# Database
MONGO_URL=mongodb://localhost:27017
DB_NAME=boardgame_hub

# Auth - GENERA UNA CHIAVE SICURA!
JWT_SECRET=change-me-in-production

# CORS
CORS_ORIGINS=http://localhost:3000
```
