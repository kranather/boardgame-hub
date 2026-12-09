# Modello dati

Schema PostgreSQL di BoardGame Hub, ricavato da `backend/app/orm_models/`, dai DTO di `backend/app/repositories/models/` e dalle migrazioni Alembic (task D2, 2026-11-23; revisione `8d9e0f1a2b3c`; tabelle di F6-01 aggiunte il 2026-12-04, revisione `2b3c4d5e6f7a`). Lo schema si crea **solo** con `alembic upgrade head`; `alembic check` (anche nei test) garantisce che ORM e migrazioni coincidano.

Membri e inviti dei gruppi, partecipanti e sondaggi delle sessioni sono **tabelle** (F6-01, dicembre 2026). Restano **JSONB** dentro una riga i giochi di una libreria, le espansioni del gioco fisso, i dati dei giochi presi da BGG, gli account OAuth e i dati delle notifiche.

## Diagramma

Le linee tra tabelle sono **foreign key** (dal F4-14, migrazione `1c2d3e4f5a6b`); quelle con `(JSONB)` sono relazioni **logiche**, id dentro un array JSONB, che il database non può vincolare.

| Foreign key | Se si cancella l'elemento a cui punta |
|---|---|
| `oauth_tokens.user_id → users` | cancella i token (`CASCADE`) |
| `import_jobs.user_id → users` | cancella l'import (`CASCADE`) |
| `notifications.user_id → users` | cancella le notifiche (`CASCADE`) |
| `user_libraries.user_id → users` | cancella la libreria (`CASCADE`) |
| `gamesessions.play_group_id → playgroups` | cancella le sessioni del gruppo (`CASCADE`) |
| `gamesessions.created_by → users` | **rifiuta** (l'utente non si cancella finché ha sessioni create) |
| `gamesessions.fixed_boardgame_id`, `final_boardgame_id → boardgames` | **rifiuta** |
| `users.preferred_group_id → playgroups` | mette `NULL` (`SET NULL`) |
| `playgroups.created_by → users` | **rifiuta** |

Il rifiuto non è un problema per la cancellazione dell'account ([`AUTH.md`](AUTH.md#cancellazione-dellaccount)): prima di cancellare l'utente, gruppi e sessioni che ha creato passano a un admin del gruppo.

```mermaid
erDiagram
    users ||--o| user_libraries : "user_id (PK)"
    users ||--o{ oauth_tokens : "FK user_id, ON DELETE CASCADE"
    users ||--o{ notifications : "FK user_id, ON DELETE CASCADE"
    users ||--o{ playgroups : "FK created_by"
    playgroups ||--o{ gamesessions : "FK play_group_id, ON DELETE CASCADE"
    users ||--o{ gamesessions : "FK created_by"
    boardgames ||--o{ gamesessions : "FK fixed_ / final_boardgame_id"
    playgroups ||--o{ playgroup_members : "FK playgroup_id, ON DELETE CASCADE"
    users ||--o{ playgroup_members : "FK user_id, ON DELETE CASCADE"
    playgroups ||--o{ playgroup_invitations : "FK playgroup_id, ON DELETE CASCADE"
    gamesessions ||--o{ session_participants : "FK gamesession_id, ON DELETE CASCADE"
    gamesessions ||--o{ session_polls : "FK gamesession_id, ON DELETE CASCADE"
    session_polls ||--o{ poll_options : "FK poll_id, ON DELETE CASCADE"
    poll_options ||--o{ poll_votes : "FK option_id, ON DELETE CASCADE"
    users ||--o{ poll_votes : "FK user_id, ON DELETE CASCADE"
    users ||--o{ session_participants : "FK user_id, ON DELETE CASCADE"
    boardgames }o--o{ user_libraries : "user_libraries.games[] (JSONB)"
    users ||--o| email_verification_tokens : "email"

    users {
        uuid id PK
        text email "unico case-insensitive"
        text nickname "unico case-insensitive"
        text password_hash
        jsonb oauth_accounts
        jsonb notification_settings
        text calendar_token "unico"
    }
    playgroups {
        uuid id PK
        text name
        uuid created_by
    }
    playgroup_members {
        uuid playgroup_id PK
        uuid user_id PK
        text role "admin | member"
        text preferred_color
    }
    playgroup_invitations {
        uuid id PK
        uuid playgroup_id
        text code
        bool used
    }
    gamesessions {
        uuid id PK
        uuid play_group_id
        uuid created_by
        enum status
    }
    boardgames {
        uuid id PK
        text canonical_name
        text bgg_id "unico se valorizzato"
        jsonb player_count
        jsonb metadata_sources
    }
    user_libraries {
        uuid user_id PK
        jsonb games
    }
    notifications {
        uuid id PK
        uuid user_id
        enum notification_type
        bool read
        jsonb data
    }
    oauth_tokens {
        uuid user_id PK
        text provider PK
        bytea refresh_token_enc
    }
    email_verification_tokens {
        text token PK
        text email "unico"
        timestamptz expires_at
    }
```

## Tabelle

### `users`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `id` | uuid | no | PK, default `gen_random_uuid()` |
| `email` | text | no | Salvata in minuscolo; indice unico `ix_users_email_lower` su `lower(email)` (F1-09) |
| `nickname` | text | no | Indice unico `ix_users_nickname_lower` su `lower(nickname)` |
| `password_hash` | text | no | bcrypt (costo 12); per gli utenti Google è l'hash di un valore casuale |
| `avatar_url`, `bgg_username` | text | sì | `avatar_url`: indirizzo della foto, non l'immagine. Al login Google viene aggiornato con la foto attuale di Google, se l'utente non ne ha messa una sua nelle impostazioni (GH-8) |
| `theme_preference` | varchar | no | default ORM `light`; la registrazione scrive `dark` |
| `is_email_verified` | boolean | no | |
| `created_at` | timestamptz | no | |
| `preferred_color` | text | sì | Colore globale (ogni gruppo può averne uno proprio, vedi `members`) |
| `token_version` | integer | no | default 0. Ogni token porta la versione con cui è stato emesso; "esci da tutti i dispositivi" la alza e i token più vecchi smettono di valere (F5-10) |
| `preferred_group_id` | uuid | sì | Gruppo preferito: FK → `playgroups.id`, `ON DELETE SET NULL` (un gruppo cancellato smette di essere preferito da solo). `PATCH /users/me` lo accetta solo se il gruppo esiste (404) e l'utente ne è membro (403) |
| `oauth_accounts` | jsonb array | no | vedi sotto |
| `notification_settings` | jsonb object | sì | `{"email_enabled": bool, "in_app_enabled": bool}` |
| `calendar_token` | text | sì | Token del feed ICS personale; indice unico `ix_users_calendar_token` |
| `google_calendar_id` | text | sì | Calendario Google dedicato, creato dall'app |
| `google_calendar_name` | text | no | default `BoardGameHub - Sessions` |
| `google_calendar_integration_enabled` | boolean | no | default `false` |

### `playgroups`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `id` | uuid | no | PK |
| `name` | text | no | 1-60 caratteri, senza caratteri di controllo (validato dall'API) |
| `created_by` | uuid | no | Utente creatore (FK → `users.id`) |
| `created_at` | timestamptz | no | |

Membri e inviti sono tabelle (F6-01a), vedi sotto.

### `playgroup_members`

Solo i membri **attuali**: chi esce o viene rimosso sparisce (e viene ritirato dalle sessioni aperte, F1-19).

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `playgroup_id` | uuid | no | PK, FK → `playgroups.id` ON DELETE CASCADE |
| `user_id` | uuid | no | PK, FK → `users.id` ON DELETE CASCADE (indice `ix_playgroup_members_user_id`: i gruppi di un utente) |
| `role` | text | no | `admin` o `member` (`CHECK`) |
| `joined_at` | timestamptz | no | Il più anziano è il primo; il più anziano diventa admin se esce l'ultimo (F6-06) |
| `preferred_color` | text | sì | Colore scelto per questo gruppo |

### `playgroup_invitations`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `id` | uuid | no | PK |
| `playgroup_id` | uuid | no | FK → `playgroups.id` ON DELETE CASCADE |
| `code` | text | no | Indice parziale `ix_playgroup_invitations_code_unused` sui codici non usati |
| `created_by` | uuid | no | FK → `users.id` ON DELETE CASCADE |
| `created_at` | timestamptz | no | |
| `used` | boolean | no | |
| `used_by` | uuid | sì | FK → `users.id` ON DELETE SET NULL |

### `gamesessions`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `id` | uuid | no | PK |
| `play_group_id` | uuid | no | Gruppo (FK → `playgroups.id`, `ON DELETE CASCADE`: eliminando il gruppo si eliminano le sue sessioni) |
| `created_by` | uuid | no | |
| `created_at` | timestamptz | no | |
| `status` | enum `gamesessionstate` | no | `PROPOSED`, `VOTING`, `TIE_BREAK`, `CLOSED`, `CANCELLED` |
| `deadline` | timestamptz | sì | Scadenza dei voti |
| `date_selection_type`, `game_selection_type` | enum `gamesessionselectiontype` | no | `FIXED` o `POLL` |
| `fixed_date` | timestamptz | sì | Data scelta alla creazione (se `FIXED`) |
| `fixed_boardgame_id` | uuid | sì | Gioco scelto alla creazione |
| `fixed_expansion_ids` | jsonb array | sì | Id delle espansioni del gioco fisso |
| `final_date`, `final_boardgame_id` | timestamptz / uuid | sì | Esito: valorizzati alla chiusura (o subito se `FIXED`) |
| `summary` | text | sì | Titolo breve "Gruppo - Gioco" usato per il calendario |

Gli stati e le regole di chiusura sono descritti in [`GAME_SESSIONS.md`](GAME_SESSIONS.md).

### `session_participants`

I partecipanti di una sessione (F6-01b). Il creatore parte `accepted`, gli invitati `pending`. Le righe restano anche dopo l'uscita dal gruppo (storico), con `status` = `declined` nelle sessioni ancora aperte.

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `gamesession_id` | uuid | no | PK, FK → `gamesessions.id` ON DELETE CASCADE |
| `user_id` | uuid | no | PK, FK → `users.id` ON DELETE CASCADE (indice `ix_session_participants_user_id`: le sessioni di un utente) |
| `position` | smallint | no | Ordine dell'elenco (quello dei membri del gruppo alla creazione) |
| `status` | text | no | `pending`, `accepted` o `declined` (`CHECK`) |
| `responded_at` | timestamptz | sì | |


### `session_polls`, `poll_options`, `poll_votes`

I sondaggi di una sessione (F6-01c): al più uno per tipo (`UNIQUE (gamesession_id, poll_type)`), presenti solo se la selezione è `POLL`.

| Tabella | Colonne | Note |
|---|---|---|
| `session_polls` | `id` PK, `gamesession_id` (FK, CASCADE), `poll_type` | `date` o `boardgame` (`CHECK`) |
| `poll_options` | `id` PK, `poll_id` (FK, CASCADE), `position`, `option_date` + `option_time` **oppure** `boardgame_id` (FK → `boardgames.id`) + `expansion_ids` (`uuid[]`) | Un giorno o un gioco, mai entrambi (`CHECK`); `position` è l'ordine in cui sono state aggiunte |
| `poll_votes` | `option_id` + `user_id` PK (FK, CASCADE entrambe), `expansion_ids` (`uuid[]`), `voted_at` | Un utente può votare più opzioni dello stesso sondaggio, una volta ciascuna; indice `ix_poll_votes_user_id` |

I voti di chi rifiuta o esce dal gruppo vengono rimossi (F1-19, F1-20). Il codice continua a leggere `date_poll` e `game_poll` della sessione nella forma di prima (`{id, poll_type, options, votes}`): sono proprietà di `GameSessionTable` costruite da queste tabelle.

### `boardgames`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `id` | uuid | no | PK |
| `canonical_name` | text | no | |
| `normalized_name` | text | no | `normalize_game_name(canonical_name)`, scritto alla creazione; indice `ix_boardgames_normalized_name` per la deduplica (F4-05). Se la funzione cambia, serve una migrazione che lo ricalcoli |
| `min_players`, `max_players`, `playing_time`, `year_released` | integer | sì | |
| `player_count` | jsonb object | sì | Raccomandazione per numero di giocatori, vedi sotto |
| `genres`, `categories` | text[] | sì | Meccaniche e categorie BGG; l'ORM scrive `[]` ma il DB non ha default: una riga con NULL si legge come lista vuota (validator di `BoardGameDb`, F4-13) |
| `weight`, `average_rating` | float | sì | Peso e voto medio BGG |
| `image_url`, `description` | text | sì | `image_url`: l'immagine originale su BGG (`__original`, circa 200-800 KB), usata nel dettaglio del gioco |
| `thumbnail_url` | text | sì | La miniatura di BGG (circa 200×150, pochi KB): liste e prima immagine della griglia della libreria (GH-12, migrazione `3c4d5e6f7a8b`). Vuota per i giochi importati prima: la riempie il prossimo import BGG |
| `metadata_sources` | jsonb array | no | Da dove arrivano i dati, vedi sotto |
| `bgg_id` | varchar | sì | Indice unico **parziale** `boardgames_bgg_id_unique WHERE bgg_id IS NOT NULL` (i giochi inseriti a mano prima di Q7 non hanno `bgg_id`) |
| `subtype` | varchar | sì | Tipo BGG: `boardgame` (gioco base) o `boardgameexpansion` |
| `parent_bgg_id` | varchar | sì | Per le espansioni: `bgg_id` del gioco base |
| `created_at` | timestamptz | no | |

Deduplica all'import: stesso `bgg_id` = stesso gioco; altrimenti confronto del nome normalizzato solo con i giochi manuali (F1-11), con una query indicizzata su `normalized_name` (F4-05).

### `user_libraries`

Una riga per utente (`user_id` PK, creata alla registrazione) con l'array JSONB `games`.

### `notifications`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `id` | uuid | no | PK |
| `user_id` | uuid | no | Destinatario (FK → `users.id`, `ON DELETE CASCADE`); indice `ix_notifications_user_id_created_at` |
| `notification_type` | enum `notificationtype` | no | `SESSION_INVITE`, `SESSION_CANCELLED`, `SESSION_TIE_BREAK`, `SESSION_CLOSED`, `GROUP_INVITE`, `GROUP_INVITE_RESPONSE` |
| `title`, `message` | text | no | Testo già pronto (in inglese) |
| `read` | boolean | no | |
| `created_at` | timestamptz | no | |
| `data` | jsonb object | sì | Riferimenti: `{"session_id", "group_id", "invited_by_user_id", "invite_response"}`, tutti facoltativi; `invite_response` = `accepted` / `declined` dopo la risposta a un `GROUP_INVITE` |

### `oauth_tokens`

PK (`user_id`, `provider`); FK `user_id → users.id ON DELETE CASCADE`. `refresh_token_enc` e `access_token_enc` sono **cifrati** con Fernet (`TOKEN_ENCRYPTION_KEY`); `access_token_exp`, `updated_at`. `provider` oggi vale solo `google`. Il ruolo applicativo riceve i permessi su questa tabella dalla migrazione stessa.

### `email_verification_tokens`

`token` (PK), `email` (unico: un solo token attivo per email, un nuovo invio lo sostituisce), `expires_at` è un `timestamptz` (dal F4-17; prima era un testo ISO).

### `import_jobs`

L'import della collezione BGG di ogni utente (F4-06): una riga per utente, l'ultimo import. `user_id` (PK, FK → `users.id`, `ON DELETE CASCADE`), `status` (`running`, `done`, `error`), i contatori `total`, `processed`, `imported`, `skipped`, `errors`, `games` (array JSONB dei nomi aggiunti, al massimo 200), `error_message`, `started_at`, `updated_at`. Un nuovo import sostituisce la riga solo se non è `running` (una sola istruzione: due clic non avviano due import); la conferma dell'utente (`acknowledge`) la cancella.

### `alembic_version`

Revisione corrente dello schema (`SELECT version_num FROM alembic_version;`).

## Colonne JSONB

Dal 2026-04-15 ogni colonna JSONB ha un vincolo `CHECK` sul tipo (`<tabella>_<colonna>_jsonb_type_chk`: array o oggetto, oppure `null` dove la colonna è nullable), creato `NOT VALID`: vale per le scritture nuove, le righe preesistenti non sono state rivalidate. Il contenuto interno non è vincolato dal DB, solo dai modelli Pydantic. Gli UUID dentro il JSON sono stringhe, le date stringhe ISO 8601.

### `boardgames.player_count`

```json
{"2": "Not Recommended", "3": "Best", "4": "Recommended"}
```
Chiavi = numero di giocatori (stringa), valori = `Best`, `Recommended`, `Not Recommended` (sondaggio BGG).

### `boardgames.metadata_sources[]`

```json
{"source": "manual | boardgamegeek | other", "data": {"...": "..."}, "last_updated": "..."}
```

### `user_libraries.games[]`

```json
{"boardgame_id": "uuid", "is_visible": true, "added_at": "..."}
```
`is_visible = false` esclude il gioco dai giochi proposti per le sessioni (`available-games`). Si cambia dalla libreria con l'icona a occhio su ogni gioco (F5-14).

### `users.oauth_accounts[]`

```json
{"provider": "google", "email": "...", "granted_scopes": ["openid", "..."]}
```

## Note pratiche

- **Enum nel DB vs nel JSON**: le colonne enum PostgreSQL salvano il **nome** in maiuscolo (`status = 'VOTING'`, `notification_type = 'GROUP_INVITE'`), mentre dentro il JSONB e nell'API si usano i valori minuscoli (`"status": "accepted"`, `"status": "voting"`). Nelle query a mano: `WHERE status = 'VOTING' AND p->>'status' = 'accepted'`.
- **Elenchi per utente**: i gruppi e le sessioni di un utente si cercano nelle tabelle `playgroup_members` e `session_participants` (indici su `user_id`). Gli indici GIN sul JSONB (F4-15) non ci sono più: sono andati con le colonne che servivano (F6-01a, F6-01b).
- **Indici sulle query frequenti** (F4-16): `ix_gamesessions_play_group_id` (le sessioni di un gruppo, e la cascata della foreign key), `ix_gamesessions_status_deadline` (lo scheduler delle scadenze), `ix_notifications_user_id_created_at` (le notifiche di un utente, dalla più recente; sostituisce `ix_notifications_user_id`, di cui `user_id` è la prima colonna).
