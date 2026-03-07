# Deployment con Docker

## Prerequisiti

- Docker Engine 20.10+
- Docker Compose 2.0+

### Installazione Docker

**Ubuntu/Debian:**
```bash
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
```

**RHEL/CentOS:**
```bash
sudo yum install -y yum-utils
sudo yum-config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo yum install docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo systemctl start docker
sudo systemctl enable docker
```

**Windows:**
Scarica e installa [Docker Desktop](https://www.docker.com/products/docker-desktop/)

---

## File Docker Compose

Crea il file `docker-compose.yml` nella root del progetto:

```yaml
version: '3.8'

services:
  mongodb:
    image: mongo:6.0
    container_name: boardgame-mongo
    restart: unless-stopped
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db
    environment:
      - MONGO_INITDB_DATABASE=boardgame_hub
    networks:
      - boardgame-network

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: boardgame-backend
    restart: unless-stopped
    ports:
      - "8001:8001"
    environment:
      - MONGO_URL=mongodb://mongodb:27017
      - DB_NAME=boardgame_hub
      - JWT_SECRET=${JWT_SECRET:-your-super-secret-key-change-in-production}
      - CORS_ORIGINS=http://localhost:3000,http://localhost
    depends_on:
      - mongodb
    networks:
      - boardgame-network

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: boardgame-frontend
    restart: unless-stopped
    ports:
      - "3000:3000"
    environment:
      - REACT_APP_BACKEND_URL=http://localhost:8001
    depends_on:
      - backend
    networks:
      - boardgame-network

volumes:
  mongo_data:

networks:
  boardgame-network:
    driver: bridge
```

---

## Dockerfile per Backend

Crea `backend/Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Expose port
EXPOSE 8001

# Run application
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8001"]
```

---

## Dockerfile per Frontend

Crea `frontend/Dockerfile`:

```dockerfile
# Build stage
FROM node:18-alpine as build

WORKDIR /app

COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile

COPY . .
RUN yarn build

# Production stage
FROM node:18-alpine

WORKDIR /app

RUN yarn global add serve

COPY --from=build /app/build ./build

EXPOSE 3000

CMD ["serve", "-s", "build", "-l", "3000"]
```

---

## Comandi di Deployment

### Avvio Completo

```bash
# Crea file .env con le variabili
echo "JWT_SECRET=$(openssl rand -hex 32)" > .env

# Build e avvio
docker-compose up -d --build

# Verifica stato
docker-compose ps

# Visualizza log
docker-compose logs -f
```

### Gestione

```bash
# Stop servizi
docker-compose stop

# Restart servizi
docker-compose restart

# Stop e rimuovi container
docker-compose down

# Stop, rimuovi container E volumi (ATTENZIONE: cancella i dati!)
docker-compose down -v
```

### Aggiornamento

```bash
# Pull nuove immagini e rebuild
docker-compose pull
docker-compose up -d --build
```

---

## Backup Database

```bash
# Backup
docker exec boardgame-mongo mongodump --out /data/backup
docker cp boardgame-mongo:/data/backup ./backup_$(date +%Y%m%d)

# Restore
docker cp ./backup boardgame-mongo:/data/backup
docker exec boardgame-mongo mongorestore /data/backup
```

---

## Troubleshooting

### Container non si avvia
```bash
docker-compose logs backend
docker-compose logs frontend
```

### Errore connessione MongoDB
```bash
# Verifica che MongoDB sia running
docker-compose ps mongodb

# Test connessione
docker exec -it boardgame-mongo mongosh --eval "db.stats()"
```

### Permessi Docker (Linux)
```bash
sudo usermod -aG docker $USER
newgrp docker
```
