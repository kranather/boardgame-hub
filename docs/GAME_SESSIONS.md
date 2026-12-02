# Sessioni di gioco

Regole di una sessione di gioco, ricavate da `backend/app/api/gamesessions_router.py` (task D3, 2026-11-23) e dal servizio `backend/app/services/game_session_service.py`, dove dal 2026-12-02 (F4-03) stanno chiusura, spareggio e notifiche. Ogni regola è coperta da test in `backend/tests/` (soprattutto `test_gamesession_state_machine.py`, `test_gamesession_votes.py`, `test_former_member_sessions.py`, `test_declined_votes.py`). Formato dei dati: [`DATA_MODEL.md`](DATA_MODEL.md#gamesessions).

## Stati

```mermaid
stateDiagram-v2
    [*] --> PROPOSED: data e gioco fissi
    [*] --> VOTING: almeno un sondaggio
    VOTING --> CLOSED: gate superato, vincitore unico
    VOTING --> TIE_BREAK: gate superato, pareggio
    VOTING --> CANCELLED: gate superato, nessuno ha accettato
    VOTING --> CLOSED: force-close (admin)
    TIE_BREAK --> CLOSED: force-close (admin)
    PROPOSED --> CANCELLED: cancel
    VOTING --> CANCELLED: cancel
    TIE_BREAK --> CANCELLED: cancel
    CLOSED --> CANCELLED: cancel (solo admin)
    CLOSED --> [*]
    CANCELLED --> [*]
```

| Stato | Significato |
|---|---|
| `proposed` | Data e gioco decisi alla creazione (`final_date` e `final_boardgame_id` valorizzati subito). Non passa mai da solo a `closed`: è già definitiva. |
| `voting` | Almeno uno tra data e gioco è messo ai voti. |
| `tie_break` | Il voto si è chiuso con un pareggio; serve la scelta di un admin. |
| `closed` | Data e gioco finali decisi. |
| `cancelled` | Annullata (a mano, oppure perché nessuno ha accettato). |

## Creazione

`POST /api/gamesessions/` — qualsiasi **membro** del gruppo.

- Partecipanti: tutti i membri del gruppo, oppure solo quelli in `invited_user_ids` (gli id non membri vengono ignorati). Il creatore parte `accepted`, gli altri `pending` e ricevono una notifica `session_invite`.
- Data: `fixed` (`fixed_date`) oppure `poll` (`date_options`, ognuna con data e ora facoltativa). Gioco: `fixed` (`fixed_boardgame_id`, `fixed_expansion_ids`) oppure `poll` (`game_options` con le espansioni proposte).
- Stato iniziale: `voting` se c'è almeno un sondaggio, altrimenti `proposed`.
- `deadline` facoltativa (non viene validata: una scadenza già passata fa scattare la chiusura alla prima lettura).

## Risposta all'invito

`POST /{id}/respond` con `accepted` o `declined` — solo partecipanti che sono **ancora membri** del gruppo.

- Rifiutata su sessioni `closed` / `cancelled` (409); `pending` come risposta non è ammesso (400).
- Si può cambiare idea finché la sessione è aperta.
- **Rifiutare cancella i propri voti** (F1-20): chi non viene non decide data e gioco. Chi poi riaccetta deve rivotare.
- Se dopo la risposta nessuno è più `pending`, si valuta subito la chiusura (sotto).

## Voto

`POST /{id}/vote/date` e `POST /{id}/vote/game` con `option_ids` (più opzioni ammesse) — solo partecipanti **`accepted`** e ancora membri, solo in `voting` (400 negli altri stati, anche in `tie_break`).

- Un nuovo voto **sostituisce** i precedenti dello stesso utente su quel sondaggio; `option_ids: []` ritira i propri voti.
- Id duplicati contano una volta; id che non sono opzioni del sondaggio → 400.
- Voto sul gioco: `expansion_votes` (`{option_id: [expansion_id, ...]}`) solo per opzioni votate e solo con espansioni offerte da quell'opzione.
- Dopo ogni voto si valuta la chiusura.

## Chiusura automatica

Funzione `check_and_close_session` (`game_session_service.py`), chiamata dopo voti e risposte, alla lettura di una sessione scaduta e dal tick dello scheduler. Agisce solo su sessioni `voting`.

**Gate** — la sessione si valuta quando vale una delle due:

1. nessun partecipante è `pending` **e** ogni partecipante `accepted` ha votato su ogni sondaggio attivo;
2. la **scadenza è passata**: i `pending` diventano `declined` e chi non ha votato conta come astenuto.

**Esito**, superato il gate:

| Caso | Risultato |
|---|---|
| Nessun partecipante `accepted` | `cancelled`, nessuna notifica (F1-18) |
| Pareggio su almeno un sondaggio (o nessun voto alla scadenza: tutte le opzioni a pari merito) | `tie_break` + notifica `session_tie_break` agli **admin** del gruppo |
| Vincitore unico su ogni sondaggio | `closed` con `final_date` / `final_boardgame_id`; notifica `session_closed` a tutti i partecipanti non `declined` |

Il conteggio considera un voto per opzione per utente; le opzioni non votate non vincono.

## Scadenze

- **Scheduler** (`app/services/deadline_scheduler.py`): ogni `DEADLINE_SCHEDULER_INTERVAL_SECONDS` (default 300 s, in testing 600) chiude le sessioni `voting` con scadenza passata e sincronizza il calendario dei partecipanti.
- **Ripiego in lettura**: `GET /gamesessions/` e `GET /gamesessions/{id}` valutano le sessioni scadute prima di rispondere, così la chiusura avviene anche con lo scheduler spento.

## Azioni degli admin

Solo **admin del gruppo** (non serve essere partecipanti):

| Azione | Endpoint | Regole |
|---|---|---|
| Aggiungere un'opzione | `POST /{id}/poll/date/options`, `POST /{id}/poll/game/options` | Solo in `voting`. |
| Rimuovere un'opzione | `DELETE /{id}/poll/date/options/{option_id}`, `DELETE /{id}/poll/game/options/{option_id}` | Solo in `voting`; non si rimuove un'opzione che ha già voti (400). |
| Chiusura forzata | `POST /{id}/force-close` con `date_option_id` / `boardgame_option_id` | In `voting` o `tie_break`; serve una scelta valida per ogni sondaggio attivo (400 se manca o è di un altro sondaggio); 409 su sessioni chiuse/annullate. Notifica `session_closed` a tutti tranne l'admin che chiude. |

## Annullamento

`PATCH /{id}/cancel`:

| Chi | Può annullare |
|---|---|
| Admin del gruppo | qualsiasi sessione, anche `closed` |
| Creatore (non admin), ancora membro | la propria sessione se non è `closed` (409) |
| Altri | no (403) |

Una sessione già `cancelled` → 409. Notifica `session_cancelled` a tutti i partecipanti non `declined` tranne chi annulla.

## Uscita dal gruppo

Quando un utente esce (`POST /playgroups/{id}/leave`) o viene rimosso (`DELETE /playgroups/{id}/members/{user}`), in ogni sessione **aperta** del gruppo (`proposed`, `voting`, `tie_break`) diventa `declined`, i suoi voti vengono cancellati e le sessioni `voting` vengono rivalutate (la sua uscita può completare il gate o creare un pareggio). Le sessioni `closed` e `cancelled` restano invariate come storico. In ogni caso un ex membro non può più aprire, rispondere o votare (403) — F1-19.

Eliminando un gruppo (`DELETE /playgroups/{id}`, solo admin) si eliminano anche tutte le sue sessioni.

## Visibilità

- `GET /gamesessions/` restituisce le sessioni in cui l'utente è partecipante, solo dei gruppi di cui è ancora membro; `closed` e `cancelled` solo con `include_closed=true`. Filtri: `group_id`, `status`.
- `GET /gamesessions/{id}`: solo partecipanti ancora membri (403 altrimenti, anche per membri del gruppo non invitati).

## Calendario e notifiche

Dopo ogni modifica, in background, si aggiorna l'evento Google Calendar dei partecipanti che hanno attivato l'integrazione (rimosso per chi ha rifiutato e per le sessioni annullate). Il feed ICS mostra le sessioni a cui l'utente partecipa. Dettagli in [`INTEGRATIONS.md`](INTEGRATIONS.md).

| Notifica | Quando | Destinatari |
|---|---|---|
| `session_invite` | creazione | invitati (non il creatore) |
| `session_tie_break` | pareggio | admin del gruppo |
| `session_closed` | chiusura automatica / forzata | partecipanti non `declined` (nella forzata, escluso l'admin) |
| `session_cancelled` | annullamento manuale | partecipanti non `declined`, escluso chi annulla |
