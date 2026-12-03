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

- crea una release pubblica (non bozza, non pre-release) sul tag, con nome uguale al tag e con le note di rilascio come testo (`.release-notes.md`, vedi sotto);
- allega l'APK `boardgame-hub-v<versione>.apk`.

Se la creazione fallisce (token, oppure release già esistente per quel tag) lo step stampa la risposta di GitHub dopo `Errore creazione release` ed esce con errore.

## Note di rilascio

Le scrive [`cicd/release-notes.sh`](../cicd/release-notes.sh) nello step `version`, sugli stessi commit che decidono il salto di versione (le regole sono in [`cicd/commit-rules.sh`](../cicd/commit-rules.sh), comuni a `bump-version.sh`). Finiscono in due posti:

- il testo della release GitHub (`.release-notes.md`, inviato come JSON costruito con `jq`);
- una sezione `## vX.Y.Z — AAAA-MM-GG` in cima a [`CHANGELOG.md`](../CHANGELOG.md), nello stesso commit `chore(release)` della versione. Una versione che non arriva al rilascio non lascia note.

Due parti (decisione Q14):

1. **Per chi usa l'app**, in italiano: le righe `Nota: ...` dei corpi dei commit, così come sono scritte, una per riga dell'elenco. Contano solo le righe che iniziano esattamente con `Nota: `, da qualsiasi tipo di commit. Se nessun commit ne ha: "Miglioramenti interni.".
2. **Per chi sviluppa**: la riga del build (numero e link della pipeline Woodpecker, commit, data), poi una riga per commit, `**scope**: oggetto (hash con link)`, raggruppate in quest'ordine:

| Sezione | Commit |
|---|---|
| Modifiche incompatibili | `!` nell'oggetto o `BREAKING CHANGE:` a inizio riga del corpo, con il testo del footer |
| Novità | `feat` |
| Correzioni | `fix` |
| Prestazioni | `perf` |
| Refactor | `refactor` |
| Pipeline e deploy | `ci`, `build`, e ogni commit con scope `cicd`, `deploy` o `release`, di qualunque tipo |

Esclusi: `docs`, `test`, `style`, `chore`, `revert`, i commit `chore(release)` e i merge. Se non resta nulla: "Solo modifiche interne (documentazione e test).".

**Come scrivere un commit che diventa una buona riga:** l'oggetto si legge da solo, senza il contesto del branch ("keep pending group invites reachable after mark all read", non "fix bug"). Se la modifica si vede nell'app, aggiungi la `Nota:`:

```
fix(frontend): keep pending group invites reachable after "mark all read"

The dropdown now lists unread notifications plus pending invites.

Nota: gli inviti a un gruppo restano nel menu anche dopo "segna tutte come lette"
```

**Correggere una release già pubblicata:** il testo si modifica a mano dalla pagina della release su GitHub (*Edit release*). Se va corretto anche `CHANGELOG.md`, si fa con un commit `docs(changelog): ...` su `development`: la pipeline non riscrive le sezioni già pubblicate, aggiunge solo quella nuova in cima.

Le versioni fino a v1.4.0 sono state ricostruite dai tag il 2026-11-29: non hanno righe per gli utenti né il numero del build.

## Casi da sapere

- **Repository rinominato su GitHub** (F8-18): Woodpecker continua a passare il vecchio nome in `CI_REPO`. `git push` segue il reindirizzamento, l'API REST invece risponde `301 Moved Permanently` alla creazione della release. `github-release.sh` chiede prima a GitHub il nome attuale e crea la release lì, con una nota nel log. Conviene comunque aggiornare il nome in Woodpecker (impostazioni del repository) e il `remote` locale (`git remote set-url origin <nuovo URL>`).
- **Tag senza release** (come v1.5.0 il 2026-11-30, prima di F8-18): commit e tag sono su `main`, la release no. Si crea a mano dalla pagina dei tag su GitHub (*Create release from tag*), con il testo della sezione della versione in `CHANGELOG.md` e, se serve, un APK costruito in locale (`pnpm android:local`, [`ANDROID.md`](ANDROID.md)). Un nuovo avvio della pipeline non la ricrea: produce la versione successiva.

- **Build o deploy falliti**: nessun tag, perché il commit e il tag si fanno solo alla fine (F8-09). La versione scritta da `prepare` non è mai stata pubblicata e il run successivo la ricalcola.
- **Deploy riuscito ma APK fallito**: il sito ha già la nuova versione, ma non ci sono né tag né release; un nuovo avvio ricalcola la stessa versione, perché nessun tag è stato creato.
- **Release creata, upload dell'APK fallito**: il tag esiste già. Lo script non è ripetibile sullo stesso tag (GitHub rifiuta una seconda release): allega l'APK a mano dalla pagina della release.
- **Release da rifare a mano** (per esempio dopo un token scaduto): con un nuovo avvio della pipeline si ottiene semplicemente la versione successiva. Riusare lo stesso numero richiederebbe di cancellare tag e release su GitHub: sconsigliato.
- Le build locali (`pnpm android:local`) usano la versione presente in `package.json` e non creano tag.

Versioni recenti: `v1.3.0`, `v1.3.1`, `v1.4.0` (`git tag --sort=-v:refname`).
