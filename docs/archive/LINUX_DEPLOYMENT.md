> **OBSOLETO — archiviato il 2026-11-23 (task D0).** Basato sulla prima versione del progetto (MongoDB, Docker Compose, Supervisor), non sul codice attuale (PostgreSQL, Drone, systemd).
> Il deploy reale (Drone + systemd) è documentato in [`docs/DEPLOYMENT.md`](../DEPLOYMENT.md).

# Deployment su Linux (RHEL/CentOS/Rocky Linux)

## Prerequisiti

- RHEL 8+ / CentOS Stream 8+ / Rocky Linux 8+
- Accesso root o sudo
- Connessione internet

---

## 1. Installazione MongoDB

### Aggiungi Repository MongoDB

```bash
# Crea file repo
sudo tee /etc/yum.repos.d/mongodb-org-6.0.repo << 'EOF'
[mongodb-org-6.0]
name=MongoDB Repository
baseurl=https://repo.mongodb.org/yum/redhat/$releasever/mongodb-org/6.0/x86_64/
gpgcheck=1
enabled=1
gpgkey=https://www.mongodb.org/static/pgp/server-6.0.asc
EOF
```

### Installa e Avvia MongoDB

```bash
# Installa
sudo yum install -y mongodb-org

# Avvia servizio
sudo systemctl start mongod
sudo systemctl enable mongod

# Verifica
sudo systemctl status mongod
mongosh --eval "db.stats()"
```

---

## 2. Installazione Python 3.11

```bash
# Installa dipendenze
sudo yum install -y gcc openssl-devel bzip2-devel libffi-devel zlib-devel

# Installa Python 3.11 (RHEL 8+)
sudo yum install -y python3.11 python3.11-pip python3.11-devel

# Oppure da source (se non disponibile nei repo)
cd /tmp
wget https://www.python.org/ftp/python/3.11.7/Python-3.11.7.tgz
tar xzf Python-3.11.7.tgz
cd Python-3.11.7
./configure --enable-optimizations
make altinstall

# Verifica
python3.11 --version
```

---

## 3. Installazione Node.js 18

```bash
# Aggiungi NodeSource repo
curl -fsSL https://rpm.nodesource.com/setup_18.x | sudo bash -

# Installa
sudo yum install -y nodejs

# Installa Yarn
sudo npm install -g yarn

# Verifica
node --version
yarn --version
```

---

## 4. Setup Applicazione

### Crea Utente Applicazione

```bash
sudo useradd -r -m -s /bin/bash boardgame
sudo mkdir -p /opt/boardgame-hub
sudo chown boardgame:boardgame /opt/boardgame-hub
```

### Copia File Applicazione

```bash
# Copia i file nella directory
sudo cp -r /path/to/source/* /opt/boardgame-hub/
sudo chown -R boardgame:boardgame /opt/boardgame-hub
```

### Setup Backend

```bash
sudo su - boardgame
cd /opt/boardgame-hub/backend

# Crea virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Installa dipendenze
pip install --upgrade pip
pip install -r requirements.txt

# Crea file .env
cat > .env << 'EOF'
MONGO_URL=mongodb://localhost:27017
DB_NAME=boardgame_hub
JWT_SECRET=CAMBIA-QUESTA-CHIAVE-SEGRETA-IN-PRODUZIONE
CORS_ORIGINS=http://localhost:3000,http://your-domain.com
EOF

# Test avvio
uvicorn server:app --host 0.0.0.0 --port 8001
# Ctrl+C per fermare
```

### Setup Frontend

```bash
cd /opt/boardgame-hub/frontend

# Crea file .env
cat > .env << 'EOF'
REACT_APP_BACKEND_URL=http://your-server-ip:8001
EOF

# Installa dipendenze
yarn install

# Build per produzione
yarn build
```

---

## 5. Configurazione Systemd

### Backend Service

```bash
sudo tee /etc/systemd/system/boardgame-backend.service << 'EOF'
[Unit]
Description=BoardGame Hub Backend
After=network.target mongod.service
Requires=mongod.service

[Service]
Type=simple
User=boardgame
Group=boardgame
WorkingDirectory=/opt/boardgame-hub/backend
Environment="PATH=/opt/boardgame-hub/backend/venv/bin"
ExecStart=/opt/boardgame-hub/backend/venv/bin/uvicorn server:app --host 0.0.0.0 --port 8001
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

### Frontend Service (con serve)

```bash
# Installa serve globalmente
sudo npm install -g serve

sudo tee /etc/systemd/system/boardgame-frontend.service << 'EOF'
[Unit]
Description=BoardGame Hub Frontend
After=network.target

[Service]
Type=simple
User=boardgame
Group=boardgame
WorkingDirectory=/opt/boardgame-hub/frontend
ExecStart=/usr/bin/serve -s build -l 3000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

### Avvia Servizi

```bash
# Reload systemd
sudo systemctl daemon-reload

# Abilita e avvia servizi
sudo systemctl enable --now boardgame-backend
sudo systemctl enable --now boardgame-frontend

# Verifica stato
sudo systemctl status boardgame-backend
sudo systemctl status boardgame-frontend
```

---

## 6. Configurazione Firewall

```bash
# Apri porte necessarie
sudo firewall-cmd --permanent --add-port=3000/tcp   # Frontend
sudo firewall-cmd --permanent --add-port=8001/tcp   # Backend API
sudo firewall-cmd --reload

# Verifica
sudo firewall-cmd --list-all
```

---

## 7. (Opzionale) Configurazione Nginx Reverse Proxy

```bash
# Installa Nginx
sudo yum install -y nginx

# Configurazione
sudo tee /etc/nginx/conf.d/boardgame.conf << 'EOF'
server {
    listen 80;
    server_name your-domain.com;

    # Frontend
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }

    # Backend API
    location /api {
        proxy_pass http://127.0.0.1:8001;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

# Testa e avvia
sudo nginx -t
sudo systemctl enable --now nginx
```

---

## 8. Gestione Servizi

```bash
# Visualizza log
sudo journalctl -u boardgame-backend -f
sudo journalctl -u boardgame-frontend -f

# Restart servizi
sudo systemctl restart boardgame-backend
sudo systemctl restart boardgame-frontend

# Stop servizi
sudo systemctl stop boardgame-backend boardgame-frontend
```

---

## 9. Backup Automatico

```bash
# Crea script backup
sudo tee /opt/boardgame-hub/backup.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/opt/boardgame-hub/backups"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR
mongodump --db boardgame_hub --out "$BACKUP_DIR/mongo_$DATE"

# Mantieni solo ultimi 7 backup
find $BACKUP_DIR -type d -mtime +7 -exec rm -rf {} \; 2>/dev/null
EOF

sudo chmod +x /opt/boardgame-hub/backup.sh

# Aggiungi a crontab (backup giornaliero alle 2:00)
echo "0 2 * * * /opt/boardgame-hub/backup.sh" | sudo crontab -
```
