# Informativa privacy (bozza) / Privacy policy (draft)

> **Testo sorgente dell'informativa.** La versione pubblicata è [`frontend/public/privacy.html`](../../frontend/public/privacy.html): se cambi una delle due, cambia anche l'altra. I campi tra `[parentesi quadre]` li compila il titolare. Il contenuto è ricavato dal codice al 2026-11-29: se l'app cambia (nuovi servizi, nuovi dati), va aggiornata. Non è una consulenza legale.
>
> Pubblicata a `https://boardgamehub.kranather.eu/privacy.html` (vedi [`README.md`](README.md)).

---

## Italiano

*Ultimo aggiornamento: 29/11/2026*

BoardGame Hub è un'app gratuita per organizzare serate di giochi da tavolo con i propri gruppi. Questa pagina spiega quali dati usa, perché e come puoi controllarli.

### Chi è il titolare

Massimiliano Cantini, privato cittadino, Italia. L'app non ha scopo di lucro: niente pubblicità, niente abbonamenti.
Contatto per qualsiasi domanda sulla privacy: **support@kranather.eu**.

### Quali dati usiamo e perché

| Dato | Da dove arriva | A cosa serve |
|---|---|---|
| Indirizzo email | da te, o dal tuo account Google | accesso all'account, email di servizio (verifica dell'indirizzo, inviti nei gruppi e risposte agli inviti) |
| Password | da te, solo se ti registri con email e password | accesso. È salvata solo in forma cifrata non reversibile (hash): nessuno può leggerla |
| Nickname | creato dall'app a partire dalla tua email | mostrarti agli altri membri dei tuoi gruppi |
| Foto del profilo | dal tuo account Google, o un indirizzo di immagine che indichi tu (salviamo solo il collegamento: l'immagine resta dov'è) | mostrarla nell'app a te e ai membri dei tuoi gruppi |
| Quello che inserisci | da te | far funzionare l'app: gruppi e membri, inviti, sessioni di gioco, voti su date e giochi, librerie di giochi, nome utente BoardGameGeek, preferenze (tema, colore, notifiche) |
| Calendario Google (facoltativo) | solo se attivi l'integrazione | l'app crea **un calendario secondario suo** nel tuo Google Calendar e ci scrive le sessioni a cui partecipi. Chiede solo il permesso `calendar.app.created`: **non vede né modifica gli altri tuoi calendari**. I token di accesso sono salvati cifrati |
| Feed del calendario (facoltativo) | creato dall'app su tua richiesta | un indirizzo privato da aggiungere alla tua app di calendario. Chi conosce l'indirizzo vede le tue sessioni: puoi rigenerarlo quando vuoi |
| Log tecnici | dal funzionamento dell'app | sicurezza e correzione degli errori: data e ora, operazione richiesta, esito, identificativo interno dell'utente. Token ed email vengono tolti automaticamente. Conservati per circa 14 giorni |

Non usiamo i tuoi dati per pubblicità o profilazione, **non li vendiamo e non li cediamo** a nessuno.

**Basi giuridiche (GDPR, art. 6):** l'esecuzione del servizio che chiedi iscrivendoti (account, gruppi, sessioni, email di servizio); il legittimo interesse a tenere l'app sicura e funzionante (log tecnici); il tuo consenso per l'integrazione con Google Calendar, che puoi revocare in qualsiasi momento dalle impostazioni.

**Dati di Google.** L'uso e il trasferimento ad altre app delle informazioni ricevute dalle API di Google rispettano la [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), compresi i requisiti di *Limited Use*. Usiamo questi dati solo per le funzioni descritte qui, non li usiamo per pubblicità e non li leggono persone, salvo che tu lo chieda o serva per la sicurezza o per obbligo di legge.

### Dove sono i dati

I dati sono conservati su un server del titolare, in Italia. Per funzionare, l'app si appoggia a questi servizi esterni, che trattano solo i dati necessari al loro compito:

| Servizio | Per cosa | Cosa riceve |
|---|---|---|
| **Cloudflare** | protezione e connessione sicura (HTTPS) tra il tuo dispositivo e il server | il traffico verso l'app, compreso il tuo indirizzo IP |
| **Google** | accesso con Google; Google Calendar (se lo attivi); caratteri tipografici (Google Fonts); foto del profilo | i dati del login, gli eventi del calendario secondario, il tuo indirizzo IP quando il browser scarica caratteri e foto |
| **Resend** | invio delle email | il tuo indirizzo email e il testo del messaggio |
| **BoardGameGeek** | importazione della tua collezione di giochi; immagini dei giochi | il nome utente BoardGameGeek che indichi; il tuo indirizzo IP quando il browser scarica le immagini |
| **Unsplash, Pexels** | immagini delle pagine iniziale e di accesso | il tuo indirizzo IP quando il browser scarica le immagini |

Alcuni di questi servizi hanno sede negli Stati Uniti. Il trasferimento avviene con le garanzie previste dal GDPR (per esempio l'EU-US Data Privacy Framework o le clausole contrattuali standard di ciascun fornitore).

### Cookie e memoria del browser

L'app usa **solo strumenti tecnici**, necessari per farti restare collegato. Per questo non c'è un banner dei cookie.

- Cookie `auth_token`: tiene aperta la sessione dopo l'accesso. È protetto (HttpOnly, Secure) e scade dopo 24 ore o quando esci.
- Memoria locale del browser (`localStorage`): contiene il token di accesso, per lo stesso scopo. Viene cancellato quando esci.
- Cloudflare può impostare propri cookie tecnici di sicurezza (per esempio contro i bot).

Niente cookie di profilazione, niente statistiche o strumenti di tracciamento di terze parti.

### Per quanto tempo

I dati dell'account restano finché l'account esiste. Puoi cancellarlo da solo in qualsiasi momento da **Impostazioni → Delete account**: profilo, libreria, notifiche e collegamento a Google vengono eliminati subito, e i tuoi voti e la tua presenza nelle sessioni vengono tolti. I gruppi di cui sei l'unico membro vengono cancellati con le loro sessioni; negli altri il gruppo continua (se eri l'unico amministratore lo diventa il membro presente da più tempo) e le sessioni ancora aperte che hai creato vengono annullate. Restano soltanto: il testo di alcune notifiche già arrivate ad altri membri, che può contenere il tuo nickname, e le copie di sicurezza del database fatte prima degli aggiornamenti (se ne tengono al massimo 5, le più vecchie vengono sostituite). Se non riesci a farlo da solo, scrivi a support@kranather.eu: cancelliamo entro 30 giorni. I log tecnici si cancellano da soli dopo circa 14 giorni.

### I tuoi diritti

Puoi chiedere in qualsiasi momento di **vedere** i tuoi dati, **correggerli**, **cancellarli** (compreso l'intero account), riceverne una **copia**, oppure **opporti** a un trattamento o limitarlo. Scrivi a **support@kranather.eu**: rispondiamo entro 30 giorni.

Puoi scollegare Google Calendar dalle impostazioni dell'app, e revocare l'accesso dell'app anche dal tuo account Google (<https://myaccount.google.com/permissions>).

Se pensi che i tuoi dati siano trattati male, puoi rivolgerti al [Garante per la protezione dei dati personali](https://www.garanteprivacy.it).

### Minori

L'app non è pensata per chi ha meno di 14 anni.

### Modifiche

Se questa informativa cambia, la nuova versione viene pubblicata su questa pagina con la data aggiornata. Per cambiamenti importanti avvisiamo gli utenti nell'app o per email.

---

## English

*Last updated: 29/11/2026*

BoardGame Hub is a free app for organising board game nights with your groups. This page explains what data it uses, why, and how you can control it.

### Who is responsible

Massimiliano Cantini, a private individual in Italy. The app is non-profit: no ads, no subscriptions.
Contact for any privacy question: **support@kranather.eu**.

### What data we use and why

| Data | Where it comes from | What it is for |
|---|---|---|
| Email address | from you, or from your Google account | signing in, service emails (address verification, group invitations and replies to them) |
| Password | from you, only if you sign up with email and password | signing in. It is stored only as a one-way hash: nobody can read it |
| Nickname | created by the app from your email | showing you to the other members of your groups |
| Profile picture | from your Google account, or an image address you enter (we store only the link: the image stays where it is) | showing it in the app to you and to the members of your groups |
| What you enter | from you | running the app: groups and members, invitations, game sessions, votes on dates and games, game libraries, BoardGameGeek username, preferences (theme, colour, notifications) |
| Google Calendar (optional) | only if you turn on the integration | the app creates **its own secondary calendar** in your Google Calendar and adds the sessions you take part in. It asks only for the `calendar.app.created` permission: **it cannot see or change your other calendars**. Access tokens are stored encrypted |
| Calendar feed (optional) | created by the app when you ask | a private address to add to your calendar app. Anyone who knows the address can see your sessions: you can regenerate it at any time |
| Technical logs | from the app running | security and fixing errors: date and time, requested operation, outcome, internal user identifier. Tokens and emails are removed automatically. Kept for about 14 days |

We do not use your data for advertising or profiling, and we **do not sell or share it** with anyone.

**Legal bases (GDPR, Art. 6):** providing the service you ask for when you sign up (account, groups, sessions, service emails); our legitimate interest in keeping the app secure and working (technical logs); your consent for the Google Calendar integration, which you can withdraw at any time in the settings.

**Google data.** BoardGame Hub's use and transfer to any other app of information received from Google APIs adheres to the [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), including the Limited Use requirements. We use this data only for the features described here, we do not use it for advertising, and no person reads it unless you ask, or it is needed for security or required by law.

### Where the data is

The data is stored on a server owned by the controller, in Italy. To work, the app relies on these external services, which process only the data they need for their task:

| Service | What for | What it receives |
|---|---|---|
| **Cloudflare** | protection and secure connection (HTTPS) between your device and the server | the traffic to the app, including your IP address |
| **Google** | Sign in with Google; Google Calendar (if you turn it on); fonts (Google Fonts); profile pictures | sign-in data, the events of the secondary calendar, your IP address when your browser downloads fonts and pictures |
| **Resend** | sending emails | your email address and the text of the message |
| **BoardGameGeek** | importing your game collection; game images | the BoardGameGeek username you enter; your IP address when your browser downloads the images |
| **Unsplash, Pexels** | images on the home and sign-in pages | your IP address when your browser downloads the images |

Some of these services are based in the United States. Transfers rely on the safeguards provided by the GDPR (for example the EU-US Data Privacy Framework or each provider's standard contractual clauses).

### Cookies and browser storage

The app uses **only technical tools**, needed to keep you signed in. This is why there is no cookie banner.

- `auth_token` cookie: keeps your session open after you sign in. It is protected (HttpOnly, Secure) and expires after 24 hours or when you sign out.
- Browser local storage (`localStorage`): holds the access token, for the same purpose. It is deleted when you sign out.
- Cloudflare may set its own technical security cookies (for example against bots).

No profiling cookies, no analytics, no third-party tracking tools.

### How long

Account data is kept for as long as the account exists. You can delete it yourself at any time from **Settings → Delete account**: your profile, library, notifications and Google connection are deleted at once, and your votes and your place in sessions are removed. Groups where you are the only member are deleted with their sessions; in the others the group goes on (if you were the only admin, the member who has been there longest becomes admin) and the sessions you created that are still open are cancelled. Only two things remain: the text of some notifications already delivered to other members, which may contain your nickname, and the database backups made before updates (at most 5 are kept; older ones are replaced). If you cannot do it yourself, write to support@kranather.eu: we delete within 30 days. Technical logs delete themselves after about 14 days.

### Your rights

At any time you can ask to **access** your data, **correct** it, **delete** it (including the whole account), get a **copy** of it, or **object to** or restrict its processing. Write to **support@kranather.eu**: we reply within 30 days.

You can disconnect Google Calendar in the app settings, and also remove the app's access from your Google account (<https://myaccount.google.com/permissions>).

If you think your data is mishandled, you can complain to the Italian data protection authority, the [Garante per la protezione dei dati personali](https://www.garanteprivacy.it), or to the authority of your country.

### Children

The app is not meant for children under 14.

### Changes

If this policy changes, the new version is published on this page with the updated date. For important changes we tell users in the app or by email.
