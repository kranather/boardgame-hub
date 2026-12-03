# Database dei server

Come si prepara il database di un ambiente e come si verifica che l'app possa usarlo. Lo schema (tabelle, indici) lo crea **solo** Alembic: qui ci sono database, ruoli e permessi.

| File | Cosa fa |
|---|---|
| [`boardgame_hub.sql`](boardgame_hub.sql) | crea i due ruoli e il database, con i permessi di default per le tabelle che creerà Alembic |
| [`check_app_privileges.sql`](check_app_privileges.sql) | dopo ogni migrazione: controlla che il ruolo dell'app possa leggere e scrivere ogni tabella (sola lettura) |

## Ambienti

Server PostgreSQL 15 su `192.168.1.106`. Nomi secondo [`ENVIRONMENTS.md`](../ENVIRONMENTS.md):

| Ambiente | Database | Ruolo delle migrazioni | Ruolo dell'app |
|---|---|---|---|
| production | `boardgame_hub` | `boardgame_hub_migrations` | `boardgame_hub_app` |
| testing | `boardgame_hub_testing` | `boardgame_hub_migrations_testing` | `boardgame_hub_app_testing` |
| development | `boardgame_hub_dev` | `boardgame_hub_migrations_dev` | `boardgame_hub_app_dev` |

- Il DB di produzione è stato creato a mano il 2026-11-26, vuoto: lo schema arriva con la prima migrazione. È questa la configurazione che `boardgame_hub.sql` riproduce.
- `boardgame_hub_testing` è il DB che finora usava il server `boardgame`. Diventerà il DB dell'ambiente testing e tiene il suo nome (decisione Q16 del piano).
- I ruoli di sviluppo si chiamavano `boardgame_hub_app` e `boardgame_hub_migrations` e sono stati rinominati con `_dev`, senza cambiare le password. Un `backend/.env` locale che punta al DB di sviluppo condiviso deve usare i nomi nuovi.
- `pg_hba.conf` accetta connessioni con password da tutta la LAN, quindi anche dai container della produzione (CT 170, `192.168.1.170`) e di Woodpecker (CT 105).

## Perché due ruoli

- **Migrazioni:** crea e modifica lo schema, ed è proprietario delle tabelle. Lo usano solo `alembic upgrade head` e la pipeline, con `DATABASE_URL_MIGRATIONS`.
- **App:** solo `SELECT`, `INSERT`, `UPDATE` e `DELETE`. Non può creare né modificare tabelle. Lo usa il backend, con `DATABASE_URL_APP`.

Le tabelle create dal ruolo delle migrazioni diventano accessibili al ruolo dell'app grazie a:

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE <migrazioni> IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO <app>;
```

`FOR ROLE` è indispensabile. Senza, i permessi di default valgono solo per gli oggetti creati da chi esegue il comando (di solito `postgres`), non per quelli creati da Alembic. Il vecchio modello di questo file non lo aveva. Una prova su un DB vuoto lo ha confermato: senza `FOR ROLE` la verifica trova 28 permessi mancanti su 8 tabelle, con `FOR ROLE` nessuno.

Dalla migrazione `0f1a2b3c4d5e` (2026-12-04) è la pipeline stessa a impostarlo: la migrazione, eseguita dal ruolo delle migrazioni, lancia `ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO <app>` (senza `FOR ROLE`, perché vale per chi la esegue), così ogni tabella creata dopo è già accessibile all'app. È nata perché il DB di testing non aveva i permessi di default e lo step `db-privileges` si è fermato sulle tabelle di F6-01a. Lo step `db-privileges` resta il controllo.

La migrazione `20260418_add_oauth_tokens_table` concede comunque i permessi su `oauth_tokens` al ruolo di `DATABASE_URL_APP`. Lo fa per i DB creati prima di questa regola. Se la variabile manca, salta il `GRANT` senza errori. Per questo **lo step delle migrazioni deve ricevere anche `DATABASE_URL_APP`**: lo fa lo step `migrate` di Woodpecker ([`.woodpecker/production.yaml`](../../.woodpecker/production.yaml)).

## Nuovo ambiente

Ogni comando richiede accesso al server del DB come superutente. Le password non vanno in chat né nei file. I comandi per il server si danno uno alla volta, in un blocco ⚠️ AZIONE RICHIESTA.

1. **Database e ruoli.** `\password` chiede le due password, che vanno salvate nel password manager e poi nei segreti della CI:
   ```
   psql -h 192.168.1.106 -U postgres -v db=<db> -v migrations=<ruolo_migrazioni> -v app=<ruolo_app> -f docs/database/boardgame_hub.sql
   ```
2. **Prima migrazione**, dalla pipeline o a mano da `backend/`, con **entrambi** gli URL impostati: `DATABASE_URL_MIGRATIONS` con il ruolo delle migrazioni, `DATABASE_URL_APP` con quello dell'app.
   ```
   python -m alembic upgrade head
   ```
3. **Verifica**, da ripetere dopo ogni migrazione:
   ```
   psql -h 192.168.1.106 -U <ruolo_migrazioni> -d <db> -v app=<ruolo_app> -f docs/database/check_app_privileges.sql
   ```
   Risultato atteso: un numero di tabelle maggiore di 0 e tutte le altre query con `(0 rows)`. Se una tabella compare tra i permessi mancanti, i permessi di default non erano attivi quando è stata creata. Si corregge con `GRANT SELECT, INSERT, UPDATE, DELETE ON <tabella> TO <ruolo_app>;`, che è una **MODIFICA**: va fatta dopo un backup.
