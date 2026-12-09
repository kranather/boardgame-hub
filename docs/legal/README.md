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
- Log: Seq (14 giorni, [`infra/SEQ_SETUP.md`](../infra/SEQ_SETUP.md)) e journald e nginx sul CT 170 e NPM sul CT 168, tutti a circa 14 giorni ([`PRODUCTION.md`](../PRODUCTION.md#durata-dei-log)). Token ed email sono tolti automaticamente ([`LOGGING.md`](../LOGGING.md)). L'IP degli utenti oggi non arriva al backend: nginx vede quello di NPM ([`PRODUCTION.md`](../PRODUCTION.md#traffico-in-ingresso)).

## Cancellazione dell'account

L'utente può cancellare l'account da solo (Impostazioni → Delete account, F6-06; cosa succede a gruppi e sessioni: [`AUTH.md`](../AUTH.md#cancellazione-dellaccount)). Restano il testo di notifiche già arrivate ad altri che contiene il suo nickname e le ultime 5 copie del database fatte prima delle migrazioni (`/opt/boardgame-hub/backups/` sul CT 170): l'informativa lo dice. A chi scrive a `support@kranather.eu` per cancellarsi si indica la procedura nelle Impostazioni; se non può usarla, la cancellazione va fatta a mano sul database (non c'è un comando pronto) entro 30 giorni.

## Cookie e storage del browser

| Nome | Tipo | Chi lo imposta | Scopo |
|---|---|---|---|
| `auth_token` | cookie HttpOnly, `Secure`, `SameSite=None`, dominio `.kranather.eu`, durata `TOKEN_EXPIRY_HOURS` (24 h) | backend (`google_auth_router._set_auth_cookie`) | sessione |
| `token` | `localStorage` | frontend (`AuthContext.js`) | lo stesso JWT, per l'header `Authorization` (da togliere con F5-10, Q3) |
| `__cf_bm` e simili | cookie | Cloudflare, se le sue protezioni li attivano | sicurezza |

Nel codice del frontend non ci sono analytics, pixel o SDK di tracciamento: niente Google Analytics, Firebase, Sentry o simili. Il login Google sul web è un redirect lato server, e su Android usa il plugin nativo: nessuno script di Google nelle pagine. `@react-oauth/google`, installato ma mai importato, è stato tolto il 2026-11-29.

Con soli cookie tecnici **il banner non serve** (Linee guida cookie del Garante, 10 giugno 2021): basta l'informativa.

## Servizi esterni

| Servizio | Dal server | Dal browser dell'utente |
|---|---|---|
| Google | OAuth (`accounts.google.com`, `oauth2.googleapis.com`), Calendar API (`www.googleapis.com`) | pagina di login Google, foto del profilo (`*.googleusercontent.com`) |
| Resend | invio delle email (`email_services.py`) | — |
| Cloudflare | — | tutto il traffico verso l'app (TLS termina lì) |
| BoardGameGeek | XML API (`config.py`) | immagini dei giochi e logo "Powered by BGG" (`cf.geekdo-images.com`) |

**Immagini esterne: perché non le salviamo noi (GH-8, 2026-12-10).** Le immagini dei giochi e le foto del profilo restano sui server di BGG e di Google: nel DB c'è solo l'indirizzo.
- **Cache:** BGG le serve da CloudFront con `Cache-Control: public, max-age=157680000` (5 anni), Google con `max-age=86400` (1 giorno). Una copia sul CT 170 non migliorerebbe la cache.
- **Diritti:** le copertine sono protette dal copyright dei produttori o di chi le ha caricate su BGG; una copia sul nostro server sarebbe una riproduzione, mentre il link no. I termini d'uso dell'API XML di BGG vanno letti prima di cambiare idea.
- **Peso:** il problema reale è il peso, perché `image_url` è l'originale caricato su BGG (circa 200-800 KB). Lo risolve la miniatura di BGG (GH-12).
- **Foto Google:** le chiediamo senza `Referer` (`referrerPolicy="no-referrer"`), perché Google spesso rifiuta le richieste che arrivano da altri siti. Se non si carica, si vede l'iniziale del nome.

Dal F6-07 (dicembre 2026) i caratteri (`@fontsource/manrope`, `@fontsource/inter`, `@fontsource/jetbrains-mono`, solo il sottoinsieme latino) e le quattro immagini della pagina iniziale e di accesso (`frontend/public/images/`, scaricate da Unsplash e Pexels, licenze che non chiedono attribuzione) sono nel bundle dell'app: Google Fonts, Unsplash e Pexels non vedono più l'IP dell'utente e sono fuori dall'informativa. Restano esterni le foto del profilo di Google, le immagini dei giochi e il logo di BoardGameGeek.

## Punti da decidere prima di pubblicare

- **Cancellazione dell'account:** oggi non esiste un endpoint, si fa a mano su richiesta via email. Il pulsante nelle impostazioni è il task F6-06.
- **Resend:** in quale regione è configurato il dominio (USA o UE)? Da verificare: per ora il testo è generico.
- **Durate:** decise il 2026-11-29: sessione 24 h, log circa 14 giorni ovunque ([`PRODUCTION.md`](../PRODUCTION.md#durata-dei-log)), cancellazione su richiesta entro 30 giorni.
- **Google OAuth "In production":** la schermata di consenso vuole l'URL dell'informativa sul dominio verificato, e il paragrafo *Limited Use* è già nel testo (F9-06).

## Pubblicazione

- **Pagina:** [`frontend/public/privacy.html`](../../frontend/public/privacy.html), a `https://boardgamehub.kranather.eu/privacy.html`.
  - HTML statico, italiano (`#it`) e inglese (`#en`), con i colori dell'app e il tema chiaro o scuro del sistema;
  - non carica niente da terzi: niente script, font o immagini esterni;
  - nginx la serve così com'è, senza login e senza JavaScript; nell'app Android si apre dai file dell'APK.
  - È generata da [`PRIVACY_POLICY.md`](PRIVACY_POLICY.md): quando cambi il testo, cambia entrambi. Un test Jest (`src/lib/legal.test.js`) controlla che la pagina esista, abbia le due lingue e non carichi risorse esterne.
- **Link:** `PRIVACY_POLICY_URL` in `src/lib/legal.ts`, usato da:
  - "Privacy" nel footer di `AppFooter.js` (landing e login) e di `Layout.js` (pagine dopo il login);
  - "By signing in you agree to our Privacy policy" sotto le schede di `AuthPage.js`.
  - È un `<a href>` normale, non un `<Link>` di React Router, perché la pagina non è una route di React.
- **Google Cloud:** lo stesso URL nella schermata di consenso OAuth, prima di pubblicarla (F9-06).

Ancora aperti:
- regione di Resend, da verificare; il testo resta generico;
- cancellazione dell'account dall'app (F6-06): quando ci sarà, l'informativa va aggiornata;
- font e immagini in locale: fatto (F6-07).
