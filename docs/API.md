# API — indice degli endpoint

Tutti gli endpoint sono sotto `/api`. La documentazione interattiva con schemi di richiesta e risposta è generata da FastAPI: **`/docs`** (Swagger) e `/openapi.json` sul backend (es. `http://localhost:8001/docs`). Questa pagina aggiunge **chi può chiamare cosa** (task D3, 2026-11-23); i permessi di gruppi e sessioni sono verificati da `backend/tests/test_authorization_matrix.py`.

Legenda: **pubblico** = senza autenticazione; **utente** = qualsiasi utente autenticato (JWT Bearer o cookie, vedi [`AUTH.md`](AUTH.md)); **membro** / **admin** = del gruppo coinvolto; **partecipante** = invitato alla sessione e ancora membro del gruppo.

Risposte: ogni endpoint JSON dichiara il suo modello (`response_model`), quindi `/docs` mostra lo schema di tutte; le conferme (uscire da un gruppo, votare, annullare…) rispondono `{"message": "…"}` e la cancellazione degli eventi passati `{"deleted": n}`. Fanno eccezione i reindirizzamenti (verifica email, login Google) e il feed ICS; un test controlla che non se ne aggiungano altri senza modello.

Errori comuni: 401 token assente o non valido; 403 permesso mancante; 404 risorsa inesistente (o non visibile); 409 stato incompatibile; 422 parametri non validi (es. id non UUID). Il campo `detail` contiene il messaggio.

## Servizio

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| GET | `/` | pubblico | Nome e versione dell'API |
| GET | `/health` | pubblico | `{"status": "healthy"}` (non controlla il DB) |

## Autenticazione — `/auth`

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| POST | `/auth/register` | pubblico | Crea l'account e invia la verifica; nessun token in risposta |
| POST | `/auth/resend-verification` | pubblico | Risposta sempre generica; cooldown 60 s per email |
| GET | `/auth/verify-email?token=` | pubblico | Link dell'email; redirect a `APP_URL/auth` |
| POST | `/auth/login` | pubblico | `identifier` = email o nickname → `{access_token, user}` |
| GET | `/auth/me` | utente | Profilo dell'utente corrente |
| POST | `/auth/logout` | pubblico | Cancella il cookie `auth_token` |
| POST | `/auth/refresh` | utente | Nuovo token valido `SESSION_DAYS` da adesso; con il cookie, anche un cookie nuovo (F5-10). L'app lo chiama a ogni avvio |
| POST | `/auth/logout-all` | utente | Esce da tutti i dispositivi: invalida ogni token emesso finora, questo compreso (F5-10) |
| GET | `/auth/google/login` | pubblico | Avvio OAuth web (redirect a Google) |
| GET | `/auth/google/callback` | pubblico | Ritorno da Google; imposta il cookie e reindirizza al frontend |
| POST | `/auth/google/mobile` | pubblico | Login Android con `id_token` (+ `server_auth_code`) → JWT |
| GET | `/auth/google/reauthorize` | utente | Nuovo consenso per il calendario |
| GET | `/auth/google/reauthorize-callback` | utente | Ritorno dalla riautorizzazione |

## Utenti — `/users`

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| PATCH | `/users/me` | utente | Aggiorna avatar, tema (`dark`/`light`), impostazioni notifiche, `bgg_username`, colore, gruppo preferito, nome e attivazione del calendario Google. Il nickname non si cambia. |
| POST | `/users/me/calendar-token` | utente | Genera/rigenera il token del feed ICS |
| POST | `/users/me/google-calendar/delete-past-events` | utente | Cancella dal calendario Google dell'app gli eventi passati |
| DELETE | `/users/me/google-calendar` | utente | Elimina il calendario Google dell'app |
| DELETE | `/users/me` | utente | Cancella l'account e tutti i suoi dati (F6-06). Body `{confirm_nickname, delete_google_calendar?}`: il nickname deve essere quello dell'utente, altrimenti `400`. Vedi [AUTH.md](AUTH.md#cancellazione-dellaccount) |
| GET | `/users/{user_id}` | utente che condivide un gruppo | Profilo pubblico (id, nickname, avatar, colore); 404 per estranei |

## Profili nelle risposte

I gruppi e le sessioni portano già il profilo delle persone che contengono (F4-08), letto con **una sola query** per risposta: il frontend non chiama più `GET /users/{id}` per ogni membro (dal F5-06). L'endpoint resta, per chi serve.

| Dove | Campi aggiunti | Note |
|---|---|---|
| `members[]` di ogni risposta di gruppo | `nickname`, `avatar_url`, `color` | `color` = colore scelto per il gruppo, altrimenti quello globale dell'utente. `preferred_color` resta il colore del gruppo (è quello che l'utente modifica) |
| `participants[]` di ogni risposta di sessione | `nickname`, `avatar_url`, `color` | `color` come sopra, per il gruppo della sessione |

I campi sono `null` solo se l'utente non esiste più. Sono additivi: nessun campo esistente è cambiato.

## Gruppi — `/playgroups`

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| POST | `/playgroups/` | utente | Crea un gruppo; il creatore è admin |
| GET | `/playgroups/` | utente | I propri gruppi |
| GET | `/playgroups/{group_id}` | membro | |
| PATCH | `/playgroups/{group_id}` | admin | Rinomina (1-60 caratteri) |
| DELETE | `/playgroups/{group_id}` | admin | Elimina il gruppo **e le sue sessioni** |
| POST | `/playgroups/{group_id}/invitations` | admin | Nuovo codice d'invito |
| POST | `/playgroups/join/{invite_code}` | utente | Entra con un codice; 400 se già membro |
| POST | `/playgroups/{group_id}/direct-invite` | admin | Invito per nickname o email (notifica + email); risposta sempre "Invite sent!"; 20 richieste ogni 10 min per utente, poi `429` |
| POST | `/playgroups/{group_id}/invite-response` | destinatario dell'invito | Accetta o rifiuta una notifica `group_invite`; 404 senza invito, 409 se già risposto |
| POST | `/playgroups/{group_id}/leave` | membro | 400 per l'ultimo admin se restano altri membri |
| DELETE | `/playgroups/{group_id}/members/{user_id}` | admin | Rimuove un altro membro (non sé stessi: si usa `leave`) |
| PATCH | `/playgroups/{group_id}/members/{user_id}/promote` | admin | Promuove ad admin |
| PATCH | `/playgroups/{group_id}/members/me/color` | membro | Colore nel gruppo |

Uscire o essere rimossi ritira l'utente dalle sessioni aperte del gruppo ([`GAME_SESSIONS.md`](GAME_SESSIONS.md#uscita-dal-gruppo)).

## Sessioni — `/gamesessions`

Regole complete: [`GAME_SESSIONS.md`](GAME_SESSIONS.md).

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| POST | `/gamesessions/` | membro | Crea una sessione |
| GET | `/gamesessions/` | utente | Le proprie sessioni (filtri `group_id`, `status`, `include_closed`) |
| GET | `/gamesessions/{session_id}` | partecipante | |
| POST | `/gamesessions/{session_id}/respond` | partecipante | `accepted` / `declined` |
| POST | `/gamesessions/{session_id}/vote/date` | partecipante `accepted` | Solo in `voting` |
| POST | `/gamesessions/{session_id}/vote/game` | partecipante `accepted` | Solo in `voting`; voti sulle espansioni |
| PATCH | `/gamesessions/{session_id}/cancel` | admin, o creatore ancora membro | |
| POST | `/gamesessions/{session_id}/poll/date/options` | admin | Solo in `voting` |
| DELETE | `/gamesessions/{session_id}/poll/date/options/{option_id}` | admin | Non se l'opzione ha voti |
| POST | `/gamesessions/{session_id}/poll/game/options` | admin | Solo in `voting` |
| DELETE | `/gamesessions/{session_id}/poll/game/options/{option_id}` | admin | Non se l'opzione ha voti |
| POST | `/gamesessions/{session_id}/force-close` | admin | Da `voting` o `tie_break`, con le scelte esplicite |
| GET | `/gamesessions/available-games/{group_id}` | membro | `{group_size, games}`; `source=group` (default) o `creator`. Ogni gioco ha `edition_group` (nome normalizzato): le edizioni dello stesso gioco lo condividono e il wizard le mostra come una voce (F5-15) |

## Giochi — `/boardgames`

Il catalogo dei giochi è **condiviso** tra tutti gli utenti.

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| GET | `/boardgames/` | utente | Catalogo; filtri `search`, `min_players`, `max_players`, `min_time`, `max_time`, `genres`, ... (vedi `/docs`) |
| GET | `/boardgames/{game_id}` | utente | |
| GET | `/boardgames/{game_id}/sources` | utente | Fonti dei metadati |

## Libreria — `/library`

Sempre la libreria **dell'utente corrente**.

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| GET | `/library/` | utente | Giochi posseduti, con `is_visible`. Filtri: `search`; `players=N` (giochi con `min_players <= N <= max_players`); con `players`, `best_only=true` tiene solo i giochi con `player_count[N] = "Best"` (GH-13). `min_players`/`max_players` restano per le app vecchie |
| POST | `/library/{game_id}` | utente | Aggiunge un gioco del catalogo |
| DELETE | `/library/` | utente | Svuota la libreria, compresi i giochi nascosti; risponde `{"deleted": n}`. Catalogo e sessioni non cambiano. `409` se c'è un import della collezione BGG in corso (GH-9) |
| DELETE | `/library/{game_id}` | utente | Rimuove |
| PATCH | `/library/{game_id}/visibility?visible=` | utente | Nasconde/mostra il gioco nelle proposte per le sessioni; 404 se non è in libreria |

## BoardGameGeek — `/bgg`

Dettagli: [`INTEGRATIONS.md`](INTEGRATIONS.md#boardgamegeek-bgg-xml-api2).

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| GET | `/bgg/status` | pubblico | Token BGG configurato? |
| GET | `/bgg/search?query=` | utente | |
| POST | `/bgg/import/{bgg_id}` | utente | Importa e aggiunge alla libreria |
| POST | `/bgg/import-collection/start` | utente | Import asincrono della collezione |
| GET | `/bgg/import-collection/status` | utente | |
| POST | `/bgg/import-collection/acknowledge` | utente | |

## Notifiche — `/notifications`

Sempre le notifiche **dell'utente corrente**.

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| GET | `/notifications/` | utente | `unread_only` (default `false`), `limit` (default 50, max 200), più recenti prima |
| PATCH | `/notifications/{notification_id}/read` | utente | 404 se non è sua |
| PATCH | `/notifications/read-all` | utente | |

## Calendario — `/calendars`

| Metodo | Percorso | Chi | Note |
|---|---|---|---|
| GET | `/calendars/feed.ics?token=` | chi ha il token | Feed ICS personale; 401 con token non valido |
