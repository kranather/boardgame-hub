# Autenticazione

Come si entra in BoardGame Hub, ricavato da `backend/app/api/auth_router.py`, `google_auth_router.py`, `app/helpers/helper_user_service.py` e `frontend/src/contexts/AuthContext.js` (task D3, 2026-11-23).

## Token dell'applicazione

- Dopo ogni login il backend emette un **JWT HS256** firmato con `JWT_SECRET`, valido **24 ore**, con l'id dell'utente. Non c'è refresh token: alla scadenza si rifà il login.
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
    FE->>API: POST /api/auth/login {identifier, password}
    API-->>FE: 200 {access_token, user}
    FE->>FE: token in localStorage, Bearer sulle chiamate
```

- **Registrazione** (`POST /auth/register`): email (normalizzata in minuscolo, unica senza distinzione di maiuscole), nickname (3-30 caratteri: lettere di qualsiasi alfabeto, cifre, `_ . -`; unico senza distinzione di maiuscole), password (12-60 caratteri, diversa da nickname ed email). Se l'email esiste ma non è verificata → 400 che invita al reinvio. Se l'invio dell'email fallisce la registrazione riesce comunque (errore nel log). La risposta **non** contiene token.
- **Verifica** (`GET /auth/verify-email`): token monouso, scadenza `TOKEN_EXPIRY_HOURS` (24); un nuovo invio sostituisce il token precedente. Successo → redirect alla pagina di login. Link già usato o sconosciuto → 404, scaduto → 410: sono risposte JSON, che il browser mostra così come sono (non c'è una pagina d'errore dedicata).
- **Reinvio** (`POST /auth/resend-verification {email}`): risposta sempre identica (non rivela se l'account esiste), nuovo token solo per account non verificati, al massimo uno ogni 60 s per email (limite in memoria del processo). Nel frontend (`ResendVerification`) il pulsante "Resend verification email" compare nella schermata "Check your email!" dopo la registrazione e sotto "Sign In" quando il login risponde `403` (email non verificata); se si è entrati con il nickname chiede l'indirizzo. Dopo l'invio resta disattivo per 60 s; su `429` mostra il messaggio del backend.
- **Login** (`POST /auth/login`): `identifier` = email o nickname. Credenziali errate o utente inesistente → stesso `401 "Invalid credentials"`, con verifica bcrypt anche quando l'utente non esiste (tempi uniformi). `403 "Email not verified"` solo con password corretta.
- **Logout** (`POST /auth/logout`): cancella il cookie `auth_token`; il frontend cancella il token locale. Il JWT in sé resta valido fino alla scadenza (non c'è revoca).
- In **development** la registrazione non invia email, segna l'account come verificato e non applica le regole sulla password.

La registrazione è nascosta nel frontend in testing (`REACT_APP_ENABLE_REGISTRATION=false`) ma l'endpoint resta aperto (decisione aperta Q6 nel piano).

## Google — web

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as Backend
    participant G as Google
    FE->>API: GET /api/auth/google/login (navigazione)
    API-->>FE: 302 verso Google (state JWT, nonce, PKCE S256, access_type=offline, prompt=consent)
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

`AuthContext` tiene il token in `localStorage` e l'utente corrente. Al caricamento chiama sempre `GET /auth/me`, così riconosce anche il login Google web (solo cookie); se fallisce cancella il token locale. Ogni pagina usa `api()`, un'istanza axios con il Bearer e `withCredentials: true`.

## Schermate di accesso e durata della sessione (analisi F5-10, 2026-12-03)

Fotografia del comportamento **di oggi**, ricavata dal codice; le modifiche sono da decidere (piano, F5-10).

### Le schermate del login Google

| Passo | Web (`/auth` → "Continue with Google") | Android (app nativa) |
|---|---|---|
| 1 | Pagina `/auth` dell'app | Pagina `/auth` dell'app |
| 2 | Google: **scelta dell'account** (se nel browser ce n'è più d'uno, o nessuno) | Google: **scelta dell'account** (foglio nativo; ricompare sempre dopo un logout, perché l'app chiama `signOut` del plugin) |
| 3 | Google: **schermata di consenso, a ogni accesso**: il backend chiede `prompt=consent` in `/auth/google/login` | Google: **schermata di consenso, a ogni accesso**: `forceCodeForRefreshToken: true` in `capacitor.config.js` obbliga Google a richiederlo |
| 4 | Pagina `/auth/google` dell'app ("Signing in with Google...", meno di un secondo) poi `/dashboard` | `/dashboard` |

La schermata **di troppo** è quasi certamente la **3**: il consenso serve solo la prima volta (o quando cambiano i permessi), ma oggi lo si chiede **sempre**, sia sul web sia sull'app. Il motivo è tecnico: Google consegna il *refresh token* del calendario solo quando mostra il consenso, e l'app lo voleva a ogni accesso. Però il backend tiene già il refresh token salvato quando Google non ne manda uno nuovo (`_persist_google_tokens`), quindi chiederlo ogni volta non serve.

Il consenso comprende sempre anche il **calendario** (`calendar.app.created`), anche per chi non lo userà mai: è nella lista degli scope del login (`GOOGLE_SCOPES` e `NATIVE_SCOPES`).

### La sessione

| | Web, login Google | Web, login con password | Android (Google o password) |
|---|---|---|---|
| Dove sta il token | cookie HttpOnly `auth_token` (dominio `COOKIE_DOMAIN`), mai leggibile da JavaScript | `localStorage` del browser, mandato come `Authorization: Bearer` | `localStorage` della WebView dell'app (resta tra un'apertura e l'altra) |
| Quanto dura | **24 ore** dal login | **24 ore** | **24 ore** |
| Rinnovo | nessuno | nessuno | nessuno |
| Ogni quanto si rifà il login | ogni giorno | ogni giorno | **ogni giorno**, anche se l'app si usa di continuo |

- La durata è la costante `JWT_EXPIRATION_HOURS = 24` in `app/config.py` (**non** configurabile: `TOKEN_EXPIRY_HOURS` riguarda il link di verifica dell'email, non la sessione). Il cookie ha la stessa durata (`max_age`).
- Alla scadenza, durante l'uso, le chiamate rispondono 401 ma l'app **non** riporta al login: le pagine mostrano errori finché non si ricarica (allora `/auth/me` fallisce e si torna a `/auth`). Lo sistema F5-01 (client API unico con logout sul 401).
- Il logout cancella cookie e `localStorage`, ma il JWT resta valido fino alla scadenza (nessuna revoca: vedi i limiti noti).

### Proposte (da decidere)

1. **Consenso solo la prima volta.** Web: togliere `prompt=consent` dal login (resta `prompt=select_account`, così la scelta dell'account rimane). Android: `forceCodeForRefreshToken: false`. Il refresh token già salvato resta valido. Rischio: chi non ha un refresh token salvato (revocato, o chiave cambiata) non ne riceve uno nuovo al login; il calendario si riattiva da Impostazioni → riconnetti Google, che usa `/reauthorize` e chiede il consenso.
2. **Il calendario solo a chi lo attiva.** Il login chiede solo identità (email, profilo); il permesso del calendario si chiede quando l'utente attiva Google Calendar nelle impostazioni (il flusso `/reauthorize` esiste già). Consenso più corto e più comprensibile. Su Android va verificato come si comporta `/reauthorize` dentro l'app prima di farlo lì.
3. **Sessione più lunga, con rinnovo.** Durata configurabile (per esempio 30 giorni) e rinnovo silenzioso a ogni apertura dell'app: chi la usa non deve mai rifare il login, chi non la apre per 30 giorni sì. Il prezzo: un token rubato resta valido più a lungo; per questo andrebbe con una **revoca** (un contatore per utente nel token: "esci da tutti i dispositivi" e cambio password invalidano i token vecchi).
4. **Pagina intermedia `/auth/google`:** si può lasciare. Dura meno di un secondo e serve a leggere il profilo dopo il cookie.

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
| Due meccanismi (localStorage + cookie) | da unificare | F5-10 (Q3) |
| Nessuna revoca dei JWT emessi | logout lato client | — |
