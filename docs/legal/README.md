# Privacy: verifiche sul codice e pubblicazione

Note per chi mantiene l'app. Il testo per gli utenti è [`PRIVACY_POLICY.md`](PRIVACY_POLICY.md) (bozza, italiano e inglese). Verifiche fatte sul codice il 2026-11-29.

## Dati personali salvati

- Tabella `users` (`backend/app/orm_models/user.py`):
  - `email`, `nickname` (ricavato dalla parte dell'email prima della `@`, non modificabile dall'utente), `password_hash` (bcrypt), `avatar_url`;
  - `bgg_username`, preferenze, `notification_settings`;
  - `calendar_token` (feed ICS), `google_calendar_id` e `google_calendar_name`, `oauth_accounts`.
- **Nome e cognome non vengono salvati.** Il login Google chiede `userinfo.profile`, ma di quel profilo l'app tiene solo il collegamento alla foto (`picture`).
- Token Google (`oauth_tokens`): cifrati con Fernet (`TOKEN_ENCRYPTION_KEY`).
- Dati inseriti dagli utenti: gruppi, membri e inviti, sessioni, voti, librerie, notifiche (colonne JSONB, [`DATA_MODEL.md`](../DATA_MODEL.md)).
- Log: Seq (14 giorni, [`infra/SEQ_SETUP.md`](../infra/SEQ_SETUP.md)) e journald/nginx sul CT 170, che hanno una durata da verificare. Token ed email sono tolti automaticamente ([`LOGGING.md`](../LOGGING.md)). L'IP degli utenti oggi non arriva al backend: nginx vede quello di NPM ([`PRODUCTION.md`](../PRODUCTION.md#traffico-in-ingresso)).

## Cookie e storage del browser

| Nome | Tipo | Chi lo imposta | Scopo |
|---|---|---|---|
| `auth_token` | cookie HttpOnly, `Secure`, `SameSite=None`, dominio `.kranather.eu`, durata `TOKEN_EXPIRY_HOURS` (24 h) | backend (`google_auth_router._set_auth_cookie`) | sessione |
| `token` | `localStorage` | frontend (`AuthContext.js`) | lo stesso JWT, per l'header `Authorization` (da togliere con F5-10, Q3) |
| `__cf_bm` e simili | cookie | Cloudflare, se le sue protezioni li attivano | sicurezza |

Nel codice del frontend non ci sono analytics, pixel o SDK di tracciamento: niente Google Analytics, Firebase, Sentry o simili. `@react-oauth/google` è tra le dipendenze ma **non è importato**: il login Google sul web è un redirect lato server, e su Android usa il plugin nativo. Si può togliere.

Con soli cookie tecnici **il banner non serve** (Linee guida cookie del Garante, 10 giugno 2021): basta l'informativa.

## Servizi esterni

| Servizio | Dal server | Dal browser dell'utente |
|---|---|---|
| Google | OAuth (`accounts.google.com`, `oauth2.googleapis.com`), Calendar API (`www.googleapis.com`) | pagina di login Google, Google Fonts (`fonts.googleapis.com`, in `src/index.css`), foto del profilo (`*.googleusercontent.com`) |
| Resend | invio delle email (`email_services.py`) | — |
| Cloudflare | — | tutto il traffico verso l'app (TLS termina lì) |
| BoardGameGeek | XML API (`config.py`) | immagini dei giochi e logo "Powered by BGG" (`cf.geekdo-images.com`) |
| Unsplash, Pexels | — | immagini di `LandingPage.js` e `AuthPage.js` |
| Have I Been Pwned | configurato (`HAVEIBEENPWNED_URL`) ma **non usato**: il controllo è commentato in `auth_router.py` | — |

Font e immagini esterni non impostano cookie, ma ogni volta comunicano l'IP dell'utente a Google, Unsplash e Pexels. Per ridurre i terzi (task piccolo, frontend):
- caratteri **in locale** (`@fontsource/manrope`, `@fontsource/inter`, `@fontsource/jetbrains-mono`) al posto di Google Fonts;
- immagini della landing e del login copiate in `frontend/public/`.

Con queste due modifiche, Unsplash, Pexels e Google Fonts escono dall'informativa.

## Punti da decidere prima di pubblicare

- **Cancellazione dell'account:** oggi non esiste un endpoint, si fa a mano su richiesta via email. Va bene per l'informativa. Se l'app finisse su Google Play, però, servirebbe un modo per chiederla dall'app e da una pagina web.
- **Resend:** in quale regione è configurato il dominio (USA o UE)? Da indicare, se vuoi essere preciso.
- **Durate:** sessione (24 h), log (14 giorni in Seq; journald e nginx da verificare), tempi di cancellazione (30 giorni proposti).
- **Google OAuth "In production":** la schermata di consenso vuole l'URL dell'informativa sul dominio verificato, e il paragrafo *Limited Use* è già nel testo (F9-06).

## Dove pubblicarla (proposta)

1. **Pagina statica** `frontend/public/privacy.html`: HTML semplice, stessi colori dell'app, italiano e inglese con due ancore (`#it`, `#en`).
   - nginx la serve così com'è (`try_files $uri`) a `https://boardgamehub.kranather.eu/privacy.html`;
   - si legge senza login e senza JavaScript, quindi la vedono anche il controllo di Google, Google Play e chi non ha un account.
2. **Link nel footer:** "Privacy" in `src/components/AppFooter.js` (landing e login) e nel footer di `src/components/Layout.js` (pagine dopo il login).
3. **Link nella schermata di login:** sotto i pulsanti di `src/pages/AuthPage.js`, nella lingua della UI (oggi inglese, Q5): "By signing in you agree to our [Privacy policy](/privacy.html)".
4. **Google Cloud:** stesso URL nella schermata di consenso OAuth (*Privacy policy link*).
5. **Nell'app Android:** il link apre il browser, perché `/privacy.html` non è una route di React.
