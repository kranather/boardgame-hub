# Versioni e release

Ogni esecuzione della pipeline di produzione su `main` produce una nuova versione: non esiste un rilascio "senza versione". Da un altro branch (`DEPLOY_ANY_BRANCH=yes`) la pipeline distribuisce ma non crea versione, tag, APK né release ([`PRODUCTION.md`](PRODUCTION.md#come-si-lancia)). Il meccanismo sta negli step `version` e `release` di [`.woodpecker/production.yaml`](../.woodpecker/production.yaml): [`cicd/ci/version.sh`](../cicd/ci/version.sh), [`cicd/bump-version.sh`](../cicd/bump-version.sh) e [`cicd/ci/github-release.sh`](../cicd/ci/github-release.sh).

## Dove sta la versione

- **`frontend/package.json` → `version`** è l'unica fonte. Da lì la leggono `build.gradle` (`versionName` e `versionCode` dell'APK, vedi [`ANDROID.md`](ANDROID.md)) e il nome dell'APK.
- Ogni versione ha un tag git `vX.Y.Z` su `main`.
- Il backend non ha un numero di versione proprio: `GET /api/` risponde sempre `"version": "1.0.0"` (valore fisso in `server.py`).

## Come si calcola il salto

`bump-version.sh` legge i messaggi dei commit (oggetto e corpo) dall'ultimo tag `v*` a `HEAD`, secondo [Conventional Commits](https://www.conventionalcommits.org/):

| Se tra i commit c'è almeno un... | Salto | Esempio |
|---|---|---|
| tipo con `!` nell'oggetto (`feat!:`, `fix(api)!:`) oppure una riga del corpo che **inizia** con `BREAKING CHANGE:` o `BREAKING-CHANGE:` | major | 1.2.0 → 2.0.0 |
| `feat:` | minor | 1.2.0 → 1.3.0 |
| `fix:`, `perf:` o `refactor:` | patch | 1.2.0 → 1.2.1 |
| nient'altro (solo `docs`, `test`, `chore`, `ci`, `build`...) | patch comunque | 1.2.0 → 1.2.1 |

Vale il salto più alto trovato. `feat`, `fix`, `perf` e `refactor` contano solo se sono nell'**oggetto** del commit, non in una riga del corpo; le parole "BREAKING CHANGE" in mezzo a una frase non fanno un major. Lo scope tra parentesi deve essere in minuscolo (`feat(api):` sì, `feat(API):` no); l'hook `.githooks/commit-msg` controlla già il formato in locale.

Lo script lavora in due tempi. Prima di calcolare, `prepare` controlla che `HEAD` sia l'ultimo commit di `origin/main`: se il branch è andato avanti (per esempio riavviando una pipeline vecchia) si ferma subito con un messaggio, invece di far fallire il push alla fine, dopo il deploy.

1. `prepare` (step `version`, all'inizio): scrive la nuova versione in `frontend/package.json` e in `.release-version`, **senza commit**; la build, l'APK e il sito la usano;
2. `publish` (step `release`, alla fine, solo se il deploy è riuscito): fa il commit `chore(release): vX.Y.Z` come "Woodpecker CI", crea il tag `vX.Y.Z` e fa **un solo** `git push --atomic` del commit su `main` e del tag: se origin rifiuta uno dei due non arriva nessuno dei due.

Per fare push usa il segreto `GITHUB_TOKEN`: se è scaduto o non può scrivere sul repository, lo step `release` fallisce, dopo che sito e backend sono già stati aggiornati.

Dopo ogni rilascio, in locale: porta il commit di release in `development` (`git merge origin/main`) prima di creare un nuovo branch.

## Release GitHub

Lo step `release` crea la release dopo `build-apk`:

- crea una release pubblica (non bozza, non pre-release) sul tag, con nome uguale al tag e senza note;
- allega l'APK `boardgame-hub-v<versione>.apk`.

Se la creazione fallisce (token, oppure release già esistente per quel tag) lo step stampa la risposta di GitHub dopo `Errore creazione release` ed esce con errore.

## Casi da sapere

- **Build o deploy falliti**: nessun tag, perché il commit e il tag si fanno solo alla fine (F8-09). La versione scritta da `prepare` non è mai stata pubblicata e il run successivo la ricalcola.
- **Deploy riuscito ma APK fallito**: il sito ha già la nuova versione, ma non ci sono né tag né release; un nuovo avvio ricalcola la stessa versione, perché nessun tag è stato creato.
- **Release creata, upload dell'APK fallito**: il tag esiste già. Lo script non è ripetibile sullo stesso tag (GitHub rifiuta una seconda release): allega l'APK a mano dalla pagina della release.
- **Release da rifare a mano** (per esempio dopo un token scaduto): con un nuovo avvio della pipeline si ottiene semplicemente la versione successiva. Riusare lo stesso numero richiederebbe di cancellare tag e release su GitHub: sconsigliato.
- Le build locali (`yarn android:local`) usano la versione presente in `package.json` e non creano tag.

Versioni recenti: `v1.3.0`, `v1.3.1`, `v1.4.0` (`git tag --sort=-v:refname`).
