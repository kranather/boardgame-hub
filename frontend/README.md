# BoardGame Hub — Frontend

Single-page app React 19 ([Vite](https://vite.dev/), pnpm, test con Vitest), Tailwind CSS e componenti shadcn/ui. Lo stesso build viene impacchettato come app Android con Capacitor.

## Avvio in locale

Requisiti: Node.js 24 e pnpm 12 (`npm install -g pnpm`). Il backend deve essere in esecuzione (di default su `http://localhost:8001`).

```bash
pnpm install
pnpm start          # http://localhost:3000
```

Le variabili si leggono **solo all'avvio**: dopo averle cambiate, riavviare `pnpm start`. In locale vanno in `frontend/.env.development.local` (ignorato da git), partendo dal modello [`env.example`](env.example) (`Copy-Item env.example .env.development.local`):

| Variabile | Obbligatoria | Uso |
|---|---|---|
| `REACT_APP_BACKEND_URL` | sì | URL del backend senza `/api`, es. `http://localhost:8001`. Se manca, tutte le chiamate falliscono. |
| `REACT_APP_ENABLE_REGISTRATION` | no | `true` mostra il modulo di registrazione; qualsiasi altro valore mostra "registrazione chiusa". |
| `REACT_APP_ENV` | no | Etichetta d'ambiente mostrata nell'header (es. `testing`). |
| `REACT_APP_IMPORT_POLL_INTERVAL_MS` | no | Intervallo di polling dell'import da BGG (default 5000). |
| `REACT_APP_GOOGLE_CLIENT_ID_WEB` | solo Android | Client ID web di Google per il Sign-In nativo (anche per `npx cap sync`). |

Esempio minimo:

```
REACT_APP_BACKEND_URL=http://localhost:8001
REACT_APP_ENABLE_REGISTRATION=true
```

## Comandi

| Comando | Cosa fa |
|---|---|
| `pnpm start` | Server di sviluppo con ricaricamento automatico |
| `pnpm typecheck` | `tsc --noEmit`: controlla i file `.ts`/`.tsx` (strict); i `.js`/`.jsx` non ancora convertiti sono accettati ma non controllati |
| `pnpm lint` | ESLint con `--max-warnings 0` (la build di Vite non lo esegue): in Woodpecker gira prima dei test |
| `pnpm test` | Test Vitest una volta sola; `pnpm test:watch` li rilancia a ogni modifica |
| `pnpm build` | Build di produzione in `build/` (la cartella che leggono gli script di deploy e di Capacitor). |
| `pnpm android:dev` / `pnpm android:release` | Build + `cap sync` + APK debug / release |
| `pnpm android:local` | APK firmato in locale (`scripts/build-apk-local.sh`) |

## Struttura

```
src/
  pages/        una pagina per route (sessioni, gruppi, libreria, notifiche, impostazioni, ...)
  components/   Layout e componenti condivisi; ui/ = componenti shadcn
  contexts/     AuthContext (token, utente, istanza axios)
  lib/          helper puri e testati (giochi disponibili, notifiche, utils)
  helpers/      Google Sign-In nativo, deep link Android
  hooks/
```

I test Vitest stanno accanto al codice (`*.test.js`, `*.test.jsx`).

## Deploy

Gestito dalla pipeline Woodpecker ([`.woodpecker/production.yaml`](../.woodpecker/production.yaml), step `version`, `frontend-build`, `deploy-frontend`, `build-apk`, `release`): versione, test, build, deploy dei file statici e APK. Dettagli in [`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md), [`docs/ANDROID.md`](../docs/ANDROID.md) e [`docs/RELEASE.md`](../docs/RELEASE.md).
