# Integrazioni esterne

Servizi esterni usati da BoardGame Hub, ricavati da `backend/app/api/bgg_router.py`, `app/helpers/google_calendar_service.py`, `app/api/calendar_router.py` e `app/services/email_services.py` (task D3, 2026-11-23). Variabili di configurazione: [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md). Login con Google: [`AUTH.md`](AUTH.md).

Ogni integrazione è **facoltativa**: con la variabile vuota la funzione è spenta e il resto dell'app funziona.

## BoardGameGeek (BGG XML API2)

Richiede `BGG_API_TOKEN` (inviato come `Authorization: Bearer`); senza token gli endpoint BGG rispondono con un errore "token not configured". Ottenere il token: [`BGG_API_SETUP.md`](BGG_API_SETUP.md).

| Endpoint | Uso |
|---|---|
| `GET /api/bgg/status` | Pubblico: dice se il token è configurato |
| `GET /api/bgg/search?query=` | Ricerca per nome (`/xmlapi2/search`) |
| `POST /api/bgg/import/{bgg_id}` | Importa un gioco (`/xmlapi2/thing`) e lo aggiunge alla libreria |
| `POST /api/bgg/import-collection/start` | Avvia l'import asincrono della collezione BGG dell'utente (serve `bgg_username` nel profilo); 409 se un import è già in corso |
| `GET /api/bgg/import-collection/status` | Stato del job (il frontend lo interroga ogni `REACT_APP_IMPORT_POLL_INTERVAL_MS`) |
| `POST /api/bgg/import-collection/acknowledge` | Il frontend conferma di aver mostrato l'esito; il job viene dimenticato |

Dettagli dell'import:

- La collezione (`/xmlapi2/collection`) può rispondere **202** mentre BGG la prepara: il backend riprova (fino a 5 tentativi, pause di 2-3 s).
- I giochi vengono letti a **blocchi di 20 id** per chiamata `thing`, con 0,7 s di pausa tra un blocco e l'altro; un blocco fallito segna come errore i suoi giochi e l'import prosegue.
- Per ogni gioco: dati (giocatori, durata, anno, peso, voto medio, meccaniche, categorie, immagine originale e miniatura, descrizione), raccomandazioni per numero di giocatori (`player_count`), tipo (`boardgame` / `boardgameexpansion`) e, per le espansioni, il gioco base (`parent_bgg_id`).
- **Deduplica** (`helper_game_service.find_matching_game`): stesso `bgg_id` = stesso gioco; altrimenti si confronta il nome normalizzato solo con i giochi senza `bgg_id` (inseriti a mano prima di Q7: l'inserimento manuale non esiste più, ma le righe possono essere nel DB), e solo se l'anno non è in conflitto e il candidato è unico. Se il gioco esiste già si **uniscono i metadati** (la fonte BGG si aggiunge a `metadata_sources` e i campi vuoti si riempiono: così un nuovo import dà la miniatura ai giochi importati prima di GH-12).
- Lo stato del job è nella tabella `import_jobs`, una riga per utente (F4-06): sopravvive a un riavvio. Il progresso si salva dopo ogni blocco di 20 giochi. Un import in corso quando il backend si riavvia si interrompe: all'avvio il job passa a `error` con il messaggio "The import was interrupted by a server restart. Start it again.", e l'utente lo rilancia (i giochi già importati restano).

## Google Calendar

Sincronizzazione **in uscita** delle sessioni sul calendario Google dell'utente. Serve il login Google con lo scope `calendar.app.created` e `TOKEN_ENCRYPTION_KEY` (il refresh token è salvato cifrato in `oauth_tokens`).

- L'utente la attiva in Impostazioni (`google_calendar_integration_enabled`); se è spenta non si scrive nulla.
- **Calendario dedicato**: l'app crea, al primo evento, un calendario suo (nome configurabile, default "BoardGameHub - Sessions") e lavora solo lì: con `calendar.app.created` non può leggere né toccare gli altri calendari dell'utente.
- **Eventi**: uno per sessione, con id derivato dall'id della sessione (aggiornamenti idempotenti). Titolo "Gruppo — Gioco", descrizione con gruppo, gioco, stato, numero di giocatori e link alla sessione (`APP_URL`). Durata 3 ore dalla data finale o dalla prima data proposta; senza nessuna data, un evento "provvisorio" di un giorno a +7 giorni. Stato `confirmed` per le sessioni chiuse, `tentative` per le altre.
- **Quando**: dopo ogni modifica di una sessione (creazione, risposta, voto, opzioni, chiusura, annullamento, uscita dal gruppo) e dopo il tick dello scheduler, in background. Partecipanti `declined` e sessioni annullate → evento rimosso; gli altri → creato o aggiornato.
- **Errori**: mai propagati alla richiesta dell'utente (solo log). Su 401/403 da Google l'app considera revocata l'autorizzazione (rimuove lo scope salvato e i token) e il frontend propone la **riautorizzazione** (`GET /api/auth/google/reauthorize`, vedi [`AUTH.md`](AUTH.md)).
- Dalle Impostazioni si possono anche cancellare gli eventi passati (`POST /api/users/me/google-calendar/delete-past-events`) o eliminare l'intero calendario dell'app (`DELETE /api/users/me/google-calendar`).

## Feed ICS

Alternativa che funziona con qualsiasi app calendario (Google, Apple, Outlook), senza login Google.

- URL personale: `GET /api/calendars/feed.ics?token=<calendar_token>`. Il token sostituisce l'autenticazione, perché i client calendario non inviano cookie né header: **chi ha il link vede le sessioni** dell'utente. Il token si genera (o rigenera, invalidando il vecchio link) con `POST /api/users/me/calendar-token`.
- Contenuto: le sessioni dei gruppi di cui l'utente è membro, in cui è partecipante `accepted` o `pending` (non quelle rifiutate). Stato ICS: `CONFIRMED` per le chiuse, `TENTATIVE` per proposte e in votazione, `CANCELLED` per le annullate.
- Per sottoscriverlo: in Impostazioni, "Open in calendar app" apre il link come `webcal://` (l'app calendario propone l'iscrizione), "Copy link" copia l'URL `https://`.

## Email (Resend)

Richiede `EMAIL_API_TOKEN` e `SENDER_EMAIL_FROM` (dominio verificato su Resend). Tre messaggi, in HTML con i testi dell'utente escapati (F1-13):

| Email | Quando | Note |
|---|---|---|
| Benvenuto + link di verifica | registrazione, reinvio della verifica | In development non viene inviata. |
| Invito a un gruppo | invito diretto (`direct-invite`) | Solo se il destinatario ha le notifiche email attive. |
| Risposta a un invito | quando l'invitato accetta o rifiuta | All'admin che ha invitato (a tutti gli admin se non è più nel gruppo), se ha le email attive. |

L'invio avviene in un thread (`asyncio.to_thread`, F4-07): la richiesta aspetta l'esito, ma le altre richieste non si fermano. Un errore di invio non fa fallire la registrazione né l'invito: viene registrato nel log.

## Link "aggiungi a Google Calendar"

Google Calendar accetta anche un link di creazione evento via GET (`https://calendar.google.com/calendar/u/0/r/eventedit?text=...&details=...&location=...&dates=AAAAMMGGTHHMMSS/AAAAMMGGTHHMMSS&ctz=...`, esempio archiviato in [`archive/ADD_CALENDAR_EVENT_FROM_GET.md`](archive/ADD_CALENDAR_EVENT_FROM_GET.md)). **Oggi non è usato**: sincronizzazione Google e feed ICS coprono il caso. Potrebbe servire come pulsante "aggiungi al mio calendario" per chi non vuole collegare Google né sottoscrivere il feed.
