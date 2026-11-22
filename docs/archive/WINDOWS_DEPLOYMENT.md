> **OBSOLETO — archiviato il 2026-11-23 (task D0).** Basato sulla prima versione del progetto (MongoDB, Docker Compose, Supervisor), non sul codice attuale (PostgreSQL, Drone, systemd).
> Il deploy reale (Drone + systemd) sarà documentato in `docs/DEPLOYMENT.md` (task D4).

# Deployment su Windows Server

## Prerequisiti

- Windows Server 2019 o 2022
- PowerShell 5.1+
- Accesso Amministratore

---

## 1. Installazione MongoDB

### Download e Installazione

1. Scarica MongoDB Community Server da: https://www.mongodb.com/try/download/community
2. Esegui l'installer `.msi`
3. Scegli "Complete" installation
4. ✅ Seleziona "Install MongoDB as a Service"
5. ✅ Seleziona "Install MongoDB Compass" (opzionale, GUI per MongoDB)

### Verifica Installazione

```powershell
# Verifica servizio
Get-Service MongoDB

# Test connessione (da MongoDB Shell)
mongosh --eval "db.stats()"
```

### Configura come Servizio (se non fatto durante installazione)

```powershell
# Crea directory dati
mkdir C:\data\db

# Installa come servizio
& "C:\Program Files\MongoDB\Server\6.0\bin\mongod.exe" --install --dbpath="C:\data\db" --logpath="C:\data\log\mongod.log"

# Avvia servizio
Start-Service MongoDB
```

---

## 2. Installazione Python 3.11

### Download e Installazione

1. Scarica da: https://www.python.org/downloads/windows/
2. Esegui l'installer
3. ✅ **IMPORTANTE**: Seleziona "Add Python to PATH"
4. Scegli "Customize installation"
5. ✅ Seleziona "Install for all users"

### Verifica

```powershell
python --version
pip --version
```

---

## 3. Installazione Node.js 18

### Download e Installazione

1. Scarica da: https://nodejs.org/ (LTS version)
2. Esegui l'installer `.msi`
3. Segui il wizard (accetta defaults)

### Installa Yarn

```powershell
npm install -g yarn
```

### Verifica

```powershell
node --version
yarn --version
```

---

## 4. Setup Applicazione

### Crea Directory

```powershell
# Crea directory applicazione
mkdir C:\BoardGameHub
mkdir C:\BoardGameHub\backend
mkdir C:\BoardGameHub\frontend
mkdir C:\BoardGameHub\logs
```

### Copia File Applicazione

Copia i file del progetto nelle rispettive cartelle:
- `backend/` → `C:\BoardGameHub\backend\`
- `frontend/` → `C:\BoardGameHub\frontend\`

### Setup Backend

```powershell
cd C:\BoardGameHub\backend

# Crea virtual environment
python -m venv venv

# Attiva virtual environment
.\venv\Scripts\Activate.ps1

# Installa dipendenze
pip install --upgrade pip
pip install -r requirements.txt
```

### Crea File di Configurazione Backend

Crea `C:\BoardGameHub\backend\.env`:

```ini
MONGO_URL=mongodb://localhost:27017
DB_NAME=boardgame_hub
JWT_SECRET=CAMBIA-QUESTA-CHIAVE-SEGRETA-IN-PRODUZIONE
CORS_ORIGINS=http://localhost:3000,http://your-domain.com
```

### Setup Frontend

```powershell
cd C:\BoardGameHub\frontend

# Crea file .env
@"
REACT_APP_BACKEND_URL=http://localhost:8001
"@ | Out-File -FilePath .env -Encoding utf8
```

```powershell
# Installa dipendenze
yarn install

# Build per produzione
yarn build
```

---

## 5. Installazione NSSM (Non-Sucking Service Manager)

NSSM permette di eseguire applicazioni come servizi Windows.

```powershell
# Scarica NSSM
Invoke-WebRequest -Uri "https://nssm.cc/release/nssm-2.24.zip" -OutFile "C:\temp\nssm.zip"
Expand-Archive -Path "C:\temp\nssm.zip" -DestinationPath "C:\Program Files\nssm"

# Aggiungi al PATH
$env:Path += ";C:\Program Files\nssm\nssm-2.24\win64"
[Environment]::SetEnvironmentVariable("Path", $env:Path, "Machine")
```

---

## 6. Configura Backend come Servizio

```powershell
# Installa servizio backend
nssm install BoardGameBackend "C:\BoardGameHub\backend\venv\Scripts\uvicorn.exe"
nssm set BoardGameBackend AppParameters "server:app --host 0.0.0.0 --port 8001"
nssm set BoardGameBackend AppDirectory "C:\BoardGameHub\backend"
nssm set BoardGameBackend AppStdout "C:\BoardGameHub\logs\backend_stdout.log"
nssm set BoardGameBackend AppStderr "C:\BoardGameHub\logs\backend_stderr.log"
nssm set BoardGameBackend Description "BoardGame Hub Backend API"
nssm set BoardGameBackend Start SERVICE_AUTO_START

# Avvia servizio
nssm start BoardGameBackend
```

---

## 7. Configura Frontend come Servizio

```powershell
# Installa serve globalmente
npm install -g serve

# Trova path di serve
$servePath = (Get-Command serve).Source

# Installa servizio frontend
nssm install BoardGameFrontend $servePath
nssm set BoardGameFrontend AppParameters "-s build -l 3000"
nssm set BoardGameFrontend AppDirectory "C:\BoardGameHub\frontend"
nssm set BoardGameFrontend AppStdout "C:\BoardGameHub\logs\frontend_stdout.log"
nssm set BoardGameFrontend AppStderr "C:\BoardGameHub\logs\frontend_stderr.log"
nssm set BoardGameFrontend Description "BoardGame Hub Frontend"
nssm set BoardGameFrontend Start SERVICE_AUTO_START

# Avvia servizio
nssm start BoardGameFrontend
```

---

## 8. Configurazione Firewall

```powershell
# Apri porta Frontend (3000)
New-NetFirewallRule -DisplayName "BoardGame Frontend" -Direction Inbound -Protocol TCP -LocalPort 3000 -Action Allow

# Apri porta Backend (8001)
New-NetFirewallRule -DisplayName "BoardGame Backend" -Direction Inbound -Protocol TCP -LocalPort 8001 -Action Allow
```

---

## 9. Gestione Servizi

### PowerShell

```powershell
# Stato servizi
Get-Service BoardGameBackend, BoardGameFrontend

# Avvia servizi
Start-Service BoardGameBackend, BoardGameFrontend

# Ferma servizi
Stop-Service BoardGameBackend, BoardGameFrontend

# Restart servizi
Restart-Service BoardGameBackend, BoardGameFrontend
```

### NSSM

```powershell
# Stato
nssm status BoardGameBackend
nssm status BoardGameFrontend

# Modifica configurazione
nssm edit BoardGameBackend

# Rimuovi servizio
nssm remove BoardGameBackend confirm
```

---

## 10. (Opzionale) IIS come Reverse Proxy

### Installa IIS e Moduli

```powershell
# Installa IIS
Install-WindowsFeature -Name Web-Server -IncludeManagementTools

# Installa URL Rewrite e ARR
# Scarica e installa manualmente:
# - URL Rewrite: https://www.iis.net/downloads/microsoft/url-rewrite
# - ARR: https://www.iis.net/downloads/microsoft/application-request-routing
```

### Configurazione web.config

Crea `C:\inetpub\wwwroot\boardgame\web.config`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <system.webServer>
        <rewrite>
            <rules>
                <rule name="API Proxy" stopProcessing="true">
                    <match url="^api/(.*)" />
                    <action type="Rewrite" url="http://localhost:8001/api/{R:1}" />
                </rule>
                <rule name="Frontend Proxy" stopProcessing="true">
                    <match url="(.*)" />
                    <action type="Rewrite" url="http://localhost:3000/{R:1}" />
                </rule>
            </rules>
        </rewrite>
    </system.webServer>
</configuration>
```

---

## 11. Backup Automatico

Crea `C:\BoardGameHub\backup.ps1`:

```powershell
$BackupDir = "C:\BoardGameHub\backups"
$Date = Get-Date -Format "yyyyMMdd_HHmmss"
$BackupPath = "$BackupDir\mongo_$Date"

# Crea directory se non esiste
New-Item -ItemType Directory -Force -Path $BackupDir

# Esegui backup
& "C:\Program Files\MongoDB\Server\6.0\bin\mongodump.exe" --db boardgame_hub --out $BackupPath

# Rimuovi backup più vecchi di 7 giorni
Get-ChildItem $BackupDir -Directory | Where-Object { $_.CreationTime -lt (Get-Date).AddDays(-7) } | Remove-Item -Recurse
```

### Schedula Task

```powershell
# Crea scheduled task per backup giornaliero alle 2:00
$Action = New-ScheduledTaskAction -Execute "PowerShell.exe" -Argument "-File C:\BoardGameHub\backup.ps1"
$Trigger = New-ScheduledTaskTrigger -Daily -At 2:00AM
Register-ScheduledTask -TaskName "BoardGameBackup" -Action $Action -Trigger $Trigger -User "SYSTEM"
```

---

## Troubleshooting

### Servizio non si avvia

```powershell
# Controlla log
Get-Content C:\BoardGameHub\logs\backend_stderr.log -Tail 50
Get-Content C:\BoardGameHub\logs\frontend_stderr.log -Tail 50

# Controlla Event Viewer
Get-EventLog -LogName Application -Source "nssm" -Newest 20
```

### Errore connessione MongoDB

```powershell
# Verifica servizio MongoDB
Get-Service MongoDB

# Test connessione
& "C:\Program Files\MongoDB\Server\6.0\bin\mongosh.exe" --eval "db.stats()"
```

### Problemi permessi

```powershell
# Esegui PowerShell come Administrator
# Verifica permessi cartella
icacls C:\BoardGameHub
```
