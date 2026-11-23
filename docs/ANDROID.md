# App Android

L'app Android è il frontend React impacchettato con **Capacitor 8** (`frontend/android/`). Non c'è codice nativo scritto a mano oltre alla configurazione Gradle e al manifest: la WebView carica la stessa build di `yarn build`.

## Configurazione

| File | Cosa contiene |
|---|---|
| `frontend/capacitor.config.js` | `appId: com.boardgame.hub`, `webDir: build`, `androidScheme: 'https'` (l'origine della WebView è `https://localhost`, per questo è in `CORS_ORIGINS`), plugin `GoogleAuth` con scope `profile`, `email`, `calendar.app.created` e `forceCodeForRefreshToken: true` |
| `frontend/android/variables.gradle` | SDK (`minSdk 24`, `compileSdk`/`targetSdk 36`) e host degli App Link (`applinksHostTesting`, `applinksHostProduction`, oggi entrambi `boardgamehub.kranather.eu`) |
| `frontend/android/app/build.gradle` | versione, suffisso del pacchetto, firma, host degli App Link (sotto) |
| `frontend/android/app/src/main/AndroidManifest.xml` | intent-filter App Link `https://<host>/sessions...` con `autoVerify` |
| `frontend/android/app/src/main/res/xml/network_security_config.xml` | HTTP in chiaro permesso solo verso `localhost`, `127.0.0.1`, `10.0.2.2` (emulatore); tutto il resto solo HTTPS |

### Variabili lette da Gradle

| Variabile | Effetto | Valore in CI (testing) |
|---|---|---|
| `ANDROID_APP_ID_SUFFIX` | suffisso del pacchetto: `com.boardgame.hub` + suffisso | `.testing` |
| `ANDROID_VERSION_NAME_SUFFIX` | suffisso del `versionName` | `-testing` |
| `ANDROID_KEYSTORE_FILE` | keystore di firma; se manca l'APK release **non è firmato** (non installabile) | `/tmp/release.keystore` |
| `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD` | credenziali del keystore | dai segreti Drone |
| `ANDROID_APPLINKS_HOST` | sovrascrive l'host degli App Link di `variables.gradle` | non impostata |
| `REACT_APP_GOOGLE_CLIENT_ID_WEB` | letta da `capacitor.config.js` durante `npx cap sync`: `serverClientId` del plugin Google | segreto `GOOGLE_CLIENT_ID_TESTING` |

Pacchetti diversi (`com.boardgame.hub` e `com.boardgame.hub.testing`) si possono installare insieme sullo stesso telefono.

### Versione

`build.gradle` legge `frontend/package.json` (aggiornato da `bump-version`, vedi [`RELEASE.md`](RELEASE.md)):

- `versionName` = versione + suffisso, per esempio `1.2.0-testing`;
- `versionCode` = `major × 10000 + minor × 100 + patch` (1.2.0 → 10200). Minor e patch devono restare sotto 100, altrimenti il codice non cresce in modo monotono.

## Google Sign-In nativo

Nel browser il login Google è il redirect gestito dal backend; nell'app usa il plugin `@codetrix-studio/capacitor-google-auth` (`src/helpers/googleAuth.js`), che restituisce un `id_token` e un `serverAuthCode` inviati al backend. Il flusso completo è in [`AUTH.md`](AUTH.md).

Su Google Cloud Console servono:

- il client OAuth **Web** (lo stesso del backend): il suo id va in `REACT_APP_GOOGLE_CLIENT_ID_WEB`. Il plugin vuole questo, **non** il client Android;
- un client OAuth **Android** per ogni coppia pacchetto + certificato: `com.boardgame.hub.testing` con lo SHA-1 del keystore di testing. Se il pacchetto o la chiave di firma cambiano, il login nativo fallisce finché non registri la nuova coppia.

Per leggere SHA-1 e SHA-256 del keystore: `keytool -list -v -keystore <file> -alias <alias>`.

## App Link (deep link)

Un link `https://boardgamehub.kranather.eu/sessions/...` aperto sul telefono apre l'app invece del browser, se:

1. l'intent-filter del manifest ha quell'host (da `variables.gradle` o `ANDROID_APPLINKS_HOST`);
2. il sito pubblica `https://boardgamehub.kranather.eu/.well-known/assetlinks.json` con il pacchetto e lo **SHA-256** del certificato di firma. Il file è `frontend/public/.well-known/assetlinks.json`, finisce nella build e viene distribuito con il frontend; oggi elenca `com.boardgame.hub` e `com.boardgame.hub.testing` con la stessa impronta.

Nell'app, `registerDeepLinkHandler` (`src/helpers/deepLinks.js`, registrato in `App.js`) ascolta `appUrlOpen` e passa percorso, query e hash a React Router. Fuori dall'app nativa non fa nulla.

Se cambi chiave di firma, aggiorna l'impronta in `assetlinks.json`, altrimenti Android non verifica il dominio e i link si aprono nel browser. Verifica sul telefono: `adb shell pm get-app-links com.boardgame.hub.testing` (stato `verified`).

## Build in CI

Lo step `build-apk` di `react-cicd` (immagine `mingc/android-build-box`):

1. controlla che i quattro segreti di firma ci siano, decodifica `ANDROID_KEYSTORE_BASE64_TESTING` in `/tmp/release.keystore`;
2. scrive `frontend/.env` come `build-react`, `yarn install` con le devDependencies, `yarn build` (qui con `CI=false` e ESLint disattivato: il lint è già stato fatto da `build-react`);
3. `npx cap sync android`, `./gradlew assembleRelease`;
4. copia l'APK in `boardgame-hub-v<versione>-testing.apk`, che `github-release` allega alla release; cancella il keystore.

Per creare il segreto del keystore: `base64 -w0 release.keystore` e incolla l'output nel segreto `ANDROID_KEYSTORE_BASE64_TESTING`.

## Build in locale

Prerequisiti: JDK 21 e Android SDK (per esempio quelli di Android Studio), `bash` (Git Bash su Windows), e per `--install` `adb` nel `PATH`.

| Comando (da `frontend/`) | Risultato |
|---|---|
| `yarn android:dev` | build React, `cap sync`, APK **debug** (`android/app/build/outputs/apk/debug/`), firmato con la chiave di debug: il login Google nativo non funziona |
| `yarn android:release` | come sopra ma `assembleRelease`; firmato solo se le variabili `ANDROID_KEYSTORE_*` sono impostate |
| `yarn android:local` | `scripts/build-apk-local.sh`: APK release firmato come in CI |
| `yarn android:local --install` | in più `adb install -r` sul telefono collegato |

`scripts/build-apk-local.sh` legge le variabili da `frontend/.env.local-build` (ignorato da git): `REACT_APP_BACKEND_URL`, `REACT_APP_IMPORT_POLL_INTERVAL_MS`, `REACT_APP_ENABLE_REGISTRATION`, `REACT_APP_ENV`, `REACT_APP_GOOGLE_CLIENT_ID_WEB`, `ANDROID_APP_ID_SUFFIX` (può essere vuota), `ANDROID_VERSION_NAME_SUFFIX`, `ANDROID_KEYSTORE_FILE`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`. Il messaggio d'errore dello script cita un modello `.env.local-build.example`, che però non è nel repository: crea il file a mano con queste chiavi. Lo script salva il tuo `frontend/.env`, lo sostituisce per la build e lo ripristina alla fine, anche in caso di errore. L'APK finisce in `frontend/boardgame-hub-v<versione>-<env>-local.apk`.

Con lo stesso keystore della CI l'APK locale ha lo stesso SHA-1 e lo stesso pacchetto: login Google e App Link funzionano senza registrare nulla.

Per il debug: con il telefono collegato apri `chrome://inspect` in Chrome sul PC.
