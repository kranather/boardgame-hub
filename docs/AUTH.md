# Autenticazione

Come si entra in BoardGame Hub, ricavato da `backend/app/api/auth_router.py`, `google_auth_router.py`, `app/helpers/helper_user_service.py` e `frontend/src/contexts/AuthContext.tsx` (task D3, 2026-11-23).

## Token dell'applicazione

- Dopo ogni login il backend emette un **JWT HS256** firmato con `JWT_SECRET`, con l'id dell'utente e la sua **versione dei token** (`ver`), valido **`SESSION_DAYS` giorni** (30). L'app lo **rinnova a ogni avvio** con `POST /auth/refresh` (F5-10): chi la usa non rifà mai il login, chi non la apre per 30 giorni sì.
- **Esci da tutti i dispositivi** (`POST /auth/logout-all`, Impostazioni → Sessions): alza `users.token_version`, e ogni token con una versione più vecchia risponde `401 "Session revoked"`. Un token emesso prima di questa modifica non ha `ver` e vale come versione 0: il deploy non ha disconnesso nessuno.
- Ogni endpoint protetto usa `get_current_user`, che legge il token da **`Authorization: Bearer <jwt>`** oppure dal cookie HttpOnly **`auth_token`**; con entrambi vince l'header. Token assente o non valido → 401.
- `JWT_SECRET` è obbligatorio fuori da `ENVIRONMENT=development`: senza, il server non parte (controllo all'avvio in `server.py`; le migrazioni non ne hanno bisogno).

## Email e password

```mermaid
sequenceDiagram
    participant U as Utente
    participant FE as Frontend
    participant API as Backend
    participant M as Resend
    U->>FE: modulo di registrazione
    FE->>API: POST /api/auth/register
    API->>M: email con link di verifica (24 h)
    API-->>FE: 200 {message}
    U->>API: GET /api/auth/verify-email?token=... (dal link)
    API-->>U: 302 verso APP_URL/auth
    FE->>API: POST /api/auth/login {identifier, password} (X-Auth-Mode: cookie)
    API-->>FE: 200 {user} e Set-Cookie auth_token (HttpOnly)
    FE->>API: le chiamate seguenti mandano il cookie e X-Requested-With
```

- **Registrazione** (`POST /auth/register`): email (normalizzata in minuscolo, unica senza distinzione di maiuscole), nickname (3-30 caratteri: lettere di qualsiasi alfabeto, cifre, `_ . -`; unico senza distinzione di maiuscole), password (12-60 caratteri, diversa da nickname ed email). Se l'email esiste ma non è verificata → 400 che invita al reinvio. Se l'invio dell'email fallisce la registrazione riesce comunque (errore nel log). La risposta **non** contiene token.
- **Verifica** (`GET /auth/verify-email`): token monouso, scadenza `TOKEN_EXPIRY_HOURS` (24); un nuovo invio sostituisce il token precedente. Successo → redirect alla pagina di login. Link già usato o sconosciuto → 404, scaduto → 410: sono risposte JSON, che il browser mostra così come sono (non c'è una pagina d'errore dedicata).
- **Reinvio** (`POST /auth/resend-verification {email}`): risposta sempre identica (non rivela se l'account esiste), nuovo token solo per account non verificati, al massimo uno ogni 60 s per email (limite in memoria del processo). Nel frontend (`ResendVerification`) il pulsante "Resend verification email" compare nella schermata "Check your email!" dopo la registrazione e sotto "Sign In" quando il login risponde `403` (email non verificata); se si è entrati con il nickname chiede l'indirizzo. Dopo l'invio resta disattivo per 60 s; su `429` mostra il messaggio del backend.
- **Login** (`POST /auth/login`): `identifier` = email o nickname. Credenziali errate o utente inesistente → stesso `401 "Invalid credentials"`, con verifica bcrypt anche quando l'utente non esiste (tempi uniformi). `403 "Email not verified"` solo con password corretta.
- **Logout** (`POST /auth/logout`): cancella il cookie `auth_token`; il frontend cancella il token locale. Il JWT in sé resta valido fino alla scadenza (non c'è revoca).
- In **development** la registrazione non invia email, segna l'account come verificato e non applica le regole sulla password.

La registrazione con email e password si apre e si chiude con **`REGISTRATION_ENABLED`** nel backend (Q6): se è spenta, `POST /auth/register` risponde 403 `Registration is closed` senza creare nulla né contare nel limite di richieste. Chiusa di default tranne in development; le pipeline la impostano allo stesso valore di `REACT_APP_ENABLE_REGISTRATION`, che nasconde il modulo nel frontend. L'accesso con Google crea l'account al primo accesso e non dipende dal flag.

## Google — web

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as Backend
    participant G as Google
    FE->>API: GET /api/auth/google/login (navigazione)
    API-->>FE: 302 verso Google (state JWT, nonce, PKCE S256, access_type=offline, prompt=select_account)
    FE->>G: consenso dell'utente
    G-->>API: GET /api/auth/google/callback?code&state
    API->>G: scambio code + code_verifier
    API->>API: verifica id_token (firma JWKS, iss, aud, exp, email_verified, nonce)
    API-->>FE: 302 verso APP_URL/auth/google + cookie auth_token
    FE->>API: GET /api/auth/me (con cookie)
```

- Lo **state** è un JWT firmato con `JWT_SECRET` (validità 10 minuti) che porta `nonce` e `code_verifier`: nessuno stato lato server.
- Scope richiesti: `openid`, email, profilo e `calendar.app.created` (l'app può gestire solo i calendari che crea lei).
- Utente: se esiste già un account con la stessa email (anche creato con password), il login Google **si collega a quell'account**; altrimenti si crea un utente verificato, con password casuale (non utilizzabile) e nickname derivato dalla parte locale dell'email: si tolgono i caratteri non ammessi (`+`, `.`, `_`, `-`...), al massimo 20; se restano meno di 3 caratteri si aggiunge `user` (`ab@…` → `abuser`); se il nickname esiste già si prova `<base>_<4 cifre esadecimali casuali>` finché ne trova uno libero. Web e mobile usano la stessa funzione (`app/helpers/google_user.py`), quindi il risultato è sempre un nickname valido.
- Il refresh token di Google (per il calendario) viene salvato cifrato in `oauth_tokens`.
- **Cookie**: HttpOnly; fuori da development `Secure`, `SameSite=None` e `Domain=COOKIE_DOMAIN` (frontend e API su sottodomini dello stesso dominio, es. `.kranather.eu`); in development `SameSite=Lax`, senza `Domain`. Il docstring di `google_auth_router.py` parla di `SameSite=Lax` anche fuori da development: vale il codice.
- Errore o rifiuto su Google → redirect a `APP_URL/auth?error=google_denied`.

## Google — Android

L'app usa il Google Sign-In nativo (Capacitor) e invia a `POST /api/auth/google/mobile` l'`id_token` e, se presente, il `server_auth_code`:

- l'`id_token` viene verificato come nel web ma senza `nonce` (il plugin nativo non lo supporta): firma, `aud` = client web, `exp`, `email_verified`;
- il `server_auth_code` viene scambiato per il refresh token del calendario (se manca, il login riesce lo stesso, senza calendario; i token già salvati non vengono persi);
- la risposta contiene il JWT dell'app nel corpo (come il login con password): niente cookie.

## Riautorizzazione per il calendario

`GET /api/auth/google/reauthorize` (utente già loggato) ripete il consenso Google per ottenere `calendar.app.created` e un refresh token nuovo; lo state contiene anche l'id dell'utente e la callback verifica che l'account Google sia lo stesso. Esito: redirect a `APP_URL/settings?google_reauth=ok` o `?google_error=denied`. Il frontend la propone quando il calendario perde l'autorizzazione (token revocato o scope mancante).

## Lato frontend

`AuthContext` tiene l'utente corrente e, **solo nell'app Android**, il token in `localStorage`. Sul web la sessione è il cookie HttpOnly e nessun token passa da JavaScript (F5-10). Al caricamento chiama sempre `GET /auth/me`; se fallisce cancella l'eventuale token locale. Poi rinnova la sessione (`POST /auth/refresh`). Una pagina che aveva ancora un token in `localStorage` (login fatto prima di F5-10) lo manda al rinnovo con `X-Auth-Mode: cookie`: il backend risponde con il cookie e senza token, e la pagina cancella quello salvato.

Tutte le chiamate passano da **un solo client** (`src/lib/api.ts`, F5-01), che le pagine ottengono con `api()`:

- base URL, `withCredentials: true` e l'header CSRF `X-Requested-With: BoardGameHub` (F4-04);
- l'header `X-Auth-Mode: cookie` sul web (non nell'app): chiede al backend la sessione nel cookie, a login e rinnovo. Senza l'header la risposta ha il token nel corpo, come prima: l'app Android e una pagina caricata prima del cambiamento continuano a funzionare;
- il Bearer (app, o token rimasto da prima), letto dal `localStorage` a **ogni** richiesta: un token rinnovato o cancellato vale subito;
- un **401 mentre l'utente è connesso** chiude la sessione (token cancellato, utente a `null`, avviso) e le pagine protette riportano a `/auth`. Un 401 mentre non è connesso (password sbagliata) è solo la risposta da mostrare;
- `errorMessage(error, fallback)` per i messaggi d'errore: il `detail` del backend quando è un testo; per un 422 di validazione, che è una lista di oggetti, un testo leggibile come `email: value is not a valid email address` (prima compariva "[object Object]"); un messaggio apposito se il server non risponde.

## Schermate di accesso e durata della sessione (analisi F5-10, 2026-12-03)

Analisi del 2026-12-03 e decisioni dell'utente, applicate lo stesso giorno (F5-10). Le tabelle descrivono il comportamento **dopo** le modifiche; tra parentesi com'era prima.

### Le schermate del login Google

| Passo | Web (`/auth` → "Continue with Google") | Android (app nativa) |
|---|---|---|
| 1 | Pagina `/auth` dell'app | Pagina `/auth` dell'app |
| 2 | Google: **scelta dell'account** (se nel browser ce n'è più d'uno, o nessuno) | Google: **scelta dell'account** (foglio nativo; ricompare sempre dopo un logout, perché l'app chiama `signOut` del plugin) |
| 3 | Google: **schermata di consenso solo al primo accesso** (o se cambiano i permessi). Il login chiede `prompt=select_account` (prima `prompt=consent`, che la mostrava **sempre**) | Google: **schermata di consenso solo al primo accesso**: `forceCodeForRefreshToken: false` in `capacitor.config.js` (prima `true`, che la mostrava **sempre**) |
| 4 | Pagina `/auth/google` dell'app ("Signing in with Google...", meno di un secondo) poi `/dashboard` | `/dashboard` |

La schermata **di troppo** è quasi certamente la **3**: il consenso serve solo la prima volta (o quando cambiano i permessi), ma oggi lo si chiede **sempre**, sia sul web sia sull'app. Il motivo è tecnico: Google consegna il *refresh token* del calendario solo quando mostra il consenso, e l'app lo voleva a ogni accesso. Però il backend tiene già il refresh token salvato quando Google non ne manda uno nuovo (`_persist_google_tokens`), quindi chiederlo ogni volta non serve.

Il consenso comprende sempre anche il **calendario** (`calendar.app.created`), anche per chi non lo userà mai: è nella lista degli scope del login (`GOOGLE_SCOPES` e `NATIVE_SCOPES`).

### La sessione

| | Web, login Google | Web, login con password | Android (Google o password) |
|---|---|---|---|
| Dove sta il token | cookie HttpOnly `auth_token` (dominio `COOKIE_DOMAIN`), mai leggibile da JavaScript | **lo stesso cookie** (dal F5-10; prima `localStorage` e Bearer) | `localStorage` della WebView dell'app (resta tra un'apertura e l'altra) |
| Quanto dura | **30 giorni** (`SESSION_DAYS`) dall'ultimo avvio (prima 24 ore) | **30 giorni** dall'ultimo avvio | **30 giorni** dall'ultimo avvio |
| Rinnovo | a ogni avvio: `POST /auth/refresh` rinnova il cookie | a ogni avvio: `POST /auth/refresh` rinnova il cookie | a ogni avvio: nuovo token in `localStorage` |
| Ogni quanto si rifà il login | solo dopo 30 giorni senza aprire l'app, o dopo "esci da tutti i dispositivi" | idem | idem (prima: **ogni giorno**) |

- La durata è `SESSION_DAYS` in `app/config.py` (variabile d'ambiente, default 30; prima la costante `JWT_EXPIRATION_HOURS = 24`). `TOKEN_EXPIRY_HOURS` riguarda il link di verifica dell'email, non la sessione. Il cookie ha la stessa durata (`max_age`).
- Alla scadenza o dopo una revoca, durante l'uso, la prima chiamata che risponde 401 chiude la sessione nell'app e riporta al login, con l'avviso "Your session has ended. Please sign in again." (F5-01; prima le pagine mostravano errori finché non si ricaricava).
- Il logout cancella cookie e `localStorage`, ma il JWT resta valido fino alla scadenza (nessuna revoca: vedi i limiti noti).

### Decisioni (2026-12-03)

1. **Consenso solo la prima volta: fatto.** Web: togliere `prompt=consent` dal login (resta `prompt=select_account`, così la scelta dell'account rimane). Android: `forceCodeForRefreshToken: false`. Il refresh token già salvato resta valido. Rischio: chi non ha un refresh token salvato (revocato, o chiave cambiata) non ne riceve uno nuovo al login; il calendario si riattiva da Impostazioni → riconnetti Google, che usa `/reauthorize` e chiede il consenso.
2. **Il calendario solo a chi lo attiva: non fatto**, per decisione dell'utente (il permesso resta nel consenso del login). Il login chiede solo identità (email, profilo); il permesso del calendario si chiede quando l'utente attiva Google Calendar nelle impostazioni (il flusso `/reauthorize` esiste già). Consenso più corto e più comprensibile. Su Android va verificato come si comporta `/reauthorize` dentro l'app prima di farlo lì.
3. **Sessione più lunga, con rinnovo e revoca: fatto** (30 giorni, `token_version`). Durata configurabile (per esempio 30 giorni) e rinnovo silenzioso a ogni apertura dell'app: chi la usa non deve mai rifare il login, chi non la apre per 30 giorni sì. Il prezzo: un token rubato resta valido più a lungo; per questo andrebbe con una **revoca** (un contatore per utente nel token: "esci da tutti i dispositivi" e cambio password invalidano i token vecchi).
4. **Pagina intermedia `/auth/google`:** lasciata. Dura meno di un secondo e serve a leggere il profilo dopo il cookie.

## CSRF

Il cookie `auth_token` (`SameSite=None`, dominio condiviso) il browser lo allega a qualsiasi richiesta all'API, anche se parte da un altro sito. Per questo (F4-04), in `get_current_user`, una richiesta **che modifica dati** (`POST`, `PUT`, `PATCH`, `DELETE`) e autenticata **solo dal cookie** deve avere l'header `X-Requested-With: BoardGameHub`, altrimenti risponde `403 "Missing CSRF header"`. Una pagina di un altro sito non può aggiungere un header personalizzato senza una richiesta preliminare CORS, e l'API la accetta solo dalle origini di `CORS_ORIGINS`.

- Non serve con l'header `Authorization: Bearer` (il browser non lo allega da solo): login con password, app Android.
- Non serve per le letture (`GET`, `HEAD`, `OPTIONS`), che non modificano nulla.
- Il frontend aggiunge l'header a ogni chiamata fatta con `api()` (`AuthContext.js`). Un nuovo client che usa il cookie per scrivere deve fare lo stesso.
- Le richieste senza alcun token restano `401`.

## Cancellazione dell'account

`DELETE /users/me` (F6-06), dalle Impostazioni → "Delete account". Il nickname va riscritto per confermare; con un calendario Google dell'app si può spuntare anche "elimina il calendario". Tutto avviene in una transazione (`app/services/account_deletion.py`): se qualcosa fallisce non si cancella niente. Prima, con il meglio possibile, si chiama Google: si revoca il token (`oauth2.googleapis.com/revoke`) e, se richiesto, si elimina il calendario; un errore di Google non ferma la cancellazione.

| Cosa | Che fine fa |
|---|---|
| riga `users`, libreria, token Google, token di verifica email | cancellati |
| notifiche ricevute, e inviti di gruppo inviati da lui nelle caselle degli altri | cancellate |
| gruppo di cui è l'unico membro | cancellato con le sue sessioni |
| gruppo con altri membri | esce; se era l'unico admin, il membro con `joined_at` più vecchio diventa admin; `created_by` del gruppo e delle sessioni passa a un admin |
| inviti creati da lui, e il suo id come "usato da" | tolti dai gruppi, anche da quelli che aveva lasciato |
| sessioni **aperte** (proposta, votazione, spareggio) create da lui | annullate, con notifica ai partecipanti |
| sessioni chiuse o annullate | restano come storico, senza di lui |
| sessioni aperte create da altri | lui è tolto dai partecipanti e dai voti; una sessione che aspettava solo lui viene rivalutata (può chiudersi) |

Restano due cose, dette nell'informativa: il testo di notifiche già arrivate ad altri che contiene il suo nickname, e le ultime 5 copie del database fatte prima delle migrazioni ([PRODUCTION.md](PRODUCTION.md)). Nei log solo i conteggi, mai id, email o nickname. Non serve la password: basta la sessione e il nickname (anche gli account Google non ne hanno una).

## Rate limit

Finestre scorrevoli in memoria del processo (`app/helpers/rate_limit.py`): con un solo worker non serve un archivio condiviso, e dopo un riavvio i contatori ripartono da zero. L'indirizzo è quello reale del client (`request.client.host`, vedi [PRODUCTION.md](PRODUCTION.md)). Oltre il limite la risposta è `429` con `Retry-After` (secondi) e un messaggio "Too many attempts. Please wait N minutes and try again.", che il frontend mostra in un toast.

| Endpoint | Chiave | Limite | Finestra | Cosa conta |
|---|---|---|---|---|
| `POST /auth/login` | indirizzo | 10 | 10 min | solo i tentativi falliti |
| `POST /auth/login` | identificativo (email o nickname, minuscolo) | 10 | 10 min | solo i tentativi falliti; un login riuscito azzera questo contatore |
| `POST /auth/register` | indirizzo | 5 | 1 ora | ogni richiesta |
| `POST /auth/resend-verification` | indirizzo | 5 | 1 ora | ogni richiesta |
| `POST /auth/resend-verification` | email | 1 | 60 s | silenzioso: la risposta resta identica |
| `POST /playgroups/{id}/direct-invite` | utente | 20 | 10 min | ogni richiesta di un admin |

Il limite per identificativo rallenta chi prova molte password su un account da indirizzi diversi, ma permette anche a chi conosce un nickname di bloccarne il login per 10 minuti. Nei log (Seq) compare solo il nome della regola, mai l'indirizzo né l'identificativo (l'informativa privacy non elenca gli IP nei log tecnici).

## Limiti noti

| Tema | Stato | Task |
|---|---|---|
| Due meccanismi (localStorage + cookie) | unificati sul web: cookie HttpOnly per tutti i login; il token resta solo su Android | F5-10 (Q3), fatto |
| Revoca di un singolo dispositivo | solo "esci da tutti i dispositivi" (F5-10); il logout normale cancella il token solo su quel dispositivo | — |
