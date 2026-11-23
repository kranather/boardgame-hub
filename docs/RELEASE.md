# Versioni e release

Ogni build Drone di `development` produce una nuova versione: non esiste un rilascio "senza versione". Il meccanismo è tutto nello step `bump-version` di `react-cicd` (`cicd/bump-version.sh`) e nello step `github-release`.

## Dove sta la versione

- **`frontend/package.json` → `version`** è l'unica fonte. Da lì la leggono `build.gradle` (`versionName` e `versionCode` dell'APK, vedi [`ANDROID.md`](ANDROID.md)) e il nome dell'APK.
- Ogni versione ha un tag git `vX.Y.Z` su `development`.
- Il backend non ha un numero di versione proprio: `GET /api/` risponde sempre `"version": "1.0.0"` (valore fisso in `server.py`).

## Come si calcola il salto

`bump-version.sh` legge i messaggi dei commit (oggetto e corpo) dall'ultimo tag `v*` a `HEAD`, secondo [Conventional Commits](https://www.conventionalcommits.org/):

| Se tra i commit c'è almeno un... | Salto | Esempio |
|---|---|---|
| tipo con `!` (`feat!:`, `fix(api)!:`) oppure il testo `BREAKING CHANGE` | major | 1.2.0 → 2.0.0 |
| `feat:` | minor | 1.2.0 → 1.3.0 |
| `fix:`, `perf:` o `refactor:` | patch | 1.2.0 → 1.2.1 |
| nient'altro (solo `docs`, `test`, `chore`, `ci`, `build`...) | patch comunque | 1.2.0 → 1.2.1 |

Vale il salto più alto trovato. Lo scope tra parentesi deve essere in minuscolo (`feat(api):` sì, `feat(API):` no); l'hook `.githooks/commit-msg` controlla già il formato in locale.

Poi lo script:

1. scrive la nuova versione in `frontend/package.json`;
2. fa il commit `chore(release): vX.Y.Z` come "Drone CI";
3. crea il tag `vX.Y.Z`;
4. fa push del commit su `development` e del tag;
5. scrive la versione in `.release-version`, letto da `github-release`.

Per fare push usa `GITHUB_TOKEN_TESTING`: se il token è scaduto o non può scrivere sul repository, lo step fallisce e con lui tutta `react-cicd` (build, deploy del frontend, APK). La pipeline del backend è indipendente e continua.

Dopo ogni build, in locale: `git pull` su `development` per avere il commit di release prima di creare un nuovo branch.

## Release GitHub

`github-release` parte dopo `build-apk`:

- crea una release pubblica (non bozza, non pre-release) sul tag, con nome uguale al tag e senza note;
- allega l'APK `boardgame-hub-v<versione>-testing.apk`.

Se la creazione fallisce (token, oppure release già esistente per quel tag) lo step stampa la risposta di GitHub dopo `Errore creazione release` ed esce con errore.

## Casi da sapere

- **Build fallita dopo `bump-version`**: commit e tag sono già su GitHub, ma la release no. Il build successivo parte dall'ultimo tag e crea la versione seguente: nella numerazione resta un buco, e quel tag non ha una release. Non serve sistemarlo.
- **Deploy del frontend riuscito ma APK fallito**: il sito ha già la nuova versione, la release GitHub no.
- **Release da rifare a mano** (per esempio dopo un token scaduto): con un build Drone nuovo si ottiene semplicemente la versione successiva. Riusare lo stesso numero richiederebbe di cancellare tag e release su GitHub: sconsigliato.
- Le build locali (`yarn android:local`) usano la versione presente in `package.json` e non creano tag.

Versioni recenti: `v1.1.3`, `v1.1.4`, `v1.2.0` (`git tag --sort=-v:refname`).
