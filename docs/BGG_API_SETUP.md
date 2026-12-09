# Configurazione BoardGameGeek API

## Requisiti (Ottobre 2025+)

A partire da **ottobre 2025**, BoardGameGeek richiede un token di autenticazione per utilizzare la sua API XML.

---

## Come Ottenere il Token BGG

### 1. Crea un Account BGG
Se non ne hai uno, registrati su [boardgamegeek.com](https://boardgamegeek.com)

### 2. Genera un API Token

1. Accedi al tuo account BGG
2. Vai su **Profile → Edit Profile**
3. Cerca la sezione **API Access** o **Developer**
4. Clicca su **Generate API Token**
5. Copia il token generato

> **Nota**: Il token è personale e non deve essere condiviso. Trattalo come una password.

---

## Configurazione nel Progetto

### File Backend `.env`

Aggiungi il token nel file `/backend/.env`:

```ini
# BoardGameGeek API Token (required since October 2025)
BGG_API_TOKEN=il-tuo-token-qui
```

### Docker Compose

Se usi Docker, aggiungi la variabile nel file `.env` nella root:

```ini
BGG_API_TOKEN=il-tuo-token-qui
```

E aggiorna `docker-compose.yml`:

```yaml
services:
  backend:
    environment:
      - BGG_API_TOKEN=${BGG_API_TOKEN}
```

---

## Verifica Configurazione

Puoi verificare se il token è configurato chiamando:

```bash
curl http://localhost:8001/api/bgg/status
```

Risposta con token configurato:
```json
{
  "token_configured": true,
  "message": "BGG API token is configured"
}
```

Risposta senza token:
```json
{
  "token_configured": false,
  "message": "BGG API token not configured. Set BGG_API_TOKEN in .env file."
}
```

---

## Errori Comuni

| Errore | Causa | Soluzione |
|--------|-------|-----------|
| `503 - BGG API token not configured` | Token mancante | Aggiungi `BGG_API_TOKEN` nel file `.env` |
| `401 - BGG API token is invalid or expired` | Token non valido | Rigenera il token su BGG |
| `502 - BGG API temporarily unavailable` | BGG non raggiungibile | Riprova più tardi |

---

## Funzionalità che Richiedono il Token

- **Ricerca giochi** (`/api/bgg/search`)
- **Import singolo gioco** (`/api/bgg/import/{bgg_id}`)
- **Import collezione completa** (`/api/bgg/import-collection/start`, poi `status` e `acknowledge`: job asincrono)

> **Nota**: BoardGameGeek è l'unica fonte dei giochi: senza token BGG non se ne possono aggiungere. L'inserimento manuale è stato tolto (Q7, 2026-12-09).

---

## Limiti API BGG

BoardGameGeek impone alcuni limiti:

- **Rate limiting**: ~2 richieste al secondo
- **Collection requests**: Possono essere messe in coda (risposta 202)
- **Timeout**: Le richieste potrebbero richiedere fino a 30 secondi

L'applicazione gestisce automaticamente questi limiti con retry e backoff.
