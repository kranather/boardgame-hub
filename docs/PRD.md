# BoardGame Hub — requisiti di prodotto

Cosa fa oggi l'applicazione, cosa non fa ancora e cosa è in programma. Sostituisce il PRD iniziale ([`archive/PRD.md`](archive/PRD.md)), scritto per la prima versione su MongoDB. Le funzionalità sono descritte dal codice di `development`; il dettaglio tecnico è nei documenti collegati.

## Obiettivo

Un gruppo di amici che gioca da tavolo deve potersi organizzare senza chat infinite: chi propone una serata, quando, a cosa si gioca, chi porta il gioco. L'app raccoglie le disponibilità, fa votare data e gioco, chiude da sola la votazione alla scadenza e mette l'evento nel calendario di chi partecipa.

## Utenti

| Profilo | Cosa fa |
|---|---|
| **Organizzatore** (admin di un gruppo) | crea il gruppo, invita, propone sessioni, gestisce opzioni di voto, forza la chiusura o annulla |
| **Giocatore** (membro) | risponde alle proposte, vota data e gioco, vede le sessioni nel proprio calendario |
| **Collezionista** | tiene aggiornata la propria libreria, spesso importandola da BoardGameGeek; i suoi giochi diventano proponibili nel gruppo |

## Funzionalità attuali

### Account

- Registrazione con email e password, con verifica dell'email e reinvio del link; login con email **o** nickname. Nickname ed email non distinguono maiuscole e minuscole.
- Login con Google sul web (OAuth con PKCE) e nell'app Android (Google Sign-In nativo).
- Profilo: avatar, colore, tema chiaro o scuro, impostazioni delle notifiche, username BoardGameGeek, gruppo preferito.
- Dettagli: [`AUTH.md`](AUTH.md).

### Gruppi

- Creazione, rinomina, eliminazione (con le sue sessioni); ruoli admin e membro, promozione ad admin.
- Ingresso con codice d'invito, oppure invito diretto per nickname o email con notifica da accettare o rifiutare.
- Uscita dal gruppo e rimozione di un membro: chi esce viene ritirato dalle sessioni ancora aperte e i suoi voti vengono tolti.
- Colore personale per ogni gruppo.

### Sessioni di gioco

- Creazione guidata: data fissa o sondaggio su più date, gioco fisso o sondaggio su più giochi (con le espansioni), scadenza facoltativa.
- I giochi proponibili sono quelli posseduti dai membri del gruppo (o solo dal creatore), filtrati per numero di giocatori, con l'indicazione di chi li possiede.
- I partecipanti accettano o rifiutano; solo chi ha accettato vota.
- Chiusura automatica quando tutti hanno risposto e votato o alla scadenza; spareggio (`tie_break`) in caso di parità; annullamento automatico se nessuno accetta.
- Azioni admin: aggiungere o togliere opzioni di voto, forzare la chiusura con scelte esplicite, annullare.
- Regole complete: [`GAME_SESSIONS.md`](GAME_SESSIONS.md).

### Giochi e libreria

- Catalogo di giochi condiviso tra tutti gli utenti, con deduplica dei nomi equivalenti e fonti dei metadati.
- Libreria personale: aggiunta da catalogo, rimozione, ricerca e filtri (giocatori, durata, generi).
- BoardGameGeek: ricerca, import del singolo gioco, import asincrono dell'intera collezione con avanzamento.
- Dettagli: [`INTEGRATIONS.md`](INTEGRATIONS.md).

### Notifiche e calendario

- Notifiche in app (inviti ai gruppi e alle sessioni, spareggi, chiusure, annullamenti) con contatore, "segna tutte come lette" e storico; ogni notifica porta alla pagina relativa.
- Email per verifica dell'account e inviti.
- Google Calendar: calendario dedicato dell'app, con un evento per ogni sessione a cui si partecipa (provvisorio finché la sessione non è chiusa, rimosso se si rifiuta o la sessione viene annullata); pulizia degli eventi passati, eliminazione del calendario, riautorizzazione.
- Feed ICS personale da aggiungere a qualsiasi calendario (link `webcal`), con token rigenerabile.

### Piattaforme

- Web app su `https://boardgamehub.kranather.eu` (ambiente testing).
- App Android (Capacitor), pacchetto `com.boardgame.hub.testing`, distribuita come APK nelle release GitHub; i link alle sessioni aprono l'app (App Link). Dettagli: [`ANDROID.md`](ANDROID.md).

## Limiti noti

Ogni voce rimanda al task o alla decisione aperta del [piano](plans/IMPROVEMENT_PLAN.md).

| Limite | Effetto | Riferimento |
|---|---|---|
| Registrazione nascosta solo nel frontend | `POST /api/auth/register` resta aperto a chi lo chiama direttamente | Q6 |
| Inserimento manuale dei giochi disattivato nella UI | l'unica fonte di giochi è BoardGameGeek, che richiede il token BGG | Q7 |
| UI solo in inglese | — | Q5, F6-04 |
| Inviti a un gruppo dopo "segna tutte come lette" | i pulsanti accetta/rifiuta spariscono dal menu delle notifiche | F5-12 |
| Colore di gruppo | nella UI il colore globale prevale su quello scelto per il gruppo | F5-13 |
| Nascondere un gioco dalle proposte | l'API esiste, la UI no | F5-14 |
| Reinvio dell'email di verifica | l'API esiste, la UI no | F5-16 |
| Edizioni dello stesso gioco | compaiono come giochi distinti nella scelta | F5-15 |
| Import BGG in memoria | un riavvio del backend perde lo stato dell'import in corso | F4-06 |
| Login via cookie | nessuna protezione CSRF dedicata; nessun rate limit su login e registrazione | F4-04, F4-11 |
| Controllo delle password compromesse (HaveIBeenPwned) | predisposto ma disattivato | F6-05 |
| Notifiche | aggiornate con polling periodico, non in tempo reale | F5-02 |
| Un solo processo backend | lo scheduler delle scadenze non sopporta più worker | F4-12 |
| Solo ambiente testing e solo Android | non c'è una pipeline di produzione né una build iOS | [`DEPLOYMENT.md`](DEPLOYMENT.md) |

## Backlog

Evoluzioni che richiedono una decisione prima di partire (fase F6 del piano):

- **Modello dati relazionale**: portare membri, inviti, partecipanti e voti dalle colonne JSONB a tabelle (F6-01).
- **Strumenti del frontend**: da Create React App a Vite (F6-02), TypeScript incrementale (F6-03).
- **Lingue**: italiano e inglese (F6-04).
- **Sicurezza password**: attivare il controllo HaveIBeenPwned in registrazione (F6-05).

Già pianificati, senza decisioni aperte:

- **Log strutturati con Seq** per capire cosa è andato storto in produzione (F7).
- **Refactor del backend** (sessione DB per richiesta, service delle sessioni, foreign key e indici) e **del frontend** (client API unico, cache delle richieste, pagine più piccole): fasi F4 e F5.
- **Funzionalità minori** elencate nei limiti noti: F5-12…F5-16.

Decisioni aperte che cambiano il prodotto: autenticazione web solo via cookie (Q3), lingua (Q5), registrazione su invito (Q6), inserimento manuale dei giochi (Q7).
