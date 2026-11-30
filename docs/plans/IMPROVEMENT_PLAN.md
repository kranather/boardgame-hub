# Piano di lavoro — Miglioramento BoardGame Hub

> **Documento vivo.** È il punto di ripartenza per chiunque (persona o agente AI) riprenda il lavoro.
> Va aggiornato **dopo ogni task completato** (checkbox + riga nel [Registro avanzamento](#registro-avanzamento)).

- **Creato:** 2026-11-22
- **Baseline:** branch `development`, commit `c0957ff` (v1.2.0)
- **Origine:** ispezione completa di codice e documentazione (vedi sezione [Contesto](#contesto))

---

## Protocollo di ripresa (leggere per primo)

### Regole fisse

- **Un task = un branch.** Ogni branch parte da `development` aggiornato.
- **Il merge lo fa l'utente, in locale.** L'agente non fa mai `git merge`, `git push`, PR, rebase di `development` o modifiche a `main`.
- **Il piano si aggiorna nel branch del task**, nello stesso commit (o in un commit finale) del lavoro: ciò che è mergiato in `development` corrisponde esattamente a ciò che è segnato `[x]`.
- **Dopo ogni task l'agente si ferma** e attende che l'utente confermi il merge. Non inizia mai il task successivo di propria iniziativa.

### Nome del branch

`<tipo>/<ID>-<descrizione-breve-kebab>`, dove `<tipo>` è un tipo dei Conventional Commits coerente con il task:

| Tipo | Uso | Esempio |
|---|---|---|
| `fix` | bug | `fix/F1-01-remove-member-target` |
| `test` | infrastruttura o test | `test/F2-01-pytest-infra` |
| `docs` | documentazione | `docs/D1-readme-env` |
| `refactor` | refactor | `refactor/F4-03-game-session-service` |
| `chore` / `ci` / `build` | pulizie, CI, dipendenze | `ci/F2-06-drone-checks`, `chore/F2-05-requirements` |
| `feat` | nuove funzionalità | `feat/F1-12-resend-verification` |

### Procedura all'inizio di una sessione (ripresa)

1. `git checkout development` (se ci sono modifiche non committate su un altro branch: **fermati e chiedi**).
2. Leggi questo file **dalla versione su `development`**: il [Registro avanzamento](#registro-avanzamento) indica l'ultimo task mergiato.
3. Controlla i branch dei task: `git branch --list "*/F*" "*/D*"` e `git branch --no-merged development`.
   - **Esiste un branch di task non mergiato con il task segnato `[x]` al suo interno** → il lavoro è finito e in attesa di merge: comunica all'utente il nome del branch e **fermati**.
   - **Esiste un branch di task non mergiato con il task incompleto** → fai checkout di quel branch e riprendi il lavoro da lì.
   - **Nessun branch pendente** → prosegui al punto 4.
4. Prendi il **primo task non completato** seguendo l'[Ordine di esecuzione](#ordine-di-esecuzione) (non l'ordine delle sezioni). Salta i task `[!]`.

### Procedura per ogni task

1. `git checkout development` e verifica che il branch del task precedente sia mergiato (`git branch --merged development` lo elenca). Se non lo è: **fermati** e avvisa l'utente.
2. `git checkout -b <tipo>/<ID>-<descrizione>`.
3. Prima di toccare un file, **rileggilo**: i numeri di riga in questo piano si riferiscono al commit `c0957ff` e possono essere spostati.
4. Implementa il fix + il test di regressione indicato; esegui i test (vedi [Comandi](#comandi)).
5. Commit con [Conventional Commits](https://www.conventionalcommits.org/) (l'hook `.githooks/commit-msg` lo impone), es. `fix(playgroups): remove target member instead of admin`. Più commit nel branch sono ammessi.
6. In questo file: segna il task `[x]` e aggiungi una riga al registro (data, ID, branch, note). Commit: `docs(plan): mark <ID> as done`.
7. Comunica all'utente: ID del task, nome del branch, sintesi delle modifiche, esito dei test. Poi **fermati e attendi** la conferma del merge.
8. Quando l'utente conferma il merge: `git checkout development`, verifica con `git log --oneline -5` che i commit del branch siano presenti, poi passa al task successivo (dal punto 1).

### Azioni a carico dell'utente

L'agente **non** esegue mai di propria iniziativa operazioni sui database `dev`/`test`, sui server o sul deploy (query, migrazioni, modifiche dati, restart). Quando un task ne richiede una, o quando l'utente deve verificare qualcosa a mano (prova nell'app, test su dispositivo, rilascio):

1. Nel messaggio di fine task l'agente inserisce un blocco ben visibile, **separato dal riepilogo**:

   > ### ⚠️ AZIONE RICHIESTA
   > **Dove:** DB `dev` e `test` / server / app web / Android
   > **Quando:** prima del merge / dopo il merge / prima del deploy
   > **Cosa:** comandi o query pronti da copiare (solo lettura salvo diversa indicazione esplicita)
   > **Risultato atteso:** cosa deve uscire e cosa comunicare all'agente

2. Se non serve nessuna azione, l'agente lo scrive esplicitamente: **"Nessuna azione richiesta su DB o server."**
3. Ogni query che modifica dati o schema è marcata **MODIFICA** e preceduta da un backup consigliato (`pg_dump`).
4. L'azione viene annotata anche nella colonna "Note" del [Registro avanzamento](#registro-avanzamento) con il prefisso `AZIONE UTENTE:` e il suo stato (`in attesa` / `fatto: <esito>`), così chi riprende il lavoro sa se è stata eseguita.
5. Le migrazioni Alembic introdotte da un task vengono applicate ai server dalla pipeline Woodpecker (`alembic upgrade head` nello step `migrate`): l'agente lo ricorda nel blocco azione, indicando eventuali pre-check da fare prima del deploy.

### Casi particolari

- Un task già risolto, non più valido o che richiede una decisione dell'utente → nel branch del task segnalo `[!]` con una nota nel registro, committa, avvisa l'utente e attendi come per un task completato.
- Test che falliscono e che non riesci a far passare → non segnare `[x]`; committa il lavoro parziale con una nota nel registro (`[~]`) e chiedi all'utente.
- L'utente può raggruppare più task in un branch solo se lo chiede esplicitamente.

Legenda: `[ ]` da fare · `[~]` in corso · `[x]` fatto · `[!]` bloccato / richiede decisione

---

## Contesto

### Stack reale (la documentazione esistente è obsoleta e parla di MongoDB: ignorarla)

| Area | Tecnologia |
|---|---|
| Backend | Python 3.12, FastAPI 0.110, SQLAlchemy 2 async + asyncpg, Alembic, APScheduler |
| DB | PostgreSQL (molte relazioni salvate come colonne JSONB) |
| Frontend | React 19, CRA + craco, Tailwind, shadcn/ui, axios |
| Mobile | Capacitor 8 (Android), Google Sign-In nativo |
| Integrazioni | BoardGameGeek XML API2, Google OAuth + Calendar, Resend (email), feed ICS |
| CI/CD | Drone (`.drone.yml`), systemd sul server, script in `cicd/` |

### Struttura backend

```
backend/
  server.py                     # app FastAPI, router, CORS, lifespan scheduler
  app/config.py                 # variabili d'ambiente
  app/db.py                     # engine + get_db_session() (una sessione per chiamata repo)
  app/dependencies.py           # factory dei repository
  app/api/*_router.py           # endpoint (contengono anche logica di dominio)
  app/helpers/                  # auth, dedup giochi, google calendar, crypto
  app/services/                 # email, deadline_scheduler
  app/models/                   # DTO API (Pydantic)
  app/orm_models/               # tabelle SQLAlchemy
  app/repositories/abstractions # interfacce repository
  app/repositories/models       # DTO livello DB
  app/repositories/postgresqldb # implementazioni Postgres
  alembic/versions/             # migrazioni
```

### Comandi

```bash
# Backend (da backend/)
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn server:app --reload --port 8001

# Test (da backend/) — dopo F2-01
pip install -r requirements-dev.txt
pytest                      # usa un PostgreSQL 16 incorporato (pgserver), nessun setup
TEST_DATABASE_URL=postgresql://user:pass@host/qualcosa_test pytest   # oppure un DB esistente (nome deve finire in _test)

# Frontend (da frontend/)
yarn install
yarn start
yarn build
```

Variabili minime backend per sviluppo: `DATABASE_URL_APP`, `JWT_SECRET`, `CORS_ORIGINS`, `ENVIRONMENT=development`, `APP_URL`, `API_URL`.
Frontend: `REACT_APP_BACKEND_URL`, `REACT_APP_ENABLE_REGISTRATION`.
I file `.env` **non vanno letti né committati** (`.claude/settings.json` ne nega la lettura).

---

## Ordine di esecuzione

1. **F2-01, F2-02** — infrastruttura test minima (serve per i test di regressione di F1)
2. **F1-16**, poi **F1-01 → F1-08**, **F1-17**, **F1-09 → F1-15** — hotfix sicurezza e bug, ognuno con test (F1-16 per primo: blocca la factory `make_session` usata dai test successivi)
3. **F2-03 → F2-06** — completamento rete di sicurezza e CI
4. **F3 (D0 → D5)** — documentazione (può procedere in parallelo da F1 in poi)
5. **F4-01** — una transazione per richiesta
6. **F8** — pipeline e deploy (decisione utente 2026-11-25: prima del resto dei refactor, così ogni deploy successivo è più sicuro). Ordine interno: F8-01 → F8-09, poi F8-16 (note di rilascio, richiesta utente 2026-11-26), poi F8-10 → F8-14; F8-15 solo quando servirà la produzione
7. **F9** — migrazione a Woodpecker CI (dopo F8, che rende gli script portabili)
8. **F4** (da F4-02) — refactor backend
9. **F5** — refactor frontend
10. **F6** — evoluzioni: richiedono decisione dell'utente prima di iniziare
11. **F7** — logging strutturato + Seq (F7-01…F7-04 non richiedono Seq, che resta opzionale)

**Ordine in vigore dal 2026-11-29** (sostituisce i punti sopra, che restano come storia; F1, F2, F3, F7 e F4-01 sono chiusi, la produzione è su Woodpecker e CT 170):

1. ~~**F9-06** — primo rilascio da `main`~~ (fatto il 2026-11-29: v1.4.0).
2. ~~**F9-05**~~ — dismissione di Drone e della VM 104: parte del repository fatta il 2026-11-29; quella dell'utente quando vuole.
3. **F4-02, F5-12, F5-13** — bug che toccano gli utenti (lock sulle mutazioni JSONB, inviti persi, colore di gruppo).
4. **F8** rimasti, in quest'ordine: F8-09 (residui), F8-07 (dopo Q12), F8-13, ~~F8-11~~ (fatto; cache annullata), ~~F8-06~~ (annullato), ~~F8-16~~ (fatto), ~~F8-14~~ (annullato).
5. **F9-07** — ambiente testing, quando l'utente crea il CT.
6. **F4** (resto), poi **F5**, nell'ordine delle sezioni. F4-11 (rate limit) dopo F8-13.
7. **F6** — evoluzioni, solo dopo una decisione dell'utente. F6-06 (cancellazione account) è già richiesto: si fa dopo F4-02, che introduce i lock sui JSONB che userà.

**Aggiornamento 2026-11-26 (decisione utente):** l'utente passa da Drone a Woodpecker e sposta l'applicazione in un container LXC dedicato, con nginx davanti e il tunnel Cloudflare. Il resto di F8 (F8-05 → F8-15) e F9 sono **sospesi** finché la nuova architettura non è definita: poi si riscrivono insieme, includendo il controllo della versione di Node sul server (oggi Node 18, fuori supporto; la CI usa Node 22). Nel frattempo si procede con **F7**: F7-04 per primo, poi F7-01 → F7-03, F7-06. Seq è già attivo su `192.168.1.169`, con un'API key `Ingest` creata dall'utente.

**Decisioni utente 2026-11-26 (ambienti, da applicare nella riscrittura di F8/F9):**
- Regola dei nomi in [`docs/ENVIRONMENTS.md`](../ENVIRONMENTS.md): development `-dev`, testing `-test`, production senza desinenza. L'ambiente dell'utente `boardgame` (finora "testing") **è la produzione**; l'ambiente testing non esiste ancora e avrà un container e una pipeline suoi, visibile solo in LAN.
- Produzione in un container LXC nuovo: Ubuntu 24.04 (Python 3.12 di sistema), **nginx** come web server per il frontend (niente Node né `serve` sul server) e davanti al backend, tunnel Cloudflare.
- La versione di Node e npm la decide la pipeline: **Node 24** nelle immagini CI (non la 22, in manutenzione fino ad aprile 2027). Node 26 dopo F6-02.
- APK di produzione `com.boardgame.hub` (nuovo client OAuth Android, `assetlinks.json`, gli utenti reinstallano l'app).
- `ENVIRONMENT=production` e `REACT_APP_ENV=production` per la produzione.
- Branch: produzione da `main`, testing da `development`, avvio manuale con variabili per pubblicare altri branch (Q15).
- `boardgame_hub_testing` diventa il DB del testing; la produzione avrà un DB nuovo senza desinenza (Q16). Tutto ciò che si chiama `coll` diventa `test` e l'ambiente coll diventa il testing (Q17).
- Il nuovo DB di produzione parte vuoto (Q18); `TOKEN_ENCRYPTION_KEY_COLL` si rinomina tenendo il valore.
- **Fatto dall'utente il 2026-11-26:** DB di produzione `boardgame_hub` su `192.168.1.106` (vuoto, ruoli `boardgame_hub_migrations` e `boardgame_hub_app`, `ALTER DEFAULT PRIVILEGES FOR ROLE`); ruoli di sviluppo rinominati con `_dev`; produzione su CT 170 (`192.168.1.170`), Woodpecker su CT 105 (risponde a Q13). Password nel password manager dell'utente, da inserire come segreti Woodpecker.
- **Da includere nella riscrittura di F8/F9:** lo step delle migrazioni di Woodpecker riceve anche `DATABASE_URL_APP` (serve alla migrazione `20260418_add_oauth_tokens_table`) e, dopo `alembic upgrade head`, esegue `docs/database/check_app_privileges.sql` facendo fallire il build se una query restituisce righe. Procedura in `docs/database/README.md`.

---

## F1 — Hotfix sicurezza e bug

Ogni task: fix + test di regressione in `backend/tests/` (o nota di verifica manuale per il frontend).

### Critici (backend)

- [x] **F1-16 — Inserimento giochi fallisce su DB creato dalle migrazioni** *(scoperto in F2-01)*
  - **Fatto:** `on_conflict_do_nothing(index_elements=[bgg_id], index_where=bgg_id IS NOT NULL)`; `create()` ora restituisce l'id effettivamente salvato (in caso di conflitto quello della riga esistente) — prima `_upsert_game` restituiva un UUID mai inserito, che finiva nella libreria. Chiamanti aggiornati (`bgg_router._upsert_game`, `boardgames_router.create_boardgame`). Indice parziale dichiarato anche nell'ORM (`BoardGameTable.__table_args__`) per allineare Alembic autogenerate. Test in `tests/test_boardgames.py`; `xfail` rimosso.
  - **Verificato sui server (2026-11-22):** gli schemi dei DB `dev` e `test` (PostgreSQL 15.20, entrambi alla revisione `f7a8b9c0d1e2`) sono identici tra loro e identici allo schema prodotto da `alembic upgrade head` → nessun drift. L'indice `boardgames_bgg_id_unique` è parziale anche sui server, quindi **il bug era attivo in ambiente**: dal commit `6143bc3` (2026-04-13) ogni creazione manuale di gioco e ogni import BGG falliva con 500. Priorità di rilascio alta.
  - File: `backend/app/repositories/postgresqldb/postgres_boardgames_repository.py` (~r. 90), migrazione `20260413_add_unique_index_bgg_id_boardgames.py`
  - Problema: `on_conflict_do_nothing(index_elements=["bgg_id"])` senza predicato; la migrazione crea un indice unico **parziale** (`WHERE bgg_id IS NOT NULL`), quindi Postgres risponde "no unique or exclusion constraint matching the ON CONFLICT specification" su **ogni** insert (manuale e import BGG).
  - Da verificare con l'utente: in produzione creazione manuale / import BGG funzionano? Se sì, il DB di produzione ha un vincolo diverso da quello delle migrazioni (schema drift da documentare).
  - Fix: aggiungere `index_where=BoardGameTable.bgg_id.isnot(None)` (compatibile anche con un indice non parziale); per i giochi manuali (`bgg_id=None`) l'ON CONFLICT non serve.
  - Test: rimuovere `xfail` da `tests/test_fixtures.py::test_make_session_invites_group_members`; aggiungere test creazione manuale gioco + doppio insert stesso `bgg_id` → nessun duplicato.

- [x] **F1-01 — `remove_member` rimuove l'admin invece del target**
  - **Fatto:** path param `uuid.UUID` (id non validi → 422), rimozione del membro indicato, 404 se il target non è membro, 400 su auto-rimozione (l'admin esce con `/leave`). Frontend già corretto (`PlayGroupDetailPage.js` passa l'id del target). Test in `tests/test_playgroups.py` (5 su 6 falliscono senza il fix).
  - File: `backend/app/api/playgroups_router.py` (~r. 207-231)
  - Problema: chiama `remove_playgroups_member(playgroup_id, current_user_id)`; il guard `user_id == current_user_id` confronta `str` con `UUID` e non scatta mai.
  - Fix: tipizzare `group_id`/`user_id` come `uuid.UUID` nel path, passare `user_id`, verificare che il target sia membro (404 altrimenti), mantenere il divieto di auto-rimozione.
  - Test: admin rimuove membro → il membro sparisce, l'admin resta; admin rimuove sé stesso → 400.

- [x] **F1-02 — `invite-response` permette di entrare in qualunque gruppo**
  - **Fatto:** nuovi metodi repository `get_by_id(notification_id, user_id)` e `record_invite_response(...)` (UPDATE condizionale atomico: imposta `data.invite_response` = `accepted`/`declined` e `read=true` solo se non già risposto). Il router richiede una notifica `GROUP_INVITE` dell'utente per quel gruppo (404 altrimenti), 409 se già risposta; notifica solo l'admin che ha invitato (fallback: tutti gli admin se l'invitante non è più membro). `group_id` e `notification_id` tipizzati UUID (422 se malformati). Campo `invite_response` esposto anche in `NotificationResponse.data`. Nessuna migrazione: è una chiave nel JSONB `notifications.data`.
  - Scelta: **non** si usa `read` come "invito consumato", perché "segna tutte come lette" lo renderebbe inaccettabile (vedi F5-12).
  - Test: 8 nuovi in `tests/test_playgroups.py` (7 falliscono senza il fix).
  - File: `backend/app/api/playgroups_router.py` (~r. 410-477), repository notifiche
  - Problema: nessuna verifica che esista un invito per l'utente; un ex membro può rientrare con `accepted=true`.
  - Fix: aggiungere `get_by_id(notification_id, user_id)` al repository notifiche (abstraction + postgres); richiedere che la notifica sia dell'utente, di tipo `GROUP_INVITE`, con `data.group_id == group_id` e non già letta. Altrimenti 403/404. Notificare solo `data.invited_by_user_id` (non tutti gli admin), eliminando il commento lungo obsoleto.
  - Test: utente senza invito → 403 e non diventa membro; con invito valido → membro; riuso della stessa notifica → rifiutato.

- [x] **F1-03 — Voti: nessun controllo partecipante, voti duplicati, opzioni non validate**
  - **Fatto:** helper `_require_accepted_participant` (403 per estranei, `pending` e `declined` — coerente con `canVote` del frontend, quindi Q1 chiusa), `_validated_option_ids` (dedup + 400 su id sconosciuti), `_validated_game_votes` (espansioni solo per opzioni votate e offerte dall'opzione, dedup). Repository: le coppie `remove_*_vote`/`add_*_vote` (una transazione per opzione) sostituite da `replace_session_date_votes` / `replace_session_game_votes`, una sola transazione con `SELECT ... FOR UPDATE` sulla sessione. Lista vuota = ritiro dei propri voti.
  - Test: `tests/test_gamesession_votes.py` (12; 9 falliscono sul codice precedente, 3 verificano comportamenti preservati inclusa la chiusura).
  - File: `backend/app/api/gamesessions_router.py` `vote_date` / `vote_game` (~r. 596-687)
  - Fix: richiedere partecipante con stato `ACCEPTED` (decidere se `PENDING` vota implicitamente accettando: **default = 403 se non ACCEPTED**); deduplicare `option_ids`; 400 se un id non appartiene al poll; validare che le chiavi di `expansion_votes` siano opzioni votate.
  - Test: non partecipante → 403; `[A, A, A]` → un solo voto; opzione inesistente → 400 (non 500).

- [x] **F1-04 — `GET /users/{id}` espone email e `calendar_token` di chiunque**
  - **Fatto:** `PublicUserResponse` (id, nickname, avatar_url, preferred_color: gli unici campi usati dal frontend); visibile solo se caller e target condividono almeno un gruppo (`PlaygroupRepository.users_share_a_group`, una query con doppio `@>`), sé stessi inclusi; 404 indistinguibile per utenti estranei o inesistenti; `user_id` UUID (422). `/auth/me` invariato.
  - Effetto collaterale accettato: partecipanti di una sessione che hanno lasciato il gruppo appaiono come "Unknown" (fallback già presente nel frontend) → risolto strutturalmente da F4-08.
  - Test: `tests/test_users.py` (7; 6 falliscono sul codice precedente).
  - Rotazione dei `calendar_token` esistenti valutata e non eseguita (decisione utente: app chiusa, rischio trascurabile).
  - File: `backend/app/api/users_router.py` (~r. 100-111), `backend/app/models/user.py`
  - Fix: creare `PublicUserResponse` (id, nickname, avatar_url, preferred_color); usarlo in questo endpoint; restituire dati solo se l'utente richiedente condivide almeno un gruppo con il target (altrimenti 404). `path user_id: uuid.UUID`.
  - Frontend: verificare che `CreateSessionPage`, `GameSessionDetailPage`, `PlayGroupDetailPage` usino solo i campi pubblici.
  - Test: risposta senza `email`/`calendar_token`; utente estraneo → 404.

- [x] **F1-05 — Notifiche di cancellazione inviate a chi cancella**
  - **Fatto:** il ciclo manuale è sostituito da `_notify_session_participants(..., exclude_user_id=canceller)`: destinatari = partecipanti non `declined` escluso chi cancella; `data.group_id` valorizzato; messaggio con il nome del gruppo; rimosso codice commentato. Test: `tests/test_gamesession_cancel.py` (3; tutti falliscono sul codice precedente).
  - File: `backend/app/api/gamesessions_router.py` `cancel_session` (~r. 721-742)
  - Fix: `user_id=p.user_id`, `group_id=session.play_group_id`, escludere i `DECLINED`; meglio riusare `_notify_session_participants(..., exclude_user_id=current_user.id)`. Rimuovere il codice commentato.
  - Test: 3 partecipanti, uno cancella → gli altri 2 ricevono la notifica.

- [x] **F1-06 — `PATCH /notifications/{id}/read` restituisce sempre 500**
  - **Fatto:** il repository restituisce `bool` (`UPDATE ... RETURNING id`), il router risponde 404 se `False`; `notification_id` UUID (422). Idempotente (una notifica già letta → 200). Test: `tests/test_notifications.py` (6; 5 falliscono sul codice precedente, `read-all` già funzionante e coperto).
  - File: `backend/app/api/notifications_router.py` (~r. 52), `postgres_notifications_repository.py` `mark_notification_read`
  - Fix: il repository restituisce `bool` (`result.rowcount > 0`); aggiornare l'abstraction; router 404 se `False`. `notification_id: uuid.UUID`.
  - Test: notifica propria → 200 e `read=True`; notifica altrui → 404.

- [x] **F1-07 — Toggle visibilità libreria usa `game_id` come `user_id`**
  - **Fatto:** router usa `current_user.id`, `game_id` UUID (422), 404 se il gioco non è nella libreria (repository `set_visibility` → `bool`, con row lock). `GET /library` ora espone `is_visible` per ogni gioco (`LibraryGameResponse`, campo additivo) così la UI potrà mostrarlo. Endpoint mantenuto (Q2: collegarlo alla UI in F5-14). Test: `tests/test_library.py` (6; tutti falliscono sul codice precedente), incluso l'effetto su `available-games`.
  - File: `backend/app/api/library_router.py` (~r. 301)
  - Fix: `current_user_id = current_user.id`.
  - Test: toggle → `is_visible` cambia per l'utente corrente.
  - Nota: il frontend oggi non chiama questo endpoint; segnalarlo nel registro (feature da collegare o endpoint da rimuovere → decisione utente).

- [x] **F1-08 — `available-games`: nessun controllo membership, forma risposta incoerente**
  - **Fatto:** 403 per i non membri; risposta sempre `AvailableGamesResponse {group_size, games}` (anche vuota) con modelli tipizzati `AvailableGameResponse` / `GameOwnerResponse` in `app/models/boardgame.py`. Il crash del frontend su gruppo senza giochi è risolto lato backend (il fallback `?? []` di F1-15 resta come difesa). N+1 sugli utenti rimandato a F4-08. Test: `tests/test_available_games.py` (5; i 2 di regressione falliscono sul codice precedente).
  - File: `backend/app/api/gamesessions_router.py` (~r. 938-1015)
  - Fix: 403 se l'utente non è membro; restituire sempre `{"group_size": n, "games": []}`; definire un response model.
  - Test: non membro → 403; gruppo senza giochi → `games == []`.

### Medi (backend)

- [x] **F1-09 — Email case-sensitive (account duplicati Google vs password)**
  - **Fatto:** `helper_service.normalize_email` (strip + lower) applicato in `UserCreate` (validator), `PostgresUserRepository` (`create`, `get_by_email`, `set_email_verified` con `func.lower`) e `PostgresEmailVerificationRepository.save_token`; login, direct-invite e Google passano da `get_by_email`. ORM: `Index("ix_users_email_lower", lower(email), unique=True)` al posto di `unique=True`.
  - **Migrazione `0a1b2c3d4e5f` (`20261122_case_insensitive_email.py`):** si rifiuta di girare (senza modificare nulla, solo user id nel messaggio, niente email nei log) se esistono email duplicate case-insensitive; poi lowercase di `users.email` e `email_verification_tokens.email` (token duplicati: tiene quello che scade dopo), sostituisce `users_email_key` con indice unico su `lower(email)`. Downgrade ripristina il constraint (le email restano minuscole). Verificati upgrade, `alembic check` (pulito per users.email) e round-trip downgrade/upgrade.
  - Test: `tests/test_email_case.py` (4; tutti falliscono sul codice precedente), `tests/test_migration_email_case.py` (2: migrazione reale su DB di test, incluso il rifiuto sui duplicati). Fixture `make_user` ora normalizza l'email.
  - Nota: `save_token` sovrascriveva già il token esistente per la stessa email → la nota per F1-12 sotto "Schema database" è già soddisfatta.
  - File: `auth_router.py` (register/login), `postgres_user_repository.get_by_email`, `google_auth_router.py`
  - Fix: normalizzare `email.strip().lower()` in scrittura e lettura; lookup con `func.lower(UserTable.email)`. Migrazione Alembic: lowercase delle email esistenti (verificare prima collisioni con una query; se ci sono → `[!]` e chiedere all'utente) + indice unico su `lower(email)`.
  - Test: registra `Mario@X.com`, login con `mario@x.com` ok; registrazione `MARIO@x.com` → 400.

- [x] **F1-10 — Merge metadati giochi perde la nuova fonte**
  - **Fatto:** `merge_game_metadata` assegna una nuova lista (`altre fonti + nuova`): il campo risulta in `model_fields_set` e viene salvato; nessuna mutazione dell'oggetto `existing_game` in input. Nessuna riparazione dati necessaria: le fonti sono informative (`/boardgames/{id}/sources`) e il prossimo import/inserimento le aggiunge. Test: `tests/test_game_metadata_merge.py` (4; 3 falliscono sul codice precedente, 1 di non regressione).
  - File: `backend/app/helpers/helper_game_service.py` `merge_game_metadata` (~r. 69-87)
  - Problema: `update.metadata_sources.append(...)` non entra in `model_fields_set`, quindi il repository lo ignora; inoltre, se salvato, sostituirebbe la lista con la sola nuova fonte.
  - Fix: `update.metadata_sources = [*existing_sources, new_metadata]` (assegnazione esplicita).
  - Test unitario: gioco con fonte MANUAL + merge BGG → entrambe le fonti presenti.

- [x] **F1-11 — Deduplica giochi per nome unisce giochi diversi e non scala**
  - **Fatto:** nuove regole in `find_matching_game` — stesso `bgg_id` = stesso gioco; con `bgg_id` il match per nome considera solo giochi **senza** `bgg_id` (manuali); anni noti e diversi → giochi diversi; più candidati → nessun merge (nome ambiguo). Il confronto copre **tutto** il catalogo tramite `BoardgamesRepository.list_name_entries()` (proiezione leggera id/nome/bgg_id/anno, nessun limite) invece di `get_all(1000)`. Chiamanti passano `year_released`; `boardgames_repo` ora keyword-only.
  - Scelta: `normalize_game_name` invariata (serve a far combaciare "Carcassonne" manuale con "Carcassonne 2nd Edition"); le edizioni con bgg_id diversi restano protette dalla regola 2.
  - Limite noto: costo O(N) per ogni gioco importato (una query leggera) → indice in F4-05.
  - Test: `tests/test_game_dedup.py` (7; 6 falliscono sul codice precedente), incluso catalogo da 1001 giochi.
  - File: `helper_game_service.find_matching_game`, repository boardgames
  - Fix: se `bgg_id` è fornito e non trovato, fare match per nome **solo** con giochi senza `bgg_id`; sostituire `get_all(1000)` + loop Python con una query mirata (prima: filtro `ilike` sul nome grezzo + confronto normalizzato sui candidati; in F4-05 colonna `normalized_name` indicizzata).
  - Test: due giochi "Dune" con `bgg_id` diversi → due record distinti.

- [x] **F1-12 — Registrazione non atomica / email non inviata**
  - **Fatto:** helper `_send_verification_email` (nuovo token che sostituisce il precedente via `save_token`, invio in `try/except` con `logger.exception`, mai propagato). Registrazione: 200 anche se l'email fallisce; email già registrata ma non verificata → 400 che invita al resend. Nuovo `POST /api/auth/resend-verification {email}`: risposta **sempre identica** (account inesistente, già verificato, in cooldown), nuovo token solo per account non verificati, cooldown in-process 60 s per email (`RESEND_COOLDOWN_SECONDS`; limiter condiviso in F4-11), email normalizzata.
  - Non incluso (rimandato): rendere la creazione utente + libreria atomica → F4-01 (Unit of Work); invio email asincrono → F4-07; UI del resend → F5-16.
  - Test: `tests/test_resend_verification.py` (8; tutti falliscono/errano sul codice precedente). Fixture autouse in `conftest.py` azzera il cooldown tra i test.
  - File: `backend/app/api/auth_router.py` `register`
  - Fix: invio email in `try/except` con log; nuovo endpoint `POST /auth/resend-verification` (risposta sempre generica, rate limit base); se l'email esiste ma non è verificata, la registrazione restituisce un messaggio che invita al resend.
  - Test: errore del servizio email mockato → 200 e token salvato; resend genera un nuovo token.

- [x] **F1-13 — HTML non escapato nelle email**
  - **Fatto:** in `email_services.py` helper `_e` (`html.escape`, anche le virgolette) su nickname, nome gruppo e URL di verifica in tutte e tre le email; `_subject` rimuove CR/LF dagli oggetti (evita header aggiuntivi). Validazione nickname in registrazione (`helper_service.is_valid_nickname`: 3-30 caratteri, lettere di qualsiasi alfabeto, cifre, `_ . -`, niente `@` né spazi; trim) → 400 con messaggio leggibile (non 422: il frontend mostra `detail` come stringa). Nome gruppo su create/rename: trim, 1-60 caratteri, niente caratteri di controllo → 400.
  - Non retroattivo: nickname/gruppi esistenti non vengono toccati (sono comunque escapati nelle email). I nickname generati dal login Google non passano da questa validazione → allineare in F4-10.
  - Test: `tests/test_input_safety.py` (22; 17 falliscono sul codice precedente, 5 verificano nickname validi ancora accettati).
  - File: `backend/app/services/email_services.py`, `backend/app/templates/emails/welcome.py`
  - Fix: `html.escape()` su nickname, group_name, invited_by; anche nel subject rimuovere i newline. Valutare validazione del nickname (charset e lunghezza 3-30) in `UserCreate`.
  - Test unitario: nickname `<a href=x>` → escapato.

- [x] **F1-14 — Hardening configurazione e auth**
  - **Fatto:**
    - `config.py`: `JWT_SECRET` senza default; vuoto o segnaposto (`...`, `changeme`, `secret`) → `RuntimeError` all'avvio se `ENVIRONMENT != development`; in development fallback a un segreto locale.
    - Login: `401 "Invalid credentials"` identico per utente inesistente e password errata, con verifica bcrypt contro un hash fittizio per uniformare i tempi; `403 "Email not verified..."` solo con password corretta (scelta del piano).
    - UUID tipizzati in tutti i path param rimasti (`boardgames`, `library` add/remove, `gamesessions` get/respond/cancel, `playgroups` invitations/direct-invite) e nei campi del body di creazione sessione (`game_options[].boardgame_id`, `expansion_ids`, `fixed_expansion_ids`, `invited_user_ids`) → 422 invece di 500. Rotta `check-duplicate/{name}` spostata prima di `/{game_id}/...`.
    - `promote_member`: 404 se il target non è membro. `respond`: 409 su sessioni `closed`/`cancelled`, 400 su `pending`.
  - Test: `tests/test_auth_hardening.py` (19; 16 falliscono sul codice precedente); `test_auth.py` aggiornato (login non verificato con password corretta → 403).
  - `config.py`: se `JWT_SECRET` manca o vale `"..."` e `ENVIRONMENT != development` → errore all'avvio.
  - `auth_router.login`: messaggio unico `"Invalid credentials"` per utente inesistente, password errata o email non verificata (per l'email non verificata si può usare un codice distinto solo dopo una password corretta: decidere; **default = 403 "Email not verified" solo se la password è corretta**).
  - Path param: usare `uuid.UUID` ovunque al posto di `str` + `uuid.UUID(...)` (evita i 500): `users`, `library`, `boardgames`, `gamesessions` (`respond`, `cancel`, `get`), `playgroups` (`invitations`, `members`, `direct-invite`, `invite-response`).
  - `promote_member`: 404 se il target non è membro (oggi è un `ValueError` → 500).
  - `respond_to_session`: 409 se la sessione è `CLOSED`/`CANCELLED`; non permettere il ritorno a `pending`.

- [x] **F1-17 — Timestamp di default valutati all'import** *(scoperto in F1-02)*
  - **Fatto:** 6 occorrenze → `Field(default_factory=now_iso)`: `NewBoardGameDb`, `GameSessionCreateDb`, `NewNotificationDb`, `NewPlayGroupDb`, `UserLibraryGameDb.added_at`, `NewUserDb`. Impatto reale solo dove il chiamante non passa il timestamp (notifiche di `direct_invite`); gli altri erano difesi dai chiamanti.
  - **Scoperto e corretto:** `boardgame_repo.py` e `user_libraries_repo.py` importavano `BaseModel`/`Enum`/`ConfigDict` **da `litellm`** (che li ri-esporta) → sostituiti con `pydantic`/`enum` (stessi oggetti, verificato). Ora il backend si importa anche senza `litellm`, `openai`, `huggingface_hub`, `tiktoken`, `tokenizers` (verificato bloccandoli).
  - Test: `tests/test_default_timestamps.py` (4; tutti falliscono sul codice precedente).
  - Problema: `created_at: datetime = now_iso()` nei modelli Pydantic viene calcolato **una volta all'avvio del processo**. Ogni notifica creata senza `created_at` esplicito (es. `direct_invite` in `playgroups_router.py`) ha come data l'avvio del backend → ordine e orari errati nell'UI.
  - File: `app/repositories/models/notification_repo.py` (`NewNotificationDb`), `user_repo.py` (`NewUserDb`), `boardgame_repo.py` (`NewBoardGameDb`); cercare altri casi con `grep -rn "= now_iso()" app/`.
  - Fix: `Field(default_factory=now_iso)`.
  - Test: due notifiche create a distanza di tempo senza `created_at` → timestamp diversi e crescenti.

- [x] **F1-18 — Sessione in cui nessuno ha accettato resta VOTING per sempre** *(scoperto in F2-03; decisione utente Q8: `CANCELLED`)*
  - **Fatto:** in `check_and_close_session`, superato il gate (nessun pending, oppure deadline scaduta con auto-decline) e senza partecipanti `accepted` → `cancel_session`, nessuna notifica. Vale con e senza deadline: prima della deadline scatta quando l'ultimo invitato rifiuta; con il solo creatore che rifiuta mentre altri sono pending la sessione resta `voting`. Calendario: le eventuali voci vengono rimosse dal reconcile già esistente (respond / tick dello scheduler). Summary invariato, come nel cancel manuale.
  - Test: `xfail` rimosso e 3 test aggiunti in `tests/test_gamesession_state_machine.py` (scheduler, read-path, prima della deadline senza deadline impostata, più un test di non regressione sul creatore che rifiuta); 3 falliscono sul codice precedente.
  - Dati esistenti: le sessioni già bloccate in questo stato sui server vengono annullate al primo tick dello scheduler dopo il deploy (se scadute) o alla prossima risposta; vedi query di verifica nel registro.
  - Problema: in `check_and_close_session`, se dopo l'auto-decline non c'è nessun partecipante `accepted` (tutti hanno rifiutato, creatore incluso, o sono scaduti), la funzione esce senza cambiare stato. Dopo la deadline la sessione resta `voting` in UI e `find_expired_voting_sessions` la ripesca a ogni tick dello scheduler (lavoro inutile che cresce nel tempo).
  - Fix proposto (default): stato `CANCELLED` + summary aggiornato, nessuna notifica (non c'è nessuno di non-declined da avvisare) + sync calendario come per le altre transizioni. Alternativa: `CLOSED` senza data/gioco (sconsigliata: il resto del codice assume `final_date`/`final_boardgame_id` valorizzati).
  - Da verificare anche prima della deadline: se tutti rispondono e nessuno accetta, oggi la sessione resta `voting` fino alla deadline (o per sempre se non ne ha una).
  - Test: rimuovere `xfail` da `tests/test_gamesession_state_machine.py::test_expired_session_where_nobody_accepted_leaves_voting` e assertare lo stato scelto.

- [x] **F1-19 — Ex membri agiscono ancora sulle sessioni del gruppo** *(scoperto in F2-04; decisione utente Q9: A+B)*
  - **Fatto (A):** helper `_require_current_member` (403 "Not a member of this group") in `GET /gamesessions/{id}`, `respond`, `vote/date`, `vote/game`; in `cancel` il creatore non admin può annullare solo se ancora membro (il controllo di permesso ora precede il 409 su sessione chiusa). Gli endpoint admin (opzioni dei poll, force-close) controllavano già la membership tramite il ruolo.
  - **Fatto (B):** `withdraw_from_group_sessions` (in `gamesessions_router.py`), chiamata da `remove_member` e `leave` dopo la rimozione: per ogni sessione del gruppo non chiusa/annullata, nuovo metodo repository `withdraw_participant` (una transazione con `FOR UPDATE`: partecipante → `declined`, voti su date e giochi rimossi), poi `check_and_close_session` se `voting` (l'uscita può completare il gate o creare un pareggio) e reconcile del calendario. Sessioni `closed`/`cancelled` invariate (storico).
  - Test: `tests/test_former_member_sessions.py` (9) + `xfail` rimosso da `test_authorization_matrix.py::test_former_member_cannot_act_on_group_sessions` (2); 9 falliscono sul codice precedente, 2 verificano che sessioni chiuse e di altri gruppi non cambino.
  - Problema (originale): dopo `DELETE /playgroups/{id}/members/{user}` o `POST /playgroups/{id}/leave` l'utente restava nei `participants` delle sessioni del gruppo. `GET /gamesessions/` le nascondeva (filtra per membership), ma `GET /gamesessions/{id}`, `respond`, `vote/date`, `vote/game` controllavano solo la partecipazione → un membro rimosso poteva ancora vedere e votare (e un creatore rimosso annullare).

- [x] **F1-20 — Voti di chi rifiuta la sessione dopo aver votato** *(notato in F1-19, confermato dai test)*
  - **Fatto:** `respond` con `declined` usa `withdraw_participant` (F1-19): stato e rimozione dei voti nella stessa transazione. Scelto rispetto al filtro in `_tally_winners` perché i voti spariscono anche dai dati mostrati in UI (conteggi per opzione coerenti col risultato). Chi poi riaccetta deve rivotare; `accepted` → `accepted` mantiene i voti.
  - Test: `tests/test_declined_votes.py` (4; 3 falliscono sul codice precedente, 1 di non regressione).
  - Dati esistenti: i voti già presenti di partecipanti `declined` nelle sessioni aperte restano (nessuna migrazione dati); vedi query facoltativa nel registro.
  - Problema: `respond` con `declined` su una sessione `voting` cambia solo lo stato del partecipante; i suoi voti restano in `date_poll.votes` / `game_poll.votes` e `_tally_winners` li conta (non filtra per stato), quindi chi ha rifiutato decide ancora data e gioco.
  - Fix proposto: riusare `withdraw_participant` (F1-19) quando la risposta è `declined`, oppure filtrare i voti dei non-`accepted` in `_tally_winners` (più robusto: copre anche l'auto-decline alla deadline, dove però i pending non possono aver votato).
  - Test: partecipante vota A, poi rifiuta; gli altri votano B → vince B.
- [x] **F1-21 — Migrazioni bloccate dal controllo di `JWT_SECRET`** *(emerso nel build v1.3.0, 2026-11-25)*
  - Problema: F1-14 faceva fallire `app/config.py` **all'import** senza `JWT_SECRET` fuori da development. `alembic/env.py` importa i modelli ORM, che tramite `game_session_repo` → `helper_service` importano `app.config`; lo step Drone `backend-ci` (`alembic upgrade head`) ha solo le credenziali del DB, quindi ogni deploy del backend falliva prima delle migrazioni. I test non lo vedevano perché impostano sempre `JWT_SECRET`.
  - **Fatto:** il controllo è in `check_required_settings()` (`app/config.py`), chiamata da `server.py` prima di creare l'app: il server continua a non partire senza segreto, Alembic e gli script no. Scelto al posto di passare `JWT_SECRET` allo step delle migrazioni, che non devono dipendere dai segreti dell'applicazione.
  - Test: `tests/test_auth_hardening.py` — `test_migrations_do_not_need_the_jwt_secret` esegue gli import `app.*` di `alembic/env.py` con `ENVIRONMENT=testing` e senza segreto (fallisce sul codice precedente); `test_app_refuses_to_start_without_jwt_secret` ora importa `server`.

### Frontend

- [x] **F1-15 — Bug frontend**
  - **Fatto:**
    - `AuthContext.register`: non legge più `access_token`/`user` (la risposta è solo `{message}`), non tocca localStorage né lo stato utente, rimosso `display_name`; restituisce `response.data`. Prima salvava la stringa `"undefined"` come token: dopo un reload ogni chiamata partiva con `Authorization: Bearer undefined` (→ 401 e logout su `/auth/me`).
    - `available-games`: helper `src/lib/availableGames.js` (`gamesFromAvailableResponse` = `data?.games ?? []`) usato in `CreateSessionPage.js` e `GameSessionDetailPage.js`; `group_size` con fallback `0`.
    - Notifiche lette: la persistenza era già corretta (F1-06, coperta da `tests/test_notifications.py`). **Scoperto nella prova manuale:** nel dropdown di `Layout.js` erano cliccabili solo gli inviti (Accept/Decline) e 4 tipi di notifica di sessione; le altre (es. `group_invite_response`) non navigavano e non venivano mai segnate lette (restavano col badge fino a "Mark all read"). Fix: helper `src/lib/notifications.js` (`notificationTargetPath`, `isPendingGroupInvite`) condiviso con `NotificationsHistoryPage.js`; nel dropdown ogni notifica tranne l'invito in attesa è cliccabile → `PATCH .../read` + navigazione a sessione o gruppo se presente.
  - Test: primi test Jest del frontend, senza nuove dipendenze (`react-dom/client` + `act` di React 19, axios mockato): `src/contexts/AuthContext.test.js` (3, incluso il reload), `src/lib/availableGames.test.js` (6), `src/lib/notifications.test.js` (11). Tutti falliscono sul codice precedente. Comando: `CI=true yarn test --watchAll=false` (da `frontend/`). `yarn build` ok, nessun warning ESLint nei file del progetto.
  - Verifica manuale (utente, frontend + backend locali sul DB `test`): registrazione senza token salvato e login ok; Create Session su gruppo senza giochi → "No games available", nessun crash; invito diretto → accept dal dropdown e lettura della risposta dal dropdown, nessuna ricomparsa dopo polling e reload.
  - `frontend/src/contexts/AuthContext.js` `register` (~r. 89-100): non leggere `access_token`/`user` dalla risposta (contiene solo `{message}`); non toccare localStorage; rimuovere `display_name`.
  - `frontend/src/pages/CreateSessionPage.js` (~r. 200) e `GameSessionDetailPage.js` (~r. 288): `setAvailableGames(response.data.games ?? [])`.
  - `Layout.js` / `NotificationsHistoryPage.js`: dopo F1-06 verificare manualmente che la notifica letta non ricompaia al polling.
  - Verifica: `yarn build` senza errori + prova manuale dei 3 flussi.

---

## F2 — Rete di sicurezza (test e CI)

- [x] **F2-01 — Infrastruttura pytest backend**
  - `backend/pytest.ini` (asyncio auto, un solo event loop per sessione), `backend/requirements-dev.txt` (`pytest-asyncio`, `pgserver`; rimosso `motor-stubs`).
  - `backend/tests/conftest.py`: DB = `TEST_DATABASE_URL` (nome obbligatoriamente `*_test`) oppure PostgreSQL incorporato via `pgserver` (ricreato a ogni run); schema via `alembic upgrade head`; truncate di tutte le tabelle prima di ogni test; env forzato prima degli import (neutralizza il `.env` locale: niente email/BGG/Google reali); scheduler disabilitato; email catturate in `sent_emails`.
  - Factory: `make_user()` (register → verify via email catturata → login, ritorna `ApiUser` con `.headers`), `make_group(admin, *members)` (inviti via codice), `make_boardgame(owner)`, `make_session(creator, group, **overrides)`; helper `extract_verification_token`.
  - Test: `test_smoke.py`, `test_auth.py` (flusso completo register/verify/login, token monouso, nickname case-insensitive, password errata/corta, `/me` senza auth), `test_fixtures.py`.
  - Esito: 9 passed, 1 xfailed (bug F1-16). `tests/__init__.py` spostato in `backend/tests/`.
  - Nota: Docker non disponibile sulla macchina di sviluppo → scelto `pgserver` invece di `testcontainers`.
- [x] **F2-02 — Rimuovere i residui di test Emergent**
  - Eliminati `backend_test.py` (interamente commentato, puntava a un URL preview Emergent), `backend_test_results.json`, `test_result.md`, `test_reports/iteration_1.json`. Nessun riferimento da CI/script; recuperabili dalla history git (ultimo commit che li contiene: `4f940a5`).
- [x] **F2-03 — Test macchina a stati sessioni** (`check_and_close_session`): tutti hanno risposto e votato → CLOSED; pareggio → TIE_BREAK + notifica admin; deadline scaduta → pending auto-declinati; force-close admin; cancel creatore vs admin vs membro.
  - **Fatto:** `tests/test_gamesession_state_machine.py` (25 test + 1 `xfail` strict). Coperti: PROPOSED (data e gioco fissi, già finali); VOTING → CLOSED con entrambi i poll, notifiche `session_closed` ai non-declined, attesa dei pending e dei voti mancanti, chiusura scatenata dall'ultima risposta; TIE_BREAK con notifica solo agli admin e voti rifiutati (400); deadline via read-path (pending → declined, astensioni ignorate) e via tick dello scheduler (`reconcile_expired_sessions` chiamato direttamente), scadenza senza voti → TIE_BREAK; force-close (da TIE_BREAK e da VOTING, 403 membro, 400 scelte mancanti o di un altro poll, 409 su CLOSED, admin non notificato); cancel (creatore, admin su sessione altrui, 403 membro, 409 creatore su CLOSED mentre l'admin può, 409 doppio cancel).
  - Helper `_expire_deadline`: sposta la deadline nel passato con un UPDATE diretto sul DB di test (l'API accetta deadline passate solo alla creazione).
  - Verifica dei test (task di soli test, nessun codice da far fallire): tre mutazioni di `check_and_close_session` (niente attesa dei pending / pareggio ignorato / niente auto-decline) fanno fallire 3-4 test ciascuna.
  - **Scoperto:** bug F1-18 (sessione in cui nessuno ha accettato), documentato con il test `xfail`.
- [x] **F2-04 — Test autorizzazioni**: tabella endpoint × ruolo (estraneo, membro, admin) per playgroups e gamesessions.
  - **Fatto:** `tests/test_authorization_matrix.py`. Matrice parametrizzata 21 endpoint × 3 ruoli (63 casi, mondo nuovo per ogni caso: admin creatore, membro partecipante accettato, secondo membro pending, estraneo): lettura/rinomina/inviti/rimozione/promozione/direct-invite/colore/leave/delete gruppo, available-games, creazione sessione, get/respond/voti, gestione opzioni dei poll, force-close, cancel. Più: le chiamate negate non modificano gruppo né sessione; l'estraneo non vede gruppo e sessioni negli elenchi; un membro del gruppo non invitato alla sessione non la vede né vota.
  - Verifica dei test: rimuovendo il controllo admin sulle opzioni dei poll falliscono 8 casi; rimuovendo il controllo membership su `GET /playgroups/{id}` fallisce il caso estraneo.
  - **Scoperto:** F1-19 (ex membri agiscono ancora sulle sessioni del gruppo), documentato con 2 test `xfail` strict.
  - Nota: la suite ora impiega ~5 min (232 test, bcrypt in ogni `make_user`) → F2-07 diventa prioritario.
- [x] **F2-07 — Velocità suite** — **Fatto:** in `tests/conftest.py`, prima di qualsiasi import dell'app, `bcrypt.gensalt` forzato a 4 rounds (~1 ms invece di ~270 ms per hash e per verifica; stesso codice, hash bcrypt reali). Vale anche per l'hash fittizio del login (F1-14), calcolato all'import di `auth_router`. Codice applicativo invariato. Guardie in `tests/test_suite_speed.py` (3: hash `$2b$04$`, hash fittizio economico, default di bcrypt ancora 12). Risultato: 250 test in **84 s** (prima ~360 s); i più lenti ora sono i 2 test di migrazione (~5 s l'uno). Il flusso HTTP completo di `make_user` resta invariato (seconda opzione non necessaria). Testo originale: con 62 test la suite impiega ~2 min, dominati da `bcrypt` (`hash_password`/`verify_password`) in ogni `make_user`. Opzioni: fixture session-scoped che monkeypatcha `bcrypt.gensalt` a `rounds=4` nei test; oppure `make_user` che crea l'utente via repository (con hash pre-calcolato) invece del flusso HTTP completo, lasciando il flusso completo solo in `test_auth.py`.
- [x] **F2-05 — Pulizia `requirements.txt`**
  - **Fatto:** nuovo `backend/requirements.in` con le 19 dipendenze dirette di runtime e il motivo di ciascuna (incluse quelle non importate esplicitamente: `uvicorn`, `asyncpg`, `greenlet`, `email-validator` per `EmailStr`, `requests` per `google.auth.transport.requests`). `requirements.txt` rigenerato come lock in un venv pulito con `pip install -r requirements.in -c <vecchio requirements.txt>` → **stesse versioni**, 113 → 43 pacchetti; aggiunto `tzlocal` (dipendenza di APScheduler, prima installata implicitamente), `colorama` limitato a Windows. Istruzioni di rigenerazione nell'intestazione del file.
  - Rimossi (nessun import in `app/`, `server.py`, `alembic/`, nessun uso in `cicd/` e `.drone.yml`): `litellm`, `openai`, `huggingface_hub`, `hf-xet`, `tiktoken`, `tokenizers`, `s5cmd`, `jq` (in Drone è il comando di sistema via apt), `google-api-python-client`, `google-auth-httplib2`, `httplib2`, `fsspec`, `Jinja2`, `aiohttp`, `python-multipart` (nessun `Form`/`UploadFile`), `watchfiles`, `websockets`, `rich`, `typer` e le loro dipendenze. In `requirements-dev.txt` (con versioni fissate): `pytest`, `pytest-asyncio`, `pgserver`, `mypy`, `black`, `flake8`, `isort`; rimosso `pytest[mypy]` (extra inesistente).
  - Verifica (Python 3.11 locale): venv pulito da `requirements-dev.txt` → `pip check` ok, **250 passed**, i pacchetti rimossi non sono importabili; venv con il solo `requirements.txt` → `alembic heads` e avvio uvicorn con `/api/health` ok. Python 3.12 verrà verificato dalla pipeline Drone (immagine `python:3.12.3`).
  - `backend/Dockerfile`: `python:3.11-slim` → `python:3.12-slim` (allineato alla CI, che compila i `.pyc` distribuiti). Il Dockerfile non è usato dalla pipeline attuale (deploy via systemd).
  - Sul server il venv viene riusato (`cicd/backend-cd*.sh`): i pacchetti rimossi restano installati finché il venv non viene ricreato (innocuo).
  - Testo originale:
  - ⚠️ Prima di rimuovere un pacchetto verificare **anche gli import indiretti**: fino a F1-17 `pydantic.BaseModel` veniva importato da `litellm`. Verifica consigliata: importare `server` con `sys.modules[<pkg>] = None` per ogni pacchetto candidato, poi `pytest`.
  - Spostare in dev: `black`, `flake8`, `isort`, `mypy`, `pytest`, `pycodestyle`, `pyflakes`.
  - Rimuovere se non importati (verificare con grep): `litellm`, `openai`, `huggingface_hub`, `hf-xet`, `tiktoken`, `tokenizers`, `s5cmd`, `jq`, `google-api-python-client`, `google-auth-httplib2`, `fsspec`, `Jinja2`, `boto`-like ecc.
  - Verifica: `pip install -r requirements.txt` in venv pulito + `pytest` verde + avvio uvicorn.
  - Allineare Python 3.12 nel `backend/Dockerfile`.
- [x] **F2-06 — CI Drone** — **Fatto** (branch `build/F2-06-drone-checks`: `ci/...` non creabile perché esiste un branch `ci`):
  - Codice: `users.calendar_token` dichiarato nell'ORM come `Index("ix_users_calendar_token", unique=True)` → `alembic check` pulito, verificato da `tests/test_schema_drift.py` (fallisce sul codice precedente); risolti i 5 errori di `mypy app` (narrowing di `Optional`, `InviteResponse` tipizzato, `AvailableGameResponse` costruiti esplicitamente, `[mypy-apscheduler.*] ignore_missing_imports`); `ruff` (sostituisce flake8 in `requirements-dev.txt`, config minima in `backend/ruff.toml` con 2 eccezioni motivate) e rimossi import inutilizzati e `== None`. Rimosso anche l'import di `is_password_pwned` (inutilizzato finché il controllo è commentato: F6-05 dovrà reimportarlo).
  - `.drone.yml` (confermato dall'utente): servizio `postgres-test` (`postgres:15`, credenziali usa-e-getta); nuovo step `backend-checks` (venv in `/tmp`, `ruff check .`, `mypy app`, attesa della porta, `pytest -q` con `TEST_DATABASE_URL`); `backend-ci` ora `depends_on: backend-checks` → se un controllo fallisce niente `alembic upgrade` sul DB testing e niente deploy. `build-react`: `CI=true yarn test --watchAll=false` prima di `yarn build`. Segreti e step di deploy invariati.
  - Verifica locale: suite completa (251) anche con `TEST_DATABASE_URL` verso un PostgreSQL esterno (percorso usato in CI, prima mai esercitato).
  - ESLint frontend non incluso → F2-08 (dove la motivazione "source map" si è rivelata errata).
  - Testo originale: nello step `backend-ci` aggiungere `ruff check`, `mypy app`, `pytest` (Postgres come servizio Drone, oppure `pgserver` incorporato), `alembic check` (rileva drift ORM ↔ migrazioni). Prima risolvere il drift già noto: `users.calendar_token` ha un indice unico `ix_users_calendar_token` nella migrazione ma `unique=True` (constraint) nell'ORM → allineare l'ORM (`Index(..., unique=True)` in `__table_args__`, rimuovere `unique=True` dalla colonna) e verificare che `alembic check` sia pulito. Frontend: `yarn build` già presente; aggiungere `eslint`. Non modificare segreti né step di deploy senza conferma.

---

- [x] **F2-08 — ESLint frontend in CI** *(rimandato da F2-06)*
  - **Causa storica (verificata):** il 22-02-2026 la build in Drone falliva e, dopo quattro commit `ci: frontend.` (npm → yarn, Node 18 → 20), è stata sbloccata con `CI: false` + `DISABLE_ESLINT_PLUGIN: true`. Ricostruita la build del commit `553afce` con `CI=true`: falliva per 6 warning `react-hooks/exhaustive-deps` (`Layout`, `CreateSessionPage`, `GameSessionDetailPage`, `LibraryPage`, `PlayGroupDetailPage`, `PlayGroupsPage`). **Drone imposta `CI=true` in ogni step** e CRA, con `CI=true`, tratta ogni warning ESLint come errore; in locale `CI` non c'è e la build passava. Cambiare Node o yarn non poteva risolvere.
  - **Correzione di F2-06:** i warning delle source map di `capacitor-google-auth` *non* fanno fallire la build: `react-scripts/scripts/build.js` li filtra esplicitamente in CI.
  - **Scoperto:** ESLint durante la build applicava solo le regole degli hook: `craco.config.js` sostituiva la configurazione e `package.json` non ha `eslintConfig` (CRA di base usa solo `eslint-config-react-app/base`). Regole come `no-unused-vars` non giravano.
  - **Fatto:** `craco.config.js` estende `eslint-config-react-app` (risolto dentro `react-scripts`, dove è installato) + `plugin:react-hooks/recommended`; corretti i 15 `no-unused-vars` emersi (import e variabili inutilizzati in `Layout`, `AuthPage`, `CreateSessionPage`, `LibraryPage`; rimossa la funzione mai chiamata `_getGameExpansions`); i nomi usati solo dal dialog "Add Game Manually" disattivato (`Label`, `Plus`, `addDialogOpen`, `adding`, `handleAddManual`) restano con `eslint-disable-next-line` mirati e rimando a Q7. `.drone.yml` (confermato dall'utente): tolti `CI: false` e `DISABLE_ESLINT_PLUGIN: true` da `build-react` → in Drone ogni warning ESLint ferma build, deploy web e APK; `build-apk` invariato (il codice è già controllato da `build-react`, che lo precede).
  - Verifica: `CI=true yarn build` passa; con una variabile inutilizzata o una dipendenza mancante in un `useEffect` fallisce ("Treating warnings as errors"); senza `CI` resta un warning. 20 test Jest verdi. Restano 15 `eslint-disable-next-line react-hooks/exhaustive-deps` nel codice: debito noto, da rivedere con F5-02 (TanStack Query) e le scomposizioni F5-03…F5-05.
  - Scartate: `eslint.config.js` flat con ESLint 9 (duplicherebbe la configurazione già usata dalla build) e attesa di F6-02 (Vite).

---

## F3 — Documentazione

Path di destinazione: `docs/`. Lingua: italiano (coerente con i documenti esistenti). Ogni documento va derivato **dal codice**, non dai documenti vecchi.

- [x] **D0 — Pulizia** — **Fatto:** con `git mv` in `docs/archive/` (intestazione "OBSOLETO" con rimando al documento che li sostituirà; indice in `docs/archive/README.md`): `memory/PRD.md` → `PRD.md`, `design_guidelines.json`, `LINUX_DEPLOYMENT.md`, `WINDOWS_DEPLOYMENT.md`, `PROJECT_STRUCTURE.md`, e in più `docs/README.md` → `DEPLOYMENT_GUIDE_README.md` (MongoDB/Docker Compose, linkava i file archiviati e un `DOCKER_DEPLOYMENT.md` mai esistito). `docs/README.md` ora è un indice dei documenti validi. `ADD_CALENDAR_EVENT_FROM_GET.md` (un solo URL d'esempio "aggiungi evento" di Google Calendar, non usato dal codice) archiviato invece che integrato: `INTEGRATIONS.md` nasce in D3, che lo valuterà. `docs/ENVIRONMENT_VARIABLES.md` resta al suo posto con un avviso "obsoleto" (riscrittura in D1). `frontend/README.md` riscritto dal codice (avvio, variabili `REACT_APP_*` reali, comandi, struttura, deploy). Nessun riferimento ai file spostati fuori da `docs/`.
  - Testo originale:
  - Spostare in `docs/archive/`: `memory/PRD.md`, `design_guidelines.json`, `docs/LINUX_DEPLOYMENT.md`, `docs/WINDOWS_DEPLOYMENT.md`, `docs/PROJECT_STRUCTURE.md` (con un header "OBSOLETO — basato su MongoDB").
  - `docs/ADD_CALENDAR_EVENT_FROM_GET.md` → integrare in INTEGRATIONS.md ed eliminare.
  - `frontend/README.md` (template CRA) → sostituire con un README breve del frontend.
- [x] **D1 — Fondamenta** — **Fatto:** `README.md` in radice (descrizione, funzionalità, stack, avvio rapido, struttura, indice); `docs/ENVIRONMENT_VARIABLES.md` riscritto dal codice (tutte le variabili di `config.py`, `db.py`, `server.py`, `deadline_scheduler.py`, `alembic/env.py`, frontend, test; obbligatorietà, default, effetti di `ENVIRONMENT=development`, variabili scritte da Drone ma mai lette); modelli `backend/env.example` e `frontend/env.example` — **senza punto iniziale** su scelta dell'utente: le regole di permesso dell'agente bloccano `.env*`, e il `.gitignore` (`*.env.*`) li ignorerebbe; `docs/LOCAL_SETUP.md` (PostgreSQL portatile dai binari di `pgserver`, PostgreSQL installato, DB condiviso con le cautele emerse in F1-15, migrazioni, avvio, test, tabella problemi comuni). `docs/database/boardgame_hub.sql`: valida solo la parte `GRANT`, lo schema scritto a mano è superato (documentato).
  - Testo originale:
  - `README.md` (root): descrizione, stack, screenshot opzionali, quick start, indice docs.
  - `docs/ENVIRONMENT_VARIABLES.md` riscritto: tutte le variabili di `backend/app/config.py`, `app/db.py`, `server.py`, `deadline_scheduler.py`, `alembic/env.py` (`DATABASE_URL_MIGRATIONS`), frontend (`grep -r "process.env" frontend/src`, `capacitor.config.js`); per ognuna: obbligatoria/opzionale, default, esempio.
  - `backend/.env.example`, `frontend/.env.example` (senza valori reali).
  - `docs/LOCAL_SETUP.md`: Postgres (usare/spiegare `docs/database/boardgame_hub.sql`), migrazioni, avvio backend e frontend, `ENVIRONMENT=development` (salta la verifica email).
- [x] **D2 — Architettura** — **Fatto:** `docs/ARCHITECTURE.md` (diagramma dei componenti e dei livelli del backend in mermaid, tabella delle cartelle, sessioni DB per chiamata di repository e metodi con `FOR UPDATE`, autenticazione Bearer/cookie, sequenza di una richiesta di voto, lavoro in background: BackgroundTasks, APScheduler, job BGG in memoria, email sincrone; CORS; frontend: route, AuthContext, polling; ambienti e pipeline) e `docs/DATA_MODEL.md` (diagramma ER logico, tutte le tabelle con tipi e indici, schema JSON di ogni colonna JSONB, vincoli `CHECK ... NOT VALID`, enum salvati per nome nel DB vs valori minuscoli nel JSON). Ogni limite noto rimanda al task del piano.
  - Testo originale:
  - `docs/ARCHITECTURE.md`: diagramma dei componenti (mermaid), livelli backend, flusso di una richiesta, struttura frontend, scheduler, gestione delle sessioni DB.
  - `docs/DATA_MODEL.md`: tabelle da `app/orm_models/` e migrazioni; schema JSON delle colonne JSONB (members, invitations, participants, date_poll, game_poll, metadata_sources, player_count); diagramma ER mermaid.
- [x] **D3 — Dominio e integrazioni** — **Fatto:** `docs/GAME_SESSIONS.md` (diagramma degli stati, creazione, risposta, voto, gate di chiusura ed esiti incluse le regole F1-18/F1-19/F1-20, scadenze con scheduler e ripiego in lettura, azioni admin, annullamento, uscita dal gruppo, visibilità, tabella notifiche); `docs/AUTH.md` (JWT Bearer/cookie, email e password con verifica e reinvio, Google web con state JWT + nonce + PKCE, Google Android, riautorizzazione calendario, frontend, limiti noti); `docs/INTEGRATIONS.md` (BGG: endpoint, retry 202, blocchi da 20, deduplica, job in memoria; Google Calendar: calendario dedicato, eventi, errori e riautorizzazione; feed ICS; le tre email Resend; il link "aggiungi evento" archiviato in D0, oggi non usato); `docs/API.md` (indice dei 60 endpoint con chi può chiamarli, rimando a `/docs`). Discrepanza segnalata: il docstring di `google_auth_router.py` dice `SameSite=Lax`, il codice usa `None` fuori da development.
  - Testo originale:
  - `docs/GAME_SESSIONS.md`: stati (PROPOSED, VOTING, TIE_BREAK, CLOSED, CANCELLED) con diagramma, regole di chiusura, deadline (scheduler + fallback in lettura), tie-break, force-close, permessi, notifiche generate.
  - `docs/AUTH.md`: email/password + verifica, Google web (state JWT, PKCE, cookie, `COOKIE_DOMAIN`, SameSite), Google mobile (id_token + server_auth_code), reauthorize per Calendar, logout.
  - `docs/INTEGRATIONS.md`: BGG (token, endpoint, import asincrono, deduplica), Google Calendar (calendario dedicato, upsert/delete eventi), feed ICS (`/api/calendars/feed.ics?token=`), Resend. Valutare se citare il link "aggiungi evento" via GET (`docs/archive/ADD_CALENDAR_EVENT_FROM_GET.md`, oggi non usato dal codice).
  - `docs/API.md`: indice degli endpoint per router con permessi richiesti; rimando a `/docs` (Swagger).
- [x] **D4 — Operatività** — **Fatto:** `docs/DEPLOYMENT.md` (diagramma, come lanciare il build `custom` su `development`, step di `backend-ci` e `react-cicd`, deploy dei soli `.pyc` con Python 3.12, migrazioni prima del codice, unit systemd create solo se mancano, `.env` scritto sul server, tabella dei segreti Drone per nome, Cloudflare Tunnel con configurazione fuori dal repository (Q4), ambiente "coll" distribuito a mano con `*_testing.sh` su porte 8002/3001, Dockerfile non usati, problemi comuni incluso il token GitHub scaduto); `docs/ANDROID.md` (Capacitor, variabili Gradle, `versionCode`, client OAuth Web vs Android, App Link e `assetlinks.json`, build CI e locale, `build-apk-local.sh` le cui chiavi sono elencate perché il modello `.env.local-build.example` citato dallo script non esiste); `docs/RELEASE.md` (regole di `bump-version.sh`, tag, release GitHub con APK, casi di build fallita). Indici e rimandi aggiornati.
  - Testo originale:
  - `docs/DEPLOYMENT.md`: pipeline Drone reale (step, segreti richiesti per nome, deploy di soli `.pyc`, migrazioni in CI), unit systemd (`cicd/backend-cd.sh`), frontend, nginx se usato (chiedere all'utente).
  - `docs/ANDROID.md`: Capacitor, `REACT_APP_GOOGLE_CLIENT_ID_WEB`, firma, `assetlinks.json`, deep link (`frontend/src/helpers/deepLinks.js`), `scripts/build-apk-local.sh`.
  - `docs/RELEASE.md`: `cicd/bump-version.sh`, tag, release GitHub.
- [x] **D5 — Sviluppo** — **Fatto:** `CONTRIBUTING.md` (branch e merge `--no-ff`, divieto del prefisso `ci/`, Conventional Commits e hook, controlli uguali a Drone, regola del test che fallisce sul codice vecchio, migrazioni, stile backend/frontend, dati sensibili); `CLAUDE.md` (progetto, protocollo del piano in sintesi, comandi, architettura breve con le insidie JSONB/enum, convenzioni, divieto `.env*`); `docs/PRD.md` (obiettivo, utenti, funzionalità attuali dal codice, tabella dei limiti noti con rimando a task e decisioni, backlog da F6/F7). Indici e rimandi aggiornati. **Fase F3 completata.**
  - Testo originale:
  - `CONTRIBUTING.md`: branch (`development` → `main`), Conventional Commits, test, stile.
  - `CLAUDE.md` (root): comandi, architettura sintetica, convenzioni, link a questo piano.
  - `docs/PRD.md` aggiornato: funzionalità reali, limiti noti, backlog (da F6).

---

## F4 — Refactor backend

- [x] **F4-01 — Sessione DB per richiesta (Unit of Work)** — **Fatto:** `get_request_session` in `app/db.py` (commit alla fine, rollback su qualsiasi eccezione, `HTTPException` compresa; in FastAPI 0.110 il commit avviene prima dell'invio della risposta); le funzioni di `app/dependencies.py` passano la sessione ai repository, tutti derivati da `PostgresRepository` (`app/repositories/postgresqldb/base.py`): con sessione fanno solo `flush`, senza sessione committano a ogni chiamata come prima. Task in background (calendario Google) con repository `standalone_*`; scheduler con una transazione per sessione chiusa e chiamate a Google dopo il commit; feed ICS passato alle dipendenze. `FOR UPDATE` con `populate_existing` (altrimenti, con la sessione condivisa, si modificherebbe la copia letta prima: aggiornamento perso). `verify-email` con link scaduto restituisce il 410 invece di sollevarlo, per non annullare la cancellazione del token. Test `tests/test_unit_of_work.py`: registrazione, eliminazione gruppo e ultimo voto annullati per intero se un passo successivo fallisce (falliscono sul codice vecchio), lettura bloccata su riga già in sessione (fallisce senza `populate_existing`), non regressioni. Limite noto: le chiamate esterne dentro la richiesta (email, Google) non si annullano col rollback.
  - Testo originale: dependency FastAPI che apre una `AsyncSession` per richiesta e la passa ai repository (costruttore). Lo scheduler apre la propria. Obiettivo: atomicità dei flussi multi-step (register, delete group + sessions, vote + close).
- [x] **F4-02 — Lock sulle mutazioni JSONB** *(2026-11-29: `FOR UPDATE` + `populate_existing` su tutti i metodi di playgroups, gamesessions e libreria; `tests/test_jsonb_locks.py`)*: `select(...).with_for_update()` nei metodi read-modify-write (playgroups, gamesessions) per evitare lost update concorrenti. (Si risolve strutturalmente con F6-01.)
- [ ] **F4-03 — `GameSessionService`**: estrarre da `gamesessions_router.py` tally, close, tie-break, notifiche e calendar reconcile in `app/services/game_session_service.py`; lo scheduler dipende dal service, non dal router.
- [ ] **F4-04 — CSRF**: per le richieste autenticate via cookie richiedere un header custom (es. `X-Requested-With`) o un double-submit token; valutare `SameSite=Lax` con dominio condiviso.
- [ ] **F4-05 — Deduplica giochi via DB**: colonna `normalized_name` indicizzata (migrazione + backfill con la stessa `normalize_game_name`), lookup SQL al posto della scansione di `list_name_entries()` introdotta in F1-11 (stesse regole di candidatura).
- [ ] **F4-06 — Job import BGG persistiti**: tabella `import_jobs` (o riuso notifiche) al posto di `_import_jobs` in memoria; conservare il riferimento al task. ~~Rimuovere l'endpoint sincrono legacy `POST /bgg/import-collection`~~ **fatto il 2026-11-29** (non usato dal frontend dalla v0.1.0).
- [ ] **F4-07 — Email asincrone**: `await asyncio.to_thread(resend.Emails.send, ...)` o BackgroundTasks.
- [ ] **F4-08 — DTO arricchiti, niente N+1**: nelle risposte di gruppo e sessione includere `nickname`/`avatar`/`color` dei membri (una query `get_by_ids`); stessa ottimizzazione per `available-games` e il feed ICS.
- [ ] **F4-09 — Response model tipizzati** per tutti gli endpoint che restituiscono `dict` (`{"message": ...}`, `{"deleted": n}`, available-games).
- [ ] **F4-10 — Unificare la creazione utente Google** (web + mobile) in una funzione condivisa. Il nickname generato dall'email (oggi: parte locale senza `. _ -`, max 20) deve rispettare `is_valid_nickname` (es. `mario+test` contiene `+`; parti locali di 1-2 caratteri sono troppo corte) e gestire più collisioni di fila.
- [ ] **F4-11 — Rate limit** su login, register, resend-verification e direct-invite (es. `slowapi`).
- [ ] **F4-12 — Scheduler con più worker**: documentare che serve un solo worker, oppure usare un advisory lock Postgres (`pg_try_advisory_lock`) nel tick.
### Schema database *(da revisione dello schema dei server, 2026-11-22)*

Ogni task = una migrazione Alembic + `alembic check` pulito + test. Eseguire prima le query di verifica sui DB `dev`/`test` (sola lettura, a cura dell'utente) e annotare i risultati nel registro.

- [ ] **F4-14 — Foreign key mancanti.** Oggi esiste solo `oauth_tokens.user_id → users`. Aggiungere:
  - `gamesessions.play_group_id → playgroups.id ON DELETE CASCADE` (sostituisce la cascata applicativa a due transazioni in `delete_playgroup`);
  - `gamesessions.created_by → users.id`, `fixed_boardgame_id` / `final_boardgame_id → boardgames.id`;
  - `notifications.user_id → users.id ON DELETE CASCADE`, `user_libraries.user_id → users.id ON DELETE CASCADE`, `playgroups.created_by → users.id`.
  - Pre-check orfani (deve restituire 0 righe prima della migrazione), es.:
    ```sql
    SELECT s.id FROM gamesessions s LEFT JOIN playgroups g ON g.id = s.play_group_id WHERE g.id IS NULL;
    SELECT n.id FROM notifications n LEFT JOIN users u ON u.id = n.user_id WHERE u.id IS NULL;
    SELECT ul.user_id, e->>'boardgame_id' AS game_id
      FROM user_libraries ul CROSS JOIN LATERAL jsonb_array_elements(ul.games) e
      LEFT JOIN boardgames b ON b.id = (e->>'boardgame_id')::uuid WHERE b.id IS NULL;
    ```
- [ ] **F4-15 — Indici GIN sulle colonne JSONB interrogate con `@>`**: `playgroups.members`, `playgroups.invitations`, `gamesessions.participants` (`USING gin (col jsonb_path_ops)`; `CREATE INDEX CONCURRENTLY` in `autocommit_block` come in `20260413`).
- [ ] **F4-16 — Indici sessioni**: `gamesessions(play_group_id)`, `gamesessions(status, deadline)` (query dello scheduler), `notifications(user_id, created_at DESC)` al posto di `ix_notifications_user_id`.
- [ ] **F4-17 — Tipi colonna**: `email_verification_tokens.expires_at` da `varchar` a `timestamptz` (`USING expires_at::timestamptz`; aggiornare ORM, repo e `verify_email`); `users.preferred_group_id` da `text` a `uuid` con FK `→ playgroups.id ON DELETE SET NULL`.
- [ ] **F4-18 — Colonna legacy `gamesessions.date_options`**: scritta da `postgres_gamesessions_repository.create` ma mai letta (si usa `date_poll`). Verificare che sia vuota/ridondante sui server, rimuovere scrittura, ORM e colonna.
- Nota per **F1-12**: `email_verification_tokens.email` è UNIQUE → il resend deve sostituire il token esistente (delete + insert o upsert), non aggiungerne un secondo. *(Verificato in F1-09: `save_token` lo fa già.)*

- [ ] **F4-13 — Pulizie minori**: `ORDER BY` in `find_all` (sessioni per data, notifiche già ok); escape di `%`/`_` negli `ilike`; `NewUserDb.created_at` con `default_factory`; import e codice commentato in `server.py`; default `GOOGLE_REDIRECT_URI` sulla porta 8001; `get_by_invite_code` resiliente a duplicati; `boardgames.genres`/`categories` sono nullable senza default DB (l'ORM scrive `[]`, ma una riga con NULL farebbe fallire `BoardGameDb`): `server_default '{}'` + backfill, oppure validator che converte `None` → `[]`.

---

## F5 — Refactor frontend

- [ ] **F5-01 — Client API unico** (`src/lib/api.js`): un'istanza axios, interceptor che aggiunge il token e, sul 401, esegue il logout e redirige a `/auth`. `AuthContext` espone l'istanza invece di `api()`. Helper unico per i messaggi d'errore: oggi le pagine fanno `toast.error(error.response?.data?.detail)`, che per i 422 di FastAPI (`detail` = lista di oggetti) mostra testo illeggibile.
- [ ] **F5-02 — TanStack Query** per fetch, cache e polling delle notifiche (con pausa quando la scheda non è visibile).
- [ ] **F5-03 — Scomporre `CreateSessionPage.js`** (1258 righe): wizard con un componente per step + hook `useCreateSessionForm`.
- [ ] **F5-04 — Scomporre `GameSessionDetailPage.js`** (1178 righe): sezioni partecipanti, date poll, game poll, azioni admin.
- [ ] **F5-05 — Scomporre `LibraryPage.js`** (901 righe): filtri, griglia, dialog import BGG, aggiunta manuale.
- [ ] **F5-06 — Usare i DTO arricchiti** (dopo F4-08) e rimuovere le chiamate `GET /users/{id}` per membro.
- [ ] **F5-07 — Costanti condivise**: `statusColors` (duplicato in 3 file) → `src/lib/sessionStatus.js`.
- [ ] **F5-08 — Rimuovere i residui Emergent**: `plugins/visual-edits`, `plugins/health-check` e il relativo codice in `craco.config.js`; la dipendenza `cra-template`.
- [ ] **F5-09 — Rimuovere i componenti shadcn inutilizzati** (verificare gli import con grep prima di cancellare).
- [ ] **F5-10 — Unificare lo storage dell'autenticazione**: decidere tra cookie HttpOnly ovunque sul web e bearer solo su mobile (**decisione utente**).
- [x] **F5-12 — Inviti a gruppi persi dopo "segna tutte come lette"** *(2026-11-29)*: i pulsanti accetta/rifiuta compaiono solo nel dropdown delle notifiche non lette (`Layout.js`); dopo "mark all read" l'invito non è più raggiungibile. Mostrare gli inviti con `data.invite_response == null` (anche se letti) nel dropdown e in `NotificationsHistoryPage.js`, con lo stato della risposta per quelli già risposti. Mostrare all'utente gli errori 404/409 di `invite-response` (oggi solo `console.error`).
- [x] **F5-13 — Colore di gruppo sovrascritto da quello globale** *(2026-11-29)*: `PlayGroupDetailPage.js`, `CreateSessionPage.js` fanno `{ ...member, ...userProfile }`, quindi `preferred_color` globale dell'utente sostituisce quello scelto per il gruppo (`members[].preferred_color`). Invertire la precedenza (colore di gruppo, fallback globale — come fa già il backend in `available-games`).
- [ ] **F5-14 — Toggle "nascondi dalle sessioni" in `LibraryPage.js`**: usare `PATCH /library/{game_id}/visibility?visible=` e il campo `is_visible` di `GET /library` (spiegare in UI che un gioco nascosto non viene proposto nella creazione delle sessioni).
- [ ] **F5-16 — UI per il reinvio dell'email di verifica**: in `AuthPage.js` aggiungere "Reinvia email" nella schermata "Check your email!" e nel messaggio di login per account non verificato (dopo F1-14), chiamando `POST /api/auth/resend-verification`; mostrare sempre il messaggio generico restituito.
- [ ] **F5-15 — Raggruppare le edizioni dello stesso gioco** *(decisione utente dopo F1-11, opzione A)*
  - Contesto: da F1-11 edizioni con `bgg_id` diversi (es. "Blood Rage" e "Blood Rage (Second Edition)") restano giochi distinti nel DB — dati corretti — ma l'utente vuole vederle come un unico gioco quando sceglie cosa giocare ("posseduto da te e Marco").
  - Backend: in `GET /gamesessions/available-games/{group_id}` aggiungere a ogni gioco una chiave di raggruppamento `edition_group` = `normalize_game_name(canonical_name)` (stessa funzione della dedup), ed eventualmente un riepilogo per gruppo (proprietari uniti). Valutare anche `GET /library`.
  - Frontend: `CreateSessionPage.js` (e la libreria) mostrano una voce per gruppo con le edizioni espandibili; la scelta per la sessione resta su un'edizione specifica (o la prima posseduta), così i dati di sessione (giocatori, durata) restano quelli corretti.
  - Test: due edizioni possedute da due utenti → stesso `edition_group`, owners uniti nella vista raggruppata.
- [ ] **F5-11 — Test frontend minimi**: React Testing Library su AuthContext e sul wizard di creazione sessione.

---

## F6 — Evoluzioni (richiedono decisione dell'utente prima di iniziare)

- [ ] **F6-01** Normalizzare il JSONB in tabelle: `playgroup_members`, `playgroup_invitations`, `session_participants`, `poll_options`, `poll_votes` (migrazione dati inclusa).
- [ ] **F6-02** Migrare CRA → Vite. Insieme: passaggio da Yarn 1 a **pnpm** (decisione utente 2026-11-26: con CRA il rigore di pnpm sulle dipendenze non dichiarate darebbe problemi; da Node 25 corepack non è incluso, quindi pnpm va installato nell'immagine CI). Dopo F6-02 si può passare a Node 26.
- [ ] **F6-03** TypeScript sul frontend (incrementale).
- [ ] **F6-04** i18n (italiano/inglese).
- [x] ~~**F6-05** Abilitare il controllo HaveIBeenPwned in registrazione~~ — **Annullato (2026-11-29, decisione utente):** codice rimosso. Era commentato dal 2026-03-29 (`f4e177c`), probabilmente perché `HAVEIBEENPWNED_URL` non era impostata sul server e la registrazione rispondeva 500; oggi la registrazione è chiusa e il login è quasi solo Google. Se si riapre la registrazione con password (Q6), la versione con *k-anonymity* è in `git show f4e177c^:backend/app/helpers/helper_service.py`, da riscrivere con timeout e senza bloccare la registrazione se HIBP non risponde.
- [ ] **F6-06 — Cancellazione dell'account dalle impostazioni** *(richiesta utente, 2026-11-29)*: pulsante nella zona utente di `SettingsPage.js`, con conferma esplicita (per esempio scrivere il proprio nickname), che cancella **tutti** i dati dell'utente.
  - Backend: `DELETE /api/users/me` in una transazione: riga di `users`, token Google (`oauth_tokens`: revoca su Google e, se l'utente vuole, cancellazione del calendario secondario creato dall'app), token di verifica email, librerie, notifiche; dentro le colonne JSONB: membri e inviti dei gruppi, partecipanti e voti delle sessioni (`FOR UPDATE` con `populate_existing`).
  - Da decidere prima: cosa succede ai gruppi di cui è l'unico amministratore (passaggio a un altro membro o cancellazione) e alle sessioni che ha creato; se serve una migrazione (vincoli `ON DELETE CASCADE`).
  - Test: dopo la cancellazione nessuna riga e nessun elemento JSONB contiene il suo id o la sua email; log senza dati personali. Aggiornare l'informativa (`docs/legal/PRIVACY_POLICY.md` e `frontend/public/privacy.html`).
- [ ] **F6-07 — Font e immagini in locale** *(facoltativo, 2026-11-29)*: caratteri con `@fontsource/manrope`, `@fontsource/inter`, `@fontsource/jetbrains-mono` al posto dell'`@import` di Google Fonts in `src/index.css`; immagini di `LandingPage.js` e `AuthPage.js` (Unsplash, Pexels) copiate in `frontend/public/`. Poi togliere Google Fonts, Unsplash e Pexels dall'informativa. Le immagini dei giochi e il logo di BoardGameGeek restano esterni.

---

## F7 — Logging strutturato e Seq *(richiesta utente, 2026-11-22)*

Obiettivo: capire **cosa è andato storto** (errori, eccezioni, operazioni in background). Niente tracing delle richieste: OpenTelemetry escluso per scelta dell'utente.
Integrazione Seq tramite `seqlog` (handler per `logging` che invia eventi CLEF a Seq in batch, in background). Seq è **opzionale**: senza `SEQ_URL` i log vanno solo su console/journald come oggi (sviluppo e test invariati, nessuna chiamata di rete nei test).

- [x] **F7-01 — Configurazione logging centralizzata** (2026-11-26)
  - Nuovo `backend/app/logging_config.py` chiamato all'avvio da `server.py` (al posto di `logging.basicConfig`).
  - Variabili: `LOG_LEVEL` (default `INFO`), `SEQ_URL` (vuota = disabilitato), `SEQ_API_KEY`, `SEQ_MIN_LEVEL` (default `INFO`). Proprietà globali su ogni evento: `Application=BoardGameHub`, `Environment=$ENVIRONMENT`, versione app.
  - Includere i logger di `uvicorn`, `uvicorn.error`, `apscheduler`; `sqlalchemy` solo a `WARNING`.
  - Shutdown pulito (flush dei batch) nel `lifespan`.
  - Dipendenza: `seqlog` in `requirements.txt` (verificare versione e compatibilità prima di aggiungerla). **Esito:** `seqlog` 0.4.3 scartato (Python fino a 3.11, invio senza timeout con coda illimitata, nessuno svuotamento alla chiusura, record creati fuori dalla fabbrica che li ripulisce); handler proprio in `app/logging_config.py` con `httpx`, formato CLEF.
  - Test: con `SEQ_URL` vuota nessun handler Seq registrato; con `SEQ_URL` impostata l'handler è presente (senza invio reale).
- [x] **F7-02 — Log delle richieste ed errori non gestiti** (2026-11-26)
  - Middleware: per ogni richiesta `Method`, `Path` (template della route, non l'URL con id e query), `StatusCode`, `ElapsedMs`, `UserId` se autenticato, `RequestId` (generato o da header `X-Request-ID`, restituito in risposta). Livello: `INFO` 2xx/3xx, `WARNING` 4xx, `ERROR` 5xx. Escludere `/api/health`.
  - Exception handler globale: log `ERROR` con stack trace e `RequestId`, risposta 500 generica invariata.
  - `RequestId` propagato a tutti i log della richiesta (contextvar).
- [x] **F7-03 — Log nei punti critici** (2026-11-26)
  - Sostituire gli `except Exception: pass` silenziosi (es. invio email in `playgroups_router.py`) con `logger.exception`.
  - Eventi strutturati (template + proprietà, non f-string) per: chiusura/tie-break/cancellazione sessioni, tick dello scheduler (sessioni processate, esito), import BGG (job avviato/terminato, contatori, errori per `BggId`), Google Calendar (upsert/delete falliti, token revocati), email (inviata/fallita, tipo), login falliti (solo motivo e `UserId` se noto).
  - Convertire i `logger.*(f"...")` esistenti in messaggi con parametri.
- [x] **F7-04 — Policy dati personali nei log** (2026-11-26) (da fare insieme a F7-01…F7-03 e documentare in `docs/LOGGING.md`)
  - Mai: password, token (JWT, verifica email, calendar_token, OAuth), header `Authorization`/cookie, corpo delle richieste.
  - Email: non loggare in chiaro (usare `UserId`); eventuale eccezione solo a livello `DEBUG`.
  - Test: nessun log emesso durante il flusso di registrazione/login contiene la password, il JWT o l'email.
- [x] **F7-05 — Infrastruttura Seq** (2026-11-26: Seq attivo su `192.168.1.169`; `SEQ_API_KEY` nei segreti Woodpecker dal 2026-11-27, Drone dismesso) *(AZIONE UTENTE: l'utente prepara l'infrastruttura; l'agente fornisce comandi e configurazione in un blocco ⚠️ AZIONE RICHIESTA)*
  - **Guida passo-passo: [`docs/infra/SEQ_SETUP.md`](../infra/SEQ_SETUP.md)** (verificata sulla documentazione Datalust il 2026-11-22).
  - Scelte: LXC Debian 12 dedicato (`nesting=1,keyctl=1`) + Docker (`docker.io`); LXC 4096 MB / 2 vCPU / 32 GB; container Seq `--memory=3g --memory-swap=3g` (Seq si dimensiona sul limite del container — la documentazione non espone un'opzione di cache separata); immagine fissata `datalust/seq:2026.1.17526`; licenza Individual gratuita; retention 14 giorni; porta 80 UI, 5341 sola ingestione; API key con solo permesso `Ingest`.
  - Requisiti documentati Datalust per "light workloads": 2 core, 3.5 GB RAM, 50 GB SSD (30 giorni di retention) — qui il volume è molto inferiore.
  - Sicurezza: accessibile solo dalla LAN, autenticazione attiva (impostando `SEQ_FIRSTRUN_ADMINPASSWORD`: senza password Seq parte **senza** autenticazione).
  - Deploy (parte agente, durante F7): `SEQ_URL` e `SEQ_API_KEY` come secret Drone e nel `.env` generato in `.drone.yml`. **Fatto in F7-01**; Seq è attivo su `192.168.1.169` (2026-11-26), manca il segreto Drone `SEQ_API_KEY` (AZIONE UTENTE nel registro di F7-01).
  - Prerequisito verificato: RAM Proxmox sufficiente (vedi registro).
- [x] **F7-06 — Documentazione** (2026-11-26): `docs/LOGGING.md` (variabili, livelli, proprietà disponibili, query Seq utili, policy dati personali) e voce in `docs/ENVIRONMENT_VARIABLES.md`.

---

## F8 — Pipeline e deploy *(richiesta utente, 2026-11-25)*

Obiettivo: deploy più sicuri, più leggeri per la VM (piccola, nessun cloud) e più facili da ripristinare; script di `cicd/` ripuliti. Origine: revisione di `.drone.yml` e di `cicd/` del 2026-11-25 (stato attuale descritto in [`docs/DEPLOYMENT.md`](../DEPLOYMENT.md) e [`docs/RELEASE.md`](../RELEASE.md)).

Regole della fase:

- **La logica sta negli script di `cicd/`, il file della pipeline resta sottile** (variabili, segreti, ordine degli step). Così quasi tutto il lavoro resta valido anche dopo la migrazione a Woodpecker (F9).
- Branch con prefisso `build/` (il prefisso `ci/` non si può usare, vedi CONTRIBUTING).
- Ogni script modificato passa `shellcheck` e, dove c'è logica, ha un test `bats` (da F8-02) che fallisce sullo script vecchio. Gli script girano nei test con `systemctl`, `sudo`, `ssh` e `pip` finti nel `PATH`: nessun server reale.
- Ogni modifica che richiede un intervento sul server (sudoers, pacchetti, cartelle, configurazione del runner) va in un blocco ⚠️ AZIONE RICHIESTA, con i comandi per tornare indietro.
- Ogni task aggiorna `DEPLOYMENT.md` e/o `RELEASE.md` nello stesso branch.
- Verifica finale di ogni task: un avvio della pipeline Woodpecker (`DEPLOY_ANY_BRANCH=yes` su `development`, o da `main`) dopo il merge (AZIONE UTENTE), annotato nel registro. Dal 2026-11-29 i task di F8 valgono per Woodpecker e il CT 170 ([`PRODUCTION.md`](../PRODUCTION.md)), non più per Drone e la VM 104.

### Correzioni urgenti

- [x] **F8-01 — Permessi del `.env` e controllo dei servizi** (2026-11-26)
  - `backend-cd.sh` (e la copia `_testing`): `chmod 600 .env` prima dell'avvio. Oggi il file con password del DB, `JWT_SECRET` e chiavi Google prende i permessi predefiniti (di solito `644`): leggibile da ogni utente della VM.
  - Controllo "il servizio esiste?" su tutti e quattro gli script di deploy: `grep -q "^${SERVICE_NAME}"` trova anche `boardgame-frontend.service` e `boardgame-coll.service`, quindi al primo deploy di un servizio nuovo `systemctl stop` fallisce e, con `set -e`, il deploy si ferma. Confrontare il nome completo (`^${SERVICE_NAME}\.service`).
  - AZIONE UTENTE dopo il deploy: `stat -c '%a %U' /opt/boardgame-hub/backend/.env` → `600 boardgame`.

### Fondamenta

- [x] **F8-02 — Controlli sugli script** (2026-11-26): nuovo step (o pipeline) `cicd-checks` con `shellcheck` su `cicd/*.sh` e `frontend/scripts/*.sh` e test `bats` in `cicd/tests/` (immagini con versione fissata). Correggere gli avvisi di `shellcheck` esistenti. Primi test: quelli di F8-01.
- [x] **F8-03 — Script di deploy unificati** (2026-11-26)
  - Un solo `cicd/deploy-backend.sh` e un solo `cicd/deploy-frontend.sh`, parametrici: nome del servizio, cartella, porta, utente, passati come argomenti (`ssh ... "bash -s" -- <args> < script`). Sostituiscono `backend-cd.sh`, `backend-cd_testing.sh`, `frontend.sh`, `frontend_testing.sh`.
  - L'ambiente "coll" (manuale) usa gli stessi script: in `DEPLOYMENT.md` i comandi esatti per distribuirlo.
  - Rimuovere `cicd/backend-ci.sh` (non usato) e il codice commentato.
  - Test `bats`: stessi comandi `systemctl` e stessi file della versione precedente, per testing e coll.
- [x] **F8-04 — Unit systemd e prerequisiti del server** (2026-11-26)
  - Unit in `cicd/systemd/*.service` (modelli con i parametri di F8-03), **riscritte a ogni deploy** + `daemon-reload` (oggi vengono create solo se mancano, quindi una modifica non arriva mai sul server). Aggiunte: `After=`/`Wants=network-online.target`, `RestartSec=5`, `NoNewPrivileges=yes`, `PrivateTmp=yes`, `ProtectSystem=full`; `enable --now` / `restart` al posto di `start` + `enable`.
  - Controllo all'inizio del deploy backend: `python3` del server deve essere 3.12 (stessa versione con cui la CI compila i `.pyc`), altrimenti errore esplicito.
  - Frontend: `serve` installato con versione fissata ed eseguito direttamente, invece di `npx serve` (che lo scarica da npm all'avvio, all'ultima versione).
  - **sudoers ristretto** (AZIONE UTENTE): solo i comandi esatti, con percorsi fissi, che servono agli script (`install` della unit, `systemctl daemon-reload|restart|enable <servizio>`). Oggi un `sudo tee` senza limiti equivale a poter scrivere qualsiasi file come root. Prima di cambiare: `sudo -l -U boardgame` (sola lettura) e copia del file attuale.

### Deploy più sicuri

- [x] **F8-05 — Controllo di salute dopo il deploy** (2026-11-27, in F9-03: `wait_healthy` di `deploy-lib.sh` dopo il riavvio del backend e dopo il reload di nginx, sui due host): alla fine del deploy backend, `curl` a `http://127.0.0.1:<porta>/api/health` con alcuni tentativi; frontend: `index.html` servito. Se fallisce, lo step fallisce e il build diventa rosso (oggi resta verde anche se il servizio non riparte).
- [x] ~~**F8-06 — Rilasci versionati, deploy senza disservizio e rollback**~~ *(annullato il 2026-11-29, decisione utente: non necessario. Per questa app sono accettabili 5 minuti di disservizio a rilascio e, in casi gravi, anche 2 giorni; il rollback resta "pipeline su un commit vecchio con `DEPLOY_ANY_BRANCH=yes`". Testo originale conservato sotto, da riprendere solo se cambiano queste condizioni)*
  - Backend: ogni deploy in `/opt/boardgame-hub/backend/releases/<versione o commit>/`, collegamento `current` → rilascio attivo, la unit parte da `current`. Il rilascio nuovo si prepara mentre il vecchio è attivo (oggi `rsync --delete` sovrascrive la cartella in uso e il servizio resta fermo durante `pip install`), poi si sposta il collegamento e si riavvia una volta sola.
  - venv fuori dal rilascio, ricreato solo se cambia l'hash di `requirements.txt`; niente `pip install --upgrade pip` a ogni deploy.
  - Frontend: stesso schema in `/opt/boardgame-hub/frontend/releases/`, con `root` di nginx su `current`. Il cambio del collegamento è atomico, e nginx non va nemmeno ricaricato.
  - Si tengono gli ultimi 3 rilasci; `cicd/rollback.sh backend|frontend [rilascio]` riporta `current` al precedente (e riavvia il backend). Se il controllo di salute fallisce, rollback automatico.
  - sudoers: il percorso della unit e i comandi non cambiano; se cambiano, va reinstallato sul CT 170.
  - AZIONE UTENTE: nessuna migrazione manuale se il primo deploy crea la struttura; prova del rollback sul CT 170.
  - Nota: il rollback riguarda il codice, non lo schema del DB (le migrazioni restano compatibili con la versione precedente, vedi `DEPLOYMENT.md`).
- [x] **F8-07 — Backup del DB prima delle migrazioni** *(2026-11-29, Q12 decisa)*: `pg_dump -Fc` del DB `boardgame_hub` (produzione; il testing con F9-07) in due step prima di `migrate`: `db-backup` (`postgres:15`, ruolo `boardgame_hub_migrations`) e `db-backup-store` (copia sul CT 170 in `/opt/boardgame-hub/backups/`, cartella 700 e file 600, ultimi 5, controllo `sha256`). Se il backup fallisce, la migrazione non parte. Ripristino in `PRODUCTION.md`. Dove salvarli e con quale utente: decisione Q12.
- [x] **F8-08 — Chiave SSH del server fissata** (2026-11-27, in F9-03: `cicd/known_hosts` con la chiave del CT 170, `StrictHostKeyChecking=yes` in `ssh-setup.sh`, controllo già nello step `branch`): la chiave pubblica di `192.168.1.104` in un segreto (`known_hosts`) al posto di `ssh-keyscan` a ogni build, che accetta qualsiasi chiave e quindi non protegge da un'impersonificazione in LAN. Stessa scrittura della chiave privata nei due step (`tr -d '\r'` manca nel deploy del frontend).

### Versioni e release

- [x] **F8-09 — `bump-version` robusto e tag solo a build riuscito** *(F9-03 e 2026-11-29)*
  - **Fatto:** clone completo (`git fetch --unshallow --tags` in `cicd/ci/version.sh`); versione calcolata nello step `version` **senza** push (`bump-version.sh prepare`), commit e tag solo nello step `release`, dopo deploy e APK riusciti (`publish`): niente più tag senza release.
  - **Fatto il 2026-11-29:**
    - all'inizio di `prepare`: confronto `HEAD` = `origin/main`, con un messaggio chiaro se diversi (caso del 2026-11-25: un riavvio su un commit vecchio → push rifiutato solo alla fine);
    - major solo per `!:` nell'oggetto o `BREAKING CHANGE:` / `BREAKING-CHANGE:` a inizio riga: oggi `bump-version.sh` fa major se la parola compare in un punto qualsiasi del corpo;
    - commit e tag con un solo `git push --atomic` (oggi sono due `git push`: se il secondo fallisce resta un commit di versione senza tag);
    - test `bats` sul calcolo della versione (repository git temporaneo con commit finti): oggi non ci sono.
- [x] **F8-17 — `build-apk` con log ridotto** *(aggiunto e fatto il 2026-11-30)*: due rilasci uccisi da Woodpecker durante `build-apk` (`database is locked` sul suo SQLite, lease scaduto, step senza log). `cicd/ci/build-apk.sh` esegue `npx cap sync` e Gradle in silenzio, con l'output in un file mostrato (ultime 200 righe) solo se un comando fallisce. Lato server, a cura dell'utente: `_busy_timeout=30000&_journal_mode=WAL` nella stringa di connessione SQLite di Woodpecker. Se non basta: database di Woodpecker su PostgreSQL o su un disco più veloce.
- [x] **F8-16 — Note di rilascio dai Conventional Commits** *(richiesta utente, 2026-11-26; fatto il 2026-11-29: Q14 = per entrambi, trailer `Nota:`, niente pagina nell'app)*
  - Oggi la release GitHub viene creata "senza note" e non esiste un `CHANGELOG`: per sapere cosa contiene una versione bisogna leggere `git log`.
  - Nuovo `cicd/release-notes.sh <da> <a>`: legge i commit tra due riferimenti (ultimo tag `v*` e `HEAD`) con le **stesse regole di classificazione** di `bump-version.sh` (funzione condivisa, così salto di versione e note non possono divergere) e stampa Markdown raggruppato per sezione: modifiche incompatibili (`!` o `BREAKING CHANGE:` a inizio riga, con il testo del footer), novità (`feat`), correzioni (`fix`), prestazioni (`perf`), refactor, **pipeline e deploy** (`ci`, `build` e ogni commit con scope `cicd`, `deploy` o `release`, qualunque sia il tipo: richiesta utente, le modifiche a CI/CD devono comparire nelle note). Una riga per commit: scope in grassetto, oggetto, hash breve con link al commit su GitHub.
  - Esclusi: `docs`, `test`, `style`, `chore`, i commit `chore(release)` e i merge. Se resta vuoto: "Solo modifiche interne (documentazione e test)".
  - In testa alle note, il build che ha prodotto la versione: numero e link della pipeline Woodpecker (`CI_PIPELINE_NUMBER`, `CI_PIPELINE_URL`), commit di partenza, data. Così dalla release si risale a log e step del build.
  - Il primo step della pipeline (quello che calcola la versione, F8-09) scrive `.release-notes.md` e aggiunge la sezione `## vX.Y.Z — AAAA-MM-GG` in cima a `CHANGELOG.md` nella radice, **nello stesso commit `chore(release)`**, inviato con il push atomico di F8-09: niente note per versioni mai rilasciate.
  - `github-release` usa `.release-notes.md` come corpo della release (JSON costruito con `jq --rawfile`, non concatenando stringhe, così virgolette e a capo nei messaggi non rompono la richiesta).
  - Una tantum: `CHANGELOG.md` iniziale ricostruito dai tag esistenti (`v1.1.3` → ultima versione), generato dallo stesso script.
  - Test `bats` con un repository git temporaneo e commit finti: raggruppamento, sezione pipeline e deploy (anche `fix(deploy):` e `refactor(cicd):`), esclusioni, breaking solo da `!` o footer a inizio riga (non la parola in mezzo al corpo), scope, caso vuoto, primo rilascio senza tag precedenti, caratteri speciali nell'oggetto.
  - `RELEASE.md`: come nascono le note, come scrivere un buon oggetto di commit sapendo che diventa una riga delle note, come correggere a mano una release già pubblicata. Lingua e pubblico delle note: decisione Q14.

### Build più leggeri per la VM

- [x] **F8-10 — Una sola build React** (2026-11-27, in F9-03: lo step `build-apk` usa `frontend/build` dello step `frontend-build`): `build-apk` usa la build di `build-react` dal volume `/artifacts` invece di rifare `yarn install` + `yarn build` (stesso `.env`).
- [x] **F8-11 — Immagini con versione fissata e cache** *(riscritto il 2026-11-29 per Woodpecker; immagini fatte il 2026-11-29; cache annullata il 2026-11-29, decisione utente)*
  - **Fatto:** `mingc/android-build-box` fissata per digest (`latest` del 2026-08-10, quella che ha costruito v1.4.0; i tag numerati sono più vecchi: 1.29.0 è dell'aprile 2025); test `bats` che vieta `:latest` e immagini senza tag. Le altre immagini erano già fissate.
  - **Annullato:** ~~cache di pip (`backend-checks`, `migrate`) e di yarn (`version`, `frontend-build`) su un volume dell'agent: in Woodpecker serve il repository *trusted* per i volumi (AZIONE UTENTE), con pulizia periodica. Misurare la durata della pipeline prima e dopo.~~ Qualche minuto in meno per rilascio (stima, non misurata) non vale il repository *trusted* in Woodpecker e la pulizia della cache, con rilasci manuali e poco frequenti. Da riprendere se i rilasci diventano frequenti.
- [x] **F8-12 — Un build alla volta** (2026-11-26, AZIONE UTENTE in F9-02: Woodpecker con un workflow alla volta, [`PRODUCTION.md`](../PRODUCTION.md)): runner con un job alla volta (`DRONE_RUNNER_CAPACITY=1`, AZIONE UTENTE) oppure dipendenza tra le due pipeline, perché test del backend con PostgreSQL, build React e build Android insieme saturano la RAM della VM. Misurare durata e memoria prima e dopo (annotare nel registro).

### Rete, avvisi, produzione

- [x] **F8-13 — IP reale degli utenti dietro Cloudflare e NPM** *(2026-11-29; verifica dell'utente sul CT 170 in attesa, vedi registro)*: il backend vede come client nginx (`127.0.0.1`), non gli utenti; serve a F4-11 (rate limit) e ai log di F7. Q10 risolta: Cloudflare → `cloudflared` e NPM sul CT 168 → nginx sul CT 170 → uvicorn già su `127.0.0.1`. Da fare: leggere gli header reali che arrivano a nginx (`CF-Connecting-IP`; NPM riscrive per default `X-Forwarded-For` e `X-Forwarded-Proto`), poi `set_real_ip_from 192.168.1.168` + `real_ip_header` in `cicd/nginx/site.conf`, ed eventualmente `allow 192.168.1.168` sulla porta 80 ([`PRODUCTION.md`](../PRODUCTION.md#traffico-in-ingresso)).
- [x] ~~**F8-14 — Avvisi in caso di errore**: notifica solo quando un build fallisce. Canale: decisione Q11.~~ *(annullato il 2026-11-29, decisione utente: gli avvisi sui build falliti non interessano; l'esito si vede in Woodpecker)*
- [x] ~~**F8-15 — Pipeline di produzione con promote**~~ — **Superato (2026-11-27):** la produzione ha una pipeline sua, `.woodpecker/production.yaml`, che parte da `main` (Q15). Testo originale: evento `promote` con `target: production` (il filtro `target` è già predisposto e commentato in `.drone.yml`), stesso artefatto del testing senza ricompilare, segreti `*_PRODUCTION`, APK `com.boardgame.hub`.

---

## F9 — Migrazione a Woodpecker CI *(richiesta utente, 2026-11-25)*

Obiettivo: sostituire Drone con **Woodpecker CI** (fork comunitario di Drone, stesso modello a container, sviluppo attivo) restando sulla propria infrastruttura. Si fa **dopo F8**: con la logica negli script di `cicd/`, la migrazione riguarda quasi solo il file della pipeline. Drone resta installato e funzionante finché Woodpecker non ha completato due release di fila. **Aggiornamento 2026-11-28:** Drone è fermo e la VM 104 spenta dopo il passaggio (F9-04); la regola delle due release non vale più.

- [x] **F9-01 — Verifica e guida di installazione** (2026-11-26: verifica fatta nella scrittura della pipeline, F9-03; installazione fatta dall'utente. `docs/infra/WOODPECKER_SETUP.md` non scritto: facoltativo, se l'utente vuole la guida per reinstallare)
  - Verificare sulla documentazione ufficiale di Woodpecker la versione stabile corrente e le differenze rispetto a Drone che toccano questo progetto: file in `.woodpecker/`, avvio manuale (`event: manual`) al posto di `custom`, sintassi dei segreti (`from_secret`), `depends_on` tra step e tra workflow, `services`, volumi e repository *trusted*, integrazione con GitHub (OAuth app), plugin o alternativa allo script `curl` per la release.
  - Nuovo `docs/infra/WOODPECKER_SETUP.md` (come `SEQ_SETUP.md`): dove installarlo (decisione Q13), risorse, server + agent con Docker, OAuth app GitHub, primo amministratore, backup del suo database, aggiornamenti.
- [x] **F9-02 — Installazione** (2026-11-26/27, utente: Woodpecker 3.21 su CT 105, `https://cicd.lan.kranather.eu`, solo LAN, un workflow alla volta; repository attivato; 15 segreti di produzione con evento `manual`, [`PRODUCTION.md`](../PRODUCTION.md#configurazione-e-segreti)) *(AZIONE UTENTE: l'agente fornisce comandi e configurazione in un blocco ⚠️ AZIONE RICHIESTA)*: server e agent attivi, repository attivato, segreti ricreati con gli stessi nomi (elenco in `DEPLOYMENT.md`, valori mai in chat). Esito annotato nel registro.
- [x] **F9-03 — Pipeline Woodpecker** (2026-11-27: produzione, `.woodpecker/production.yaml`, vedi `docs/PRODUCTION.md`; la pipeline del testing arriverà con il suo container)
  - `.woodpecker/backend.yaml` e `.woodpecker/frontend.yaml` equivalenti alle pipeline Drone, con gli stessi script di `cicd/`.
  - Le due CI convivono: Drone parte su `custom`, Woodpecker su `manual`. Per le prove, una variabile `DEPLOY=0` che salta deploy, migrazioni, push dei tag e release.
  - AZIONE UTENTE: un run di prova con `DEPLOY=0` su un branch di prova, con confronto dei log con Drone.
- [x] **F9-04 — Passaggio** (2026-11-28): primo deploy con Woodpecker su `development` con `DEPLOY_ANY_BRANCH=yes` (migrazioni, verifica dei permessi, backend, sito); tunnel Cloudflare `homelab-npm` gestito da dashboard, `cloudflared` e NPM sul CT 168 → CT 170; verifiche dell'utente: `/api/health`, sito e login Google anche da cellulare, richieste da `192.168.1.168` nel log di nginx. VM 104 spenta con il vecchio `cloudflared`, la vecchia produzione e "coll"; Drone fermo. Non ancora fatto: il primo rilascio da `main` (versione, APK, release), vedi F9-06.
- [x] **F9-05 — Dismissione di Drone e della VM 104** *(2026-11-29: parte del repository fatta; restano le azioni dell'utente qui sotto)*
  - AZIONE UTENTE, fuori dal repository:
    - eliminare il vecchio tunnel Cloudflare `kranather-backend` (oggi `Down`, tenuto come paracadute);
    - pulire Drone sul CT 105: cartella `/srv/drone`, immagini Docker, OAuth App di GitHub, segreti di Drone (`*_TESTING`, `SSH_KEY_DEPLOY_STAGING`, `TOKEN_ENCRYPTION_KEY_COLL`, ...), chiave SSH di deploy della VM 104 se usata solo lì;
    - eliminare la VM 104 (ultimo backup `vzdump-qemu-104-2026_11_28-02_07_59` sul NAS), tra qualche settimana.
  - Nel repository: rimuovere `.drone.yml`, `cicd/deploy-frontend.sh`, `cicd/systemd/frontend.service`, i test e le fixture della VM 104 e di "coll" (`cicd/tests/fixtures/boardgame-frontend.*`, `boardgame-coll*`), il commento sul vecchio server in `cicd/sudoers/boardgame-hub` (va reinstallato sul CT 170), e rivedere il default `BIND_HOST=0.0.0.0` di `deploy-lib.sh`.
  - Aggiornare tutti i riferimenti a Drone (`DEPLOYMENT.md` già fatto il 2026-11-28): `RELEASE.md`, `ANDROID.md`, `ARCHITECTURE.md`, `ENVIRONMENT_VARIABLES.md`, `LOCAL_SETUP.md`, `CONTRIBUTING.md`, `CLAUDE.md`, `README.md`, i commenti negli script e i task ancora aperti di questo piano (per esempio i segreti Seq in F7-05).

- [x] **F9-06 — Primo rilascio da `main`** *(2026-11-29: v1.4.0 rilasciata dall'utente, APK nella release GitHub; login web e Android verificati)* *(AZIONE UTENTE, poi verifica)*
  - Prima: client OAuth **Android** per `com.boardgame.hub` con lo SHA-1 di produzione (**fatto** il 2026-11-29, scope della schermata di consenso allineati al codice); informativa online a `https://boardgamehub.kranather.eu/privacy.html`; schermata di consenso pubblicata (**In production**, fatto dall'utente il 2026-11-29: ora accede chiunque, e i refresh token di Calendar non scadono più dopo 7 giorni).
  - Merge `development` → `main`, pipeline di produzione su `main`: versione, deploy, APK firmato, tag e release GitHub. Verifica: APK installato da zero, login Google nativo, App Link (`adb shell pm get-app-links com.boardgame.hub`).
- [ ] **F9-07 — Ambiente testing** *(aggiunto il 2026-11-29; AZIONE UTENTE per il CT)*
  - Cosa: l'ambiente `-test` di [`ENVIRONMENTS.md`](../ENVIRONMENTS.md), solo LAN, pubblicato da `development` (Q15). Oggi non esiste: "coll" è sparito con la VM 104.
  - Utente: CT dedicato (come il CT 170: Ubuntu 24.04, Python 3.12, nginx, utente `boardgame-test`), nome host in LAN, segreti `_TEST` in Woodpecker. I valori dei `.env` della vecchia produzione e di "coll" sono nel suo password manager.
  - Repository: `.woodpecker/testing.yaml` con gli stessi script di `cicd/` e parametri `-test` (servizio `boardgame-test`, `/opt/boardgame-hub-test`, sito nginx `boardgame-hub-test`), DB `boardgame_hub_testing` (Q16) con i suoi ruoli, `ENVIRONMENT=testing`, APK `com.boardgame.hub.testing` firmato con il vecchio keystore; riga del CT in `cicd/known_hosts`; sudoers per `boardgame-test`; test `bats` come per la produzione; nuovo `docs/TESTING_ENV.md` o sezione in `PRODUCTION.md`.
  - Da decidere: come si raggiunge dalla LAN (nome host, cookie e CORS su HTTP o HTTPS), se il testing crea versioni e release (proposta: no, solo deploy e APK di prova).
---

## Decisioni aperte (chiedere all'utente)

| ID | Domanda | Default proposto |
|---|---|---|
| Q1 | ~~Un partecipante `PENDING` può votare (accettando implicitamente)?~~ | **Chiusa (F1-03):** no, 403 — l'UI già lo impedisce |
| Q2 | ~~L'endpoint visibilità libreria va collegato alla UI o rimosso?~~ | **Chiusa (F1-07):** corretto e mantenuto; UI in F5-14 |
| Q3 | Autenticazione web: solo cookie HttpOnly? | Sì (F5-10) |
| Q4 | ~~In produzione c'è nginx davanti? Quale configurazione?~~ | **Chiusa (D4):** nessun nginx, Cloudflare Tunnel con configurazione fuori dal repository; i requisiti sono in `DEPLOYMENT.md` |
| Q5 | Lingua della UI: solo inglese o anche italiano? | Valutare in F6-04 |
| Q9 | ~~F1-19: chi esce o viene rimosso da un gruppo cosa deve poter fare sulle sessioni del gruppo ancora aperte?~~ | **Chiusa (F1-19):** A+B — 403 sugli endpoint di sessione e `declined` (voti rimossi) nelle sessioni non chiuse |
| Q8 | ~~F1-18: una sessione in cui nessuno ha accettato in che stato deve finire?~~ | **Chiusa (F1-18):** `CANCELLED`, senza notifiche, anche prima della deadline e senza deadline |
| Q7 | Inserimento manuale dei giochi: il dialog "Add Game Manually" è commentato in `LibraryPage.js` (~r. 361) per scelta; l'unica fonte è l'import BGG (che richiede `BGG_API_TOKEN`). Va ripensato? | Da analizzare in un secondo momento (decisione utente, emersa in F1-15) |
| Q10 | ~~F8-13: `cloudflared` gira sulla stessa VM del backend (`192.168.1.104`) o su un'altra macchina? Con quale IP raggiunge uvicorn?~~ | **Chiusa (F9-04, 2026-11-28):** `cloudflared` (tunnel `homelab-npm`, da dashboard) e Nginx Proxy Manager sul CT 168 (`192.168.1.168`) → nginx sul CT 170 porta 80 → uvicorn su `127.0.0.1:8001` |
| Q11 | ~~F8-14: su quale canale arrivano gli avvisi dei build falliti?~~ | **Chiusa 2026-11-29:** nessuno, gli avvisi non interessano (F8-14 annullato) |
| Q12 | ~~F8-07: dove conservare i backup del DB, quanti, e con quale utente fare `pg_dump`?~~ | **Deciso 2026-11-29:** `pg_dump -Fc` prima della migrazione, dalla pipeline in rete con `boardgame_hub_migrations` (segreto esistente), immagine `postgres:15`; dump sul CT 170 in `/opt/boardgame-hub/backups/` (utente `boardgame`, file 600) con la chiave di deploy esistente; ultimi 5; se il dump fallisce la pipeline si ferma prima della migrazione |
| Q13 | F9-01: dove installare Woodpecker (stessa macchina di Drone, LXC dedicato come per Seq, altro)? | **Deciso 2026-11-26:** Woodpecker su CT 105 |
| Q14 | ~~F8-16: le note di rilascio sono per chi sviluppa o anche per chi usa l'app? Vanno mostrate anche nell'app?~~ | **Decisa 2026-11-29:** per entrambi. Parte per gli utenti dalle righe `Nota: ...` (italiano) del corpo dei commit, solo quelle (senza nota il commit resta solo nella parte tecnica); nessuna pagina "Novità" nell'app |
| Q15 | Da quale branch git parte il deploy di produzione? | **Deciso 2026-11-26:** `main`. `development` va al testing. Avvio manuale con variabili impostate al lancio del build per pubblicare anche altri branch (override dell'ambiente di destinazione) |
| Q16 | DB `boardgame_hub_testing` e ruoli `*_testing`: rinominarli o tenerli? | **Deciso 2026-11-26:** `boardgame_hub_testing` diventa il DB dell'ambiente testing, con il nome attuale; esiste anche `_dev` per lo sviluppo. Per la produzione l'utente crea un DB nuovo senza desinenza. Vedi Q18 per i dati |
| Q17 | Ambiente "coll": testing, dismesso o com'è? | **Deciso 2026-11-26:** diventa il testing; ogni nome con `coll` diventa `test` |
| Q18 | Il nuovo DB di produzione parte vuoto o con una copia dei dati di `boardgame_hub_testing`? | **Deciso 2026-11-26:** parte **vuoto**. `TOKEN_ENCRYPTION_KEY_COLL` si rinomina tenendo lo stesso valore |
| Q6 | La registrazione è disattivata solo nel frontend (`REACT_APP_ENABLE_REGISTRATION=false` in Drone) ma `POST /api/auth/register` resta aperto: va bloccato anche nel backend (es. `REGISTRATION_ENABLED` / invite-only)? | Sì, flag backend con default chiuso in produzione |

---

## Registro avanzamento

Aggiungere una riga per ogni task completato o bloccato. L'ultima riga indica il punto di ripresa.

| Data | Task | Stato | Branch | Note |
|---|---|---|---|---|
| 2026-11-22 | — | creato | `docs/plan-improvement-plan` | Piano creato dopo l'ispezione iniziale. Prossimo task: F2-01 |
| 2026-11-22 | F2-01 | fatto | `test/F2-01-pytest-infra` | 9 passed, 1 xfailed. Scoperto bug F1-16 (ON CONFLICT vs indice parziale), aggiunto al piano. Prossimo task: F2-02 |
| 2026-11-22 | F2-02 | fatto | `chore/F2-02-remove-emergent-test-leftovers` | 4 file rimossi, test invariati (9 passed, 1 xfailed). Prossimo task: F1-16 |
| 2026-11-22 | F1-16 | fatto | `fix/F1-16-boardgame-insert-on-conflict` | 14 passed. Corretto anche l'id restituito in caso di conflitto. `alembic check`: boardgames allineato; drift preesistente su `users.calendar_token` annotato in F2-06. Prossimo task: F1-01 |
| 2026-11-22 | — | piano | `fix/F1-01-remove-member-target` | Revisione schema server: aggiunti task F4-14..F4-18 (FK, indici GIN/sessioni, tipi colonna, colonna legacy) |
| 2026-11-22 | F1-01 | fatto | `fix/F1-01-remove-member-target` | 20 passed. Prossimo task: F1-02 |
| 2026-11-22 | — | protocollo | `fix/F1-02-invite-response-authorization` | Aggiunta sezione "Azioni a carico dell'utente" (blocco ⚠️ AZIONE RICHIESTA) |
| 2026-11-22 | F1-02 | fatto | `fix/F1-02-invite-response-authorization` | 28 passed. Nessuna azione richiesta su DB o server. Aggiunti F1-17 (timestamp default) e F5-12 (UX inviti). Prossimo task: F1-03 |
| 2026-11-22 | F1-03 | fatto | `fix/F1-03-vote-validation` | 40 passed. Nessuna azione richiesta su DB o server. Q1 chiusa. Prossimo task: F1-04 |
| 2026-11-22 | F1-04 | fatto | `fix/F1-04-public-user-profile` | 47 passed. Aggiunti F5-13 e Q6. AZIONE UTENTE (opzionale): rotazione `calendar_token` — fatto: non eseguita per decisione utente (app chiusa, nessun indizio di esfiltrazione). Prossimo task: F1-05 |
| 2026-11-22 | F1-05 | fatto | `fix/F1-05-cancel-notification-recipients` | 50 passed. Nessuna azione richiesta su DB o server. Prossimo task: F1-06 |
| 2026-11-22 | F1-06 | fatto | `fix/F1-06-mark-notification-read` | 56 passed. Nessuna azione richiesta su DB o server. Prossimo task: F1-07 |
| 2026-11-22 | F1-07 | fatto | `fix/F1-07-library-visibility-user` | 62 passed. Nessuna azione richiesta su DB o server. Q2 chiusa; aggiunti F5-14 (UI) e F2-07 (velocità suite). Prossimo task: F1-08 |
| 2026-11-22 | F1-08 | fatto | `fix/F1-08-available-games-membership` | 67 passed. Nessuna azione richiesta su DB o server. Bug critici backend (F1-01…F1-08, F1-16) completati. Prossimo task: F1-17 |
| 2026-11-22 | F1-17 | fatto | `fix/F1-17-default-timestamps` | 71 passed. Nessuna azione richiesta su DB o server. Rimossi import da `litellm` (prerequisito per F2-05). Prossimo task: F1-09 |
| 2026-11-22 | F1-09 | fatto | `fix/F1-09-email-case-insensitive` | 77 passed. Nuova migrazione `0a1b2c3d4e5f`. AZIONE UTENTE: pre-check duplicati email su `dev` e `test` — fatto: 0 righe su entrambi. AZIONE UTENTE: `alembic upgrade head` su `dev` dal PC — fatto: f7a8b9c0d1e2 → 0a1b2c3d4e5f. DB `test`: migrato dalla pipeline Drone al prossimo deploy. Prossimo task: F1-10 |
| 2026-11-22 | F1-10 | fatto | `fix/F1-10-metadata-source-merge` | 81 passed. Nessuna azione richiesta su DB o server. Prossimo task: F1-11 |
| 2026-11-22 | F1-11 | fatto | `fix/F1-11-game-dedup` | 88 passed. Nessuna azione richiesta su DB o server (opzionale: query di verifica giochi già fusi, vedi messaggio). Prossimo task: F1-12 |
| 2026-11-22 | F1-11 | decisione | `fix/F1-11-game-dedup` | AZIONE UTENTE (facoltativa): query giochi fusi — fatto: 2 casi. "Bridges of Shangri-La" solo nome diverso (stesso bgg_id, innocuo); "Blood Rage" / "Blood Rage (Second Edition)" fusione reale (bgg_id e anno diversi). Decisione utente (opzione A): mantenere F1-11, **non** separare la riga di Blood Rage già fusa, aggiungere F5-15 (raggruppamento edizioni in UI) |
| 2026-11-22 | F1-12 | fatto | `feat/F1-12-resend-verification` | 96 passed. Nessuna azione richiesta su DB o server. Aggiunto F5-16 (UI resend). Prossimo task: F1-13 |
| 2026-11-22 | — | piano | `docs/plan-F7-logging` | Aggiunta fase F7 (logging strutturato + Seq via `seqlog`, niente OpenTelemetry) in coda al piano. AZIONE UTENTE: verificare RAM assegnata in Proxmox — fatto: host 15 GiB, 4.4 GiB usati, 11 GiB disponibili, swap 1.1 GiB usato; LXC accesi ~14.8 GB assegnati + VM 104 ~4 GB (overcommit normale per LXC). Proposta: LXC Seq dedicato 2048 MB / 2 vCPU / 16-20 GB. Nota: LXC `db` (106) 512 MB — verificato: used 117 MB, available 394 MB, swap 2 MB → sano; aumento a 1024 MB facoltativo (`pct set 106 --memory 1024`). AZIONE UTENTE: preparare infrastruttura Seq — in corso (guida `docs/infra/SEQ_SETUP.md`, branch `docs/F7-05-seq-setup-guide`). Prossimo task: F1-13 |
| 2026-11-22 | F1-13 | fatto | `fix/F1-13-escape-email-html` | 118 passed. Nessuna azione richiesta su DB o server. Nota: il branch `fix/F1-13-email-html-escaping` (già mergiato) conteneva solo note del registro; la correzione è in questo branch. Prossimo task: F1-14 |
| 2026-11-22 | F1-14 | fatto | `fix/F1-14-auth-hardening` | 137 passed. AZIONE UTENTE: verificare che `JWT_SECRET` sia valorizzato nel `.env` del server di test prima del deploy — fatto: grep = 1 (valorizzato, ≥ 32 caratteri). Prossimo task: F1-15 (frontend) |
| 2026-11-22 | F1-15 | fatto | `fix/F1-15-frontend-bugs` | Frontend: 20 test Jest (nuovi), `yarn build` ok; backend invariato (137 passed in F1-14). AZIONE UTENTE: prova manuale nell'app web (registrazione, giochi disponibili, notifiche lette) — fatto: ok, con frontend + backend locali sul DB `test` (`ENVIRONMENT=development`, scheduler disabilitato); durante la prova trovato e corretto il dropdown notifiche (vedi F1-15). Dati di prova creati sul DB `test` (2 utenti `@example.com`, 1 gruppo, notifiche). Aggiunta Q7 (inserimento manuale giochi). Prossimo task: F2-03 |
| 2026-11-22 | F2-03 | fatto | `test/F2-03-session-state-machine` | 162 passed, 1 xfailed (nuovi: 25 + 1 xfail). Nessuna azione richiesta su DB o server. Scoperto F1-18 (`[!]`, sessione senza accettati resta VOTING), aperta Q8. Prossimo task: F2-04 (oppure F1-18 se l'utente decide Q8) |
| 2026-11-22 | F1-18 | fatto | `fix/F1-18-session-nobody-accepted` | 166 passed. Q8 chiusa (`CANCELLED`). Nessuna modifica a DB o server richiesta: le sessioni già bloccate vengono annullate dal codice dopo il deploy. AZIONE UTENTE (facoltativa): query di sola lettura su `dev`/`test` per contare le sessioni `VOTING` senza partecipanti `accepted` — in attesa. Prossimo task: F2-04 |
| 2026-11-22 | F2-04 | fatto | `test/F2-04-authorization-matrix` | 232 passed, 2 xfailed (nuovi: 66 + 2 xfail). Nessuna azione richiesta su DB o server. Scoperto F1-19 (`[!]`, ex membri agiscono sulle sessioni), aperta Q9. Suite ~5 min → F2-07 prioritario. Prossimo task: F1-19 se l'utente decide Q9, altrimenti F2-07 |
| 2026-11-22 | F1-19 | fatto | `fix/F1-19-former-member-sessions` | 243 passed. Q9 chiusa (A+B). Nessuna azione richiesta su DB o server: gli ex membri già presenti nelle sessioni aperte ricevono 403 da subito (A); la pulizia B vale per le uscite future. Aggiunto F1-20 (voti di chi rifiuta dopo aver votato). Prossimo task: F1-20 oppure F2-07 |
| 2026-11-22 | F1-20 | fatto | `fix/F1-20-declined-votes` | 247 passed (suite ~6 min). Nessuna modifica a DB o server richiesta. AZIONE UTENTE (facoltativa): query di sola lettura per contare sessioni aperte con voti di partecipanti `declined` — in attesa. Prossimo task: F2-07 (velocità suite) |
| 2026-11-22 | F2-07 | fatto | `test/F2-07-faster-suite` | 250 passed in 84 s (prima ~6 min). Nessuna azione richiesta su DB o server. Prossimo task: F2-05 (pulizia `requirements.txt`) |
| 2026-11-22 | F2-05 | fatto | `chore/F2-05-requirements` | Runtime 113 → 43 pacchetti, versioni invariate; 250 passed in venv pulito. AZIONE UTENTE: dopo il deploy, controllare che la pipeline Drone (step `backend-ci`, Python 3.12) installi senza errori e che il backend risponda — in attesa. Facoltativo: `python3 --version` sui server (deve essere 3.12 per i `.pyc`), ricreare il venv per liberare spazio. Prossimo task: F2-06 (CI Drone) |
| 2026-11-22 | F2-06 | fatto | `build/F2-06-drone-checks` | 251 passed (anche con `TEST_DATABASE_URL` esterno); `ruff`, `mypy app`, `alembic check` puliti. Branch `build/...` perché `ci/...` collide con il branch esistente `ci`. `.drone.yml` modificato su conferma utente (gate `backend-checks` + Jest in `build-react`). AZIONE UTENTE: al primo run Drone dopo il merge verificare che `backend-checks` passi e che `backend-ci`/deploy partano dopo — in attesa. Aggiunto F2-08 (ESLint). Prossimo task: F3/D0 (documentazione) |
| 2026-11-23 | D0 | fatto | `docs/D0-docs-cleanup` | 7 documenti archiviati in `docs/archive/` (incluso il vecchio `docs/README.md`), nuovo indice `docs/README.md`, `frontend/README.md` riscritto. Solo documentazione: nessuna azione richiesta su DB o server. Prossimo task: D1 (README, variabili d'ambiente, `.env.example`, setup locale) |
| 2026-11-23 | D1 | fatto | `docs/D1-foundations` | README in radice, variabili d'ambiente riscritte, modelli `env.example` (backend e frontend), `LOCAL_SETUP.md`. Solo documentazione: nessuna azione richiesta su DB o server. Prossimo task: D2 (architettura e modello dati) |
| 2026-11-23 | D2 | fatto | `docs/D2-architecture` | `ARCHITECTURE.md` e `DATA_MODEL.md` ricavati dal codice. Solo documentazione: nessuna azione richiesta su DB o server. Prossimo task: D3 (sessioni, auth, integrazioni, API) |
| 2026-11-23 | D3 | fatto | `docs/D3-domain-integrations` | `GAME_SESSIONS.md`, `AUTH.md`, `INTEGRATIONS.md`, `API.md` dal codice. Solo documentazione: nessuna azione richiesta su DB o server. Prossimo task: D4 (deploy, Android, release) |
| 2026-11-23 | F2-08 | fatto | `build/F2-08-frontend-eslint` | Causa del vecchio blocco CI trovata (Drone imposta `CI=true`, 6 warning `exhaustive-deps` → errori). ESLint completo (regole CRA + hooks), 15 `no-unused-vars` corretti, `build-react` senza `CI: false` / `DISABLE_ESLINT_PLUGIN` (confermato dall'utente). 20 test Jest verdi, `CI=true yarn build` ok. AZIONE UTENTE: al primo run Drone dopo il merge verificare che `build-react` passi — in attesa. Fase F2 completata. Prossimo task: D4 |
| 2026-11-23 | D4 | fatto | `docs/D4-operations` | `DEPLOYMENT.md`, `ANDROID.md`, `RELEASE.md` dal codice (`.drone.yml`, `cicd/`, Gradle, Capacitor). Q4 chiusa (Cloudflare Tunnel, configurazione fuori dal repository); ambiente "coll" confermato attivo e distribuito a mano. CI temporaneamente bloccata da `GITHUB_TOKEN_TESTING` scaduto: l'utente lo sistemerà a fine piano (verifiche Drone di F2-05/F2-06/F2-08 rimandate). Solo documentazione: nessuna azione richiesta su DB o server. Prossimo task: D5 |
| 2026-11-23 | D5 | fatto | `docs/D5-development` | `CONTRIBUTING.md`, `CLAUDE.md`, `docs/PRD.md` dal codice e dal piano. Solo documentazione: nessuna azione richiesta su DB o server. Fase F3 completata. Prossimo task: F4-01 (Unit of Work) |
| 2026-11-23 | F4-01 | fatto | `refactor/F4-01-unit-of-work` | Una transazione per richiesta; repository con o senza sessione; background e scheduler con transazioni proprie; `populate_existing` sui `FOR UPDATE`; 6 test nuovi, 257 test verdi, ruff e mypy puliti. Nessuna migrazione. AZIONE UTENTE (facoltativa): prova manuale di registrazione, voto e eliminazione gruppo dopo il deploy — in attesa. Prossimo task: F4-02 |
| 2026-11-25 | Piano F8/F9 | fatto | `docs/F8-F9-pipeline-plan` | Nuove fasi F8 (pipeline e deploy: 15 task da revisione di `.drone.yml` e `cicd/`) e F9 (migrazione a Woodpecker CI), decisioni Q10–Q13, ordine di esecuzione aggiornato (F8 e F9 dopo F4-01, prima di F4-02). Build v1.3.0: `bump-version` riuscito dopo il rinnovo di `GITHUB_TOKEN_TESTING`; **il deploy del backend è fallito**, da analizzare. Solo documentazione: nessuna azione richiesta su DB o server. Prossimo task: merge di F4-01, analisi del guasto del backend, poi F8-01 |
| 2026-11-25 | F1-21 | fatto | `fix/F1-21-migrations-without-jwt-secret` | Guasto del build v1.3.0 (`backend-ci`: `RuntimeError: JWT_SECRET is not set` durante `alembic upgrade head`). Controllo spostato all'avvio del server. 258 test verdi, ruff e mypy puliti. AZIONE UTENTE: nuovo build Drone dopo il merge — in attesa. Prossimo task: F8-01 |
| 2026-11-26 | F8-01 | fatto | `fix/F8-01-env-permissions-service-check` | `.env` del backend a `600`: `chmod` in `.drone.yml` prima dello `scp` (il file arriva già protetto) e in `backend-cd.sh` / `backend-cd_testing.sh`. Controllo "il servizio esiste?" sul nome completo della unit nei quattro script di deploy (prima `^boardgame` trovava anche `boardgame-frontend.service`). Verificato su un elenco di unit simulato (vecchio controllo: falso positivo per `boardgame`); i test `bats` arrivano con F8-02. Build v1.3.1 di F1-21: deploy del backend riuscito; un 500 sul login Google era un guasto DNS temporaneo della VM, non del codice. AZIONE UTENTE dopo il prossimo deploy: `stat -c '%a %U' /opt/boardgame-hub/backend/.env` → `600 boardgame` — in attesa. Prossimo task: F8-02 |
| 2026-11-26 | F8-02 | fatto | `build/F8-02-script-checks` | Nuova pipeline Drone `cicd-checks` (`shellcheck` 0.10.0 e `bats` 1.11.0, immagini con versione fissata); `backend-ci` e `react-cicd` ne dipendono. 12 test `bats` in `cicd/tests/` con `systemctl`/`sudo`/`python3`/`pip` finti: nome completo della unit, stop del servizio esistente, `.env` a `600`, deploy fermo senza `.env`, creazione della unit. I 5 test di F8-01 eseguibili su Windows falliscono sugli script vecchi; i 2 sui permessi girano solo su Linux (Drone). `shellcheck` era già quasi pulito: corretti `cd` senza virgolette e note sul `source` del venv. Script resi testabili con `DEPLOY_PATH`/`SERVICE_FILE` sovrascrivibili (stessi valori predefiniti). Nuovo `.gitattributes`: script in LF anche su Windows. AZIONE UTENTE: build Drone dopo il merge, con `cicd-checks` verde e poi le altre due pipeline — in attesa. Prossimo task: F8-03 |
| 2026-11-26 | F8-03 | fatto | `refactor/F8-03-unified-deploy-scripts` | `cicd/deploy-backend.sh` e `cicd/deploy-frontend.sh` con argomenti `<servizio> <cartella> <porta> <utente>` (validati: finiscono nella unit e nei comandi `sudo`) al posto dei quattro script separati; rimossi `backend-ci.sh` e il codice commentato delle migrazioni in `backend-cd`. Comandi per l'ambiente coll in `DEPLOYMENT.md`. 21 test `bats`: per testing e coll, backend e frontend, stessi comandi e stessa unit degli script vecchi (file di riferimento registrati da quegli script in `cicd/tests/fixtures/`); argomenti di `.drone.yml` e della documentazione invariati; argomenti mancanti o non validi rifiutati. Comportamento sul server invariato. AZIONE UTENTE: build Drone dopo il merge — in attesa. Prossimo task: F8-04 |
| 2026-11-26 | Piano F8-16 | fatto | `docs/F8-16-release-notes-plan` | Nuovo task F8-16 (note di rilascio e `CHANGELOG.md` generati dai Conventional Commits, con una sezione per pipeline e deploy e il link al build Drone, nel commit di release e nel corpo della release GitHub), da eseguire dopo F8-09; decisione Q14 (lingua e pubblico delle note). Solo documentazione: nessuna azione richiesta su DB o server. Prossimo task: F8-04 |
| 2026-11-26 | F8-04 | fatto | `build/F8-04-systemd-units` | Modelli `cicd/systemd/{backend,frontend}.service` installati a ogni deploy con `daemon-reload` (`network-online.target`, `RestartSec=5`, `NoNewPrivileges`, `PrivateTmp`, `ProtectSystem=full`); `enable` + `restart`. Gli script si copiano in `/opt/<ambiente>/deploy/<componente>/` e si eseguono da lì (non più `bash -s`), con le funzioni comuni in `deploy-lib.sh`. Backend: `.env` e Python 3.12 controllati prima di fermare il servizio. Frontend: `serve` 14.2.4 installato una volta, niente `npx`. `cicd/sudoers/boardgame-hub` con i soli comandi usati, verificato da un test. 21 test `bats`; con i vecchi comportamenti reintrodotti (unit solo se manca, nessun controllo di Python) falliscono 6 test (i 4 di aggiornamento, sudoers e Python). Primo build Drone rosso in `cicd-checks`: i comandi finti dei test avevano `#!/bin/bash`, assente nell'immagine `bats/bats` (Alpine, bash in `/usr/local/bin`); ora `#!/usr/bin/env bash`, con un test che lo controlla (22 test). AZIONE UTENTE: (1) build Drone dopo il merge e controllo delle unit; (2) poi sudoers ristretto (`sudo -l -U boardgame`, backup, `visudo -cf`, installazione), quindi un secondo build — in attesa. Prossimo task: F8-05 |
| 2026-11-26 | F7-04 | fatto | `fix/F7-04-personal-data-in-logs` | `app/log_redaction.py`: `install_log_redaction()` (chiamata in `server.py`) sostituisce la fabbrica dei record di `logging` e ripulisce messaggio, argomenti (uno per uno, il modello resta), traceback e stack: parametri `token`/`code`/`state`/... negli URL, `Bearer`, JWT, token Google, email (`[EMAIL]`). Bug trovati: il log di accesso di uvicorn scriveva in journald i token di `verify-email` e `feed.ics` e il `code` OAuth; `google_oauth_verifier.py` loggava l'intero `id_token` malformato (messaggio di google-auth), ora tolto. Policy in `docs/LOGGING.md` (nuovo); `SEQ_URL` (`http://192.168.1.169:5341`) e `SEQ_API_KEY` in `backend/env.example` e `ENVIRONMENT_VARIABLES.md`, lette da F7-01. `tests/test_log_redaction.py`, 13 test: sul codice vecchio ne falliscono 4 (uvicorn, traceback, flusso di registrazione e login, token Google). 271 test, ruff e mypy verdi. Decisione utente: F8-05 → F8-15 e F9 sospesi (Woodpecker + LXC + nginx). Nessuna azione su DB o server. Prossimo task: F7-01 |
| 2026-11-26 | F7-01 | fatto | `feat/F7-01-logging-config` | `app/logging_config.py`: `configure_logging()` al posto di `basicConfig` in `server.py` (console come prima; Seq solo con `SEQ_URL`), `shutdown_logging()` nel `lifespan` invia la coda. `seqlog` 0.4.3 valutato leggendone il codice e scartato (vedi F7-01); `SeqHandler` proprio con `httpx`: CLEF su `/ingest/clef`, coda di 10.000, gruppi da 100, timeout 5 s, errori su stderr al massimo una volta al minuto, log di `httpx` del proprio thread esclusi da Seq e dalla console (altrimenti un ciclo infinito e una riga in journald per ogni invio). Messaggi `%`-style convertiti in modelli Seq (`{Arg0}`), `extra` come proprietà, `Application`/`Environment`/`Version`/`SourceContext` su ogni evento; `uvicorn` inviato, `uvicorn.access` solo console (le richieste in F7-02); `sqlalchemy` a `WARNING`. Variabili `LOG_LEVEL`, `SEQ_URL`, `SEQ_API_KEY`, `SEQ_MIN_LEVEL`, `APP_VERSION` (`config.py`, `env.example`, `ENVIRONMENT_VARIABLES.md`, disattivate in `conftest.py`); `.drone.yml` le scrive nel `.env` del server (`SEQ_API_KEY` da segreto, `APP_VERSION=$DRONE_COMMIT_SHA`). `docs/LOGGING.md` esteso. `tests/test_logging_config.py`, 22 test senza rete (`httpx.MockTransport`); 293 test, ruff e mypy verdi. AZIONE UTENTE: creare il segreto Drone `SEQ_API_KEY` prima del build, poi controllare gli eventi in Seq — in attesa. Prossimo task: F7-02 |
| 2026-11-26 | F7-02 | fatto | `feat/F7-02-request-logging` | `app/request_logging.py`: `RequestLoggingMiddleware` ASGI puro (non `BaseHTTPMiddleware`, che esegue l'endpoint in un altro task), aggiunto dentro il CORS. Un evento `app.requests` per richiesta con `Method`, `Path` (modello della route da `scope["route"]`; senza query per i 404), `StatusCode`, `ElapsedMs`, `UserId` (da `get_current_user`, contenitore mutabile perché le dipendenze sync girano in una copia del contesto), livello per status; `/api/health` escluso. `RequestId` da `X-Request-ID` se sicuro, altrimenti generato, restituito ed esposto via CORS, aggiunto a ogni record della richiesta (fabbrica dei record). Eccezioni non gestite: un solo log `ERROR` con traceback e `RequestId`, poi lo stesso 500 in testo semplice di Starlette, ora con gli header CORS; uvicorn non le vede più (niente traceback doppio). `uvicorn.access` spento (doppione). `tests/test_request_logging.py` (16 test); 3 test di `test_unit_of_work.py` ora controllano la risposta 500 invece dell'eccezione che arrivava al client di test (il rollback resta verificato). 309 test, ruff e mypy verdi. `LOGGING.md`, `ARCHITECTURE.md`. Nessuna azione su DB o server oltre a quelle in attesa di F7-01 (Drone giù). Prossimo task: F7-03 |
| 2026-11-26 | Ambienti | piano | `docs/environments-naming-rule` | Decisione utente: regola dei nomi in `docs/ENVIRONMENTS.md` (nuovo; rimando in `CLAUDE.md` e indice): development `-dev`, testing `-test` (container e pipeline propri, solo LAN, da creare), production senza desinenza. L'ambiente `boardgame` (finora "testing") è la produzione. Registrate nel piano anche: container LXC Ubuntu 24.04 con nginx (niente Node sul server), Node 24 in CI, pnpm insieme a Vite in F6-02, APK `com.boardgame.hub`, `ENVIRONMENT=production`. Nuove decisioni aperte Q15 (branch git della produzione), Q16 (nomi DB e ruoli), Q17 (ambiente coll). Nessuna modifica al codice. Nessuna azione su DB o server. Prossimo task: F7-03 (dopo il merge di F7-02) |
| 2026-11-26 | Ambienti (2) | piano | `docs/environments-naming-rule` | Decisioni utente su Q15 (produzione da `main`, testing da `development`, avvio manuale con variabili per altri branch), Q16 (`boardgame_hub_testing` → DB del testing, DB di produzione nuovo), Q17 (coll → test in tutti i nomi). Aggiornati `docs/ENVIRONMENTS.md` e il piano; nuova domanda Q18 (il DB di produzione parte vuoto o con i dati di oggi). Nota: `TOKEN_ENCRYPTION_KEY_COLL` è la chiave usata dalla produzione, si rinomina tenendo il valore. Nessuna azione su DB o server. Prossimo task: F7-03 |
| 2026-11-26 | F7-03 | fatto | `feat/F7-03-critical-logs` | Eventi strutturati (segnaposto con nome + dizionario, valori extra in `extra`) per sessioni (chiusura con `Trigger`, spareggio, annullamento automatico e manuale), scheduler (riepilogo del giro per esito, errori per sessione), login falliti (`Reason`, `TargetUserId`, mai l'identificativo), email (`EmailType` inviata/fallita, mai l'indirizzo), import BGG (avvio, fine con contatori, errori per `BggId`, mai lo username BGG), Google Calendar (`Operation`, `StatusCode`, `Response`, disconnessioni, errori di rete senza URL), feed ICS. Tolti gli `except Exception: pass` delle email di invito (il test fallisce sul vecchio `playgroups_router.py`); niente più log con f-string. `UserId` dell'utente della richiesta su ogni record (come `RequestId`); per l'utente di cui parla l'evento `TargetUserId`, per le email `RecipientId`. Corretti due errori di F7-02: la route del feed è `/api/calendars/feed.ics` (test e documento usavano `/api/calendar/`), e l'import BGG eredita il `RequestId` (`create_task` copia il contesto). `tests/test_critical_logs.py` (16 test); 325 test, ruff e mypy verdi; `LOGGING.md` con il catalogo degli eventi. Registrata la decisione Q18 (DB di produzione vuoto). Nessuna azione su DB o server. Prossimo task: F7-06 |
| 2026-11-26 | F7-06 | fatto | `docs/F7-06-logging-docs` | Revisione finale di `docs/LOGGING.md` (scritto durante F7-01 → F7-04): introduzione aggiornata, capitolo "Come trovare cosa è andato storto" (`X-Request-ID` → Seq, journald, invii a Seq falliti), livelli, lista di controllo per aggiungere un log, query con `RequestId` e `UserId`, nota sul server di oggi che manda `Environment = 'testing'` pur essendo la produzione (fino a F8/F9). `infra/SEQ_SETUP.md`: nomi delle API key per ambiente, segreto `SEQ_API_KEY`, significato degli errori della prova. Regole dei log in `CONTRIBUTING.md` e `CLAUDE.md`; data di controllo in `ENVIRONMENT_VARIABLES.md`. F7 completa tranne F7-05 (infrastruttura: Seq attivo, manca il segreto Drone, in attesa). Nessuna azione su DB o server. Prossimo task: riscrittura di F8/F9 secondo le decisioni del 2026-11-26, oppure F4 (scelta utente) |
| 2026-11-26 | DB produzione | fatto | `docs/prod-database-setup` | Dopo la creazione del DB di produzione da parte dell'utente: `docs/database/boardgame_hub.sql` riscritto con variabili `psql` (`-v db= migrations= app=`), `\password` interattivo, `REVOKE ALL ... FROM PUBLIC`, `ALTER DEFAULT PRIVILEGES FOR ROLE`; tolto lo schema scritto a mano (superato da Alembic). Nuovo `docs/database/check_app_privileges.sql` (sola lettura: tabelle presenti, permessi mancanti su tabelle e sequenze, diritti di troppo del ruolo dell'app) e `docs/database/README.md` (ambienti, perché due ruoli, procedura). Provati su un PostgreSQL incorporato: modello + `alembic upgrade head` con il ruolo delle migrazioni → 9 tabelle, verifica a 0 righe; senza `FOR ROLE` (vecchio modello) la verifica trova 28 permessi mancanti. `ENVIRONMENTS.md` (macchine e DB), `LOCAL_SETUP.md` (ruoli `_dev`), piano (requisiti per Woodpecker, Q13). Nessuna azione su DB o server richiesta dall'agente. Prossimo task: riscrittura di F8/F9 |
| 2026-11-27 | F9-03 | fatto | `build/F9-03-woodpecker-production` | Pipeline di produzione `.woodpecker/production.yaml` (solo evento `manual`; `main`, altri branch con `DEPLOY_ANY_BRANCH=yes` senza versione/APK/release): `branch`, `shellcheck`, `bats`, `backend-checks`, `version` (`bump-version.sh prepare`, senza commit), `frontend-build` (Node 24.11), `migrate` (con `DATABASE_URL_APP`), `db-privileges` (`check_app_privileges.sql`, fallisce se manca qualcosa), `deploy-backend`, `deploy-frontend`, `build-apk` (riusa la build: F8-10), `release` (commit, tag e push solo a deploy riuscito: F8-09). Nessun `$` nel YAML (sostituzione di Woodpecker): logica in `cicd/ci/*.sh` (guard, URL del DB con password codificate, `.env` con valori tra apici e segreti obbligatori, ssh con `StrictHostKeyChecking=yes` e `cicd/known_hosts`: F8-08). CT 170: `deploy-nginx.sh` + `cicd/nginx/site.conf` (frontend statico, proxy API, `nginx -t` con ripristino della configurazione precedente), backend su `127.0.0.1` (`BIND_HOST`), controllo di salute dopo ogni riavvio (F8-05, anche per Drone). `cicd/sudoers/boardgame-hub` riscritto per il CT 170. 45 test `bats` (sudoers, segreti usati = quelli creati, ordine degli step, niente `$`), shellcheck pulito; fixture delle unit di `.104` cambiate solo nel commento. `docs/PRODUCTION.md` (nuovo). AZIONE UTENTE: chiave host del CT 170 in `cicd/known_hosts`, SHA-256 del keystore per `assetlinks.json`, sudoers e nginx sul CT 170, primo avvio — in attesa. Prossimo task: F9-04 (primo rilascio con Woodpecker) |
| 2026-11-27 | F9-03 (2) | fatto | `build/F9-03-ct170-host-key` | Chiave host del CT 170 in `cicd/known_hosts` (letta sul server dall'utente; impronta `SHA256:z0U5c1yBhZKxZBqkELdrigFO1GO/+8skvXFcM+dJP74`), con un test sul file vero. `PRODUCTION.md`: traffico Cloudflare → `cloudflared` → Nginx Proxy Manager (CT 168, `192.168.1.168`) → CT 170 porta 80 con `Host` invariato (Q10: `cloudflared` oggi sulla VM 104, poi sul CT 168, gestiti dall'utente); sul CT 170 si lavora come root da `pct enter 170`, senza sudo. `assetlinks.json` non modificato: lo SHA-256 indicato per il keystore nuovo coincide con quello del keystore vecchio, da verificare. AZIONE UTENTE: verifica del keystore, sudoers e nginx sul CT 170 (come root), primo avvio con `DEPLOY_ANY_BRANCH=yes` — in attesa. Prossimo task: F9-04 |
| 2026-11-27 | F9-04 (1) | fatto | `build/F9-04-production-assetlinks` | Keystore di produzione nuovo creato dall'utente (quello in Woodpecker era il keystore di testing): `assetlinks.json` con il suo SHA-256 per `com.boardgame.hub`, `com.boardgame.hub.testing` invariato. `ANDROID.md`: tabella dei due keystore con SHA-1 e SHA-256, client OAuth Android per `com.boardgame.hub`, reinstallazione per chi ha gli APK v1.0.1–v1.0.5. AZIONE UTENTE: client OAuth Android su Google Cloud con lo SHA-1 nuovo, primo avvio con `DEPLOY_ANY_BRANCH=yes` — in attesa. Prossimo task: F9-04 (passaggio di `cloudflared`/NPM e primo rilascio da `main`) |
| 2026-11-27 | F9-04 (2) | fatto | `build/F9-04-bgg-api-token-secret` | Segreto Woodpecker `BGG_TOKEN` rinominato `BGG_API_TOKEN`, come la variabile del backend (il primo avvio si era fermato con `secret "bgg_token" not found`, l'utente l'aveva creato con il nome dell'app). Test `bats` nuovo: un segreto copiato nel `.env` ha lo stesso nome della variabile (fallisce sul codice vecchio). `PRODUCTION.md`: regola e eccezioni. `.drone.yml` non toccato (Drone dismesso). AZIONE UTENTE: primo avvio con `DEPLOY_ANY_BRANCH=yes` — in attesa. Prossimo task: F9-04 (passaggio di `cloudflared`/NPM e primo rilascio da `main`) |
| 2026-11-28 | F9-04 (3) | fatto | `build/F9-04-bats-isolated-env` | Primo avvio: lo step `bats` falliva sul test della guardia del branch perché Woodpecker passa a ogni step le variabili dell'avvio manuale (`DEPLOY_ANY_BRANCH=yes`). `setup()` di `cicd/tests/test_helper.bash` cancella le variabili lette dagli script (`DEPLOY_*`, `CI_COMMIT_*`, `DRONE_BRANCH`, impostazioni del `.env`); verificato con le variabili della CI impostate: 47 test passano, prima uno falliva. AZIONE UTENTE: primo avvio con `DEPLOY_ANY_BRANCH=yes` — in attesa |
| 2026-11-28 | F9-04 (4) | fatto | `build/F9-04-fast-test-database` | Primo avvio: `backend-checks` oltre 10 minuti contro 69 secondi di `pytest` sul PC. Ipotesi: `fsync` del PostgreSQL di servizio a ogni commit (migliaia nella suite) sul disco del CT 105. `cicd/ci/fast_test_database.py` spegne `fsync`, `synchronous_commit` e `full_page_writes` con `ALTER SYSTEM` e reload (rifiuta un database senza `_test`, provato su pgserver); `pytest --durations=15`; test `bats` sull'ordine. AZIONE UTENTE: tempi del passo nel log al prossimo avvio — in attesa |
| 2026-11-28 | F9-04 | fatto | `docs/F9-04-production-switch` | Passaggio fatto dall'utente: tunnel Cloudflare `homelab-npm` (da dashboard) con `cloudflared` nel compose di NPM sul CT 168, route → `http://npm:80`, proxy host NPM → `192.168.1.170:80` senza SSL; vecchi record DNS eliminati, vecchio tunnel `kranather-backend` ancora presente (`Down`). Verifiche: `/api/health`, sito, login Google anche da cellulare, richieste da `192.168.1.168` nel log di nginx. VM 104 spenta (backup sul NAS), "coll" non esiste più, Drone fermo. Documentazione: `DEPLOYMENT.md` riscritto (script sul server, stato dei vecchi server, cosa resta nel repository fino a F9-05; il vecchio testo è in `git show 56dfc96:docs/DEPLOYMENT.md`), `PRODUCTION.md` (tunnel, NPM, IP reale da verificare), `ENVIRONMENTS.md` (testing da ricreare, esiti dei rinomini), README, CONTRIBUTING, commento di `deploy-lib.sh`. Q10 chiusa, F8-13 riscritto, F9-05 con i compiti dell'utente, nuovo F9-06 (client OAuth Android, schermata di consenso In production, primo rilascio da `main`). `192.168.1.104` resta solo in `.drone.yml` (non usato) e nel commento di `cicd/sudoers/boardgame-hub`: CORS di produzione già senza. Prossimo task: F9-06 o F9-05 |
| 2026-11-29 | Privacy (bozza) | fatto | `docs/privacy-policy-draft` | Richiesta utente: `docs/legal/PRIVACY_POLICY.md`, informativa in italiano e inglese con campi da completare (titolare, contatto, durate) e paragrafo Limited Use di Google; `docs/legal/README.md` con le verifiche sul codice: nome e cognome non salvati (solo email, nickname dall'email, link alla foto Google); solo cookie tecnici (`auth_token`, `localStorage` `token`, Cloudflare), niente tracciamento, quindi niente banner; terze parti caricate dal browser (Google Fonts, Unsplash, Pexels, immagini BGG, foto Google); `@react-oauth/google` e Have I Been Pwned non usati; nessuna cancellazione self-service dell'account. Proposta: pagina statica `frontend/public/privacy.html`, link in `AppFooter`, `Layout` e `AuthPage`, URL nella schermata di consenso OAuth. Prossimo task: decisioni dell'utente sulla bozza, poi la pagina |
| 2026-11-29 | Privacy (pagina) | fatto | `feat/privacy-page` | Informativa completata con i valori dell'utente (contatto `support@kranather.eu`, sessione 24 h, log circa 14 giorni, cancellazione entro 30 giorni; restano da scrivere a mano la data italiana e il nome inglese). `frontend/public/privacy.html` generata dal testo (IT/EN, nessuna risorsa esterna), `PRIVACY_POLICY_URL` in `src/lib/legal.js`, link in `AppFooter`, `Layout` e `AuthPage`, test Jest sulla pagina; tolto `@react-oauth/google` (mai importato). `PRODUCTION.md`: durata dei log (journald, nginx, NPM, Seq: 14 giorni, configurati dall'utente). `ANDROID.md`: client Android di produzione e scope della schermata di consenso. Nuovi F6-06 (cancellazione dell'account dalle impostazioni) e F6-07 (font e immagini in locale, facoltativo). AZIONE UTENTE: dopo il deploy, URL dell'informativa nella schermata di consenso e pubblicazione In production (F9-06). Prossimo task: F9-06 |
| 2026-11-29 | F6-05 | annullato | `refactor/F6-05-remove-hibp` | Decisione utente: controllo HaveIBeenPwned rimosso invece che riattivato. Tolti `is_password_pwned` (e gli import `hashlib`, `httpx`), il blocco commentato di `auth_router.py`, `HAVEIBEENPWNED_URL` da `config.py`, `conftest.py`, `write-backend-env.sh` e `test_helper.bash`, e i riferimenti in `ENVIRONMENT_VARIABLES.md`, `AUTH.md`, `PRD.md`, `legal/README.md`. `.drone.yml` non toccato (F9-05). Al prossimo deploy la variabile sparisce dal `.env` di produzione. Nota: l'import della collezione BGG resta (endpoint `import-collection/start`, `status`, `acknowledge`); F4-06 riguarda solo il vecchio `POST /bgg/import-collection` sincrono, non usato dal frontend |
| 2026-11-29 | F4-06 (1) | fatto | `refactor/F4-06-remove-sync-bgg-import` | Decisione utente: rimosso l'import sincrono `POST /api/bgg/import-collection`, con `_parse_collection_item` e `CollectionImportResponse` che usava solo lui. Il frontend usa il job asincrono (`start`, `status`, `acknowledge`) dal 2026-03-28 (`4110a2d`, tutti gli APK da v0.1.0): nessuna app installata lo chiama. Nessun test nuovo: non si testa ciò che non esiste più. nginx: timeout di 300 s invariato, perché ricerca e import di un gioco ritentano fino a circa 95 s; cambiato solo il commento (anche nella fixture). Docs: `API.md`, `INTEGRATIONS.md`, `BGG_API_SETUP.md`, `PRODUCTION.md`. Resta aperta la parte di F4-06 sui job persistiti |
| 2026-11-29 | Riordino del piano | fatto | `docs/plan-cleanup` | Spuntati i task già fatti in F9-03 o dall'utente: F8-05 (controllo di salute), F8-08 (`known_hosts`), F8-10 (una sola build React), F8-12 (un workflow alla volta), F7-05 (Seq), F9-01 e F9-02 (Woodpecker); F8-15 superato dalla pipeline di produzione. F8-09 diviso tra fatto (clone completo, versione senza push, tag solo a deploy riuscito) e da fare (`HEAD` = `origin/main`, regola del major, `git push --atomic`, test `bats`: verificato su `bump-version.sh` e `version.sh`). F8-06, F8-07, F8-11 riscritti per Woodpecker e il CT 170; F8-16 con le variabili di Woodpecker; regole di F8 senza Drone. Nuovo F9-07 (ambiente testing). Nuovo ordine di esecuzione: F9-06, F9-05, F4-02/F5-12/F5-13, F8 rimasti, F9-07, resto di F4 e F5, F6. Solo documentazione. Prossimo task: F9-06 |
| 2026-11-29 | F9-06 (1) | fatto | `docs/F9-06-consent-screen-published` | Schermata di consenso OAuth pubblicata dall'utente (Testing → In production): il login Google è aperto a tutti, i refresh token non scadono più dopo 7 giorni. Prerequisiti di F9-06 completi (client Android, informativa, consenso). Resta: merge `development` → `main` e pipeline completa |
| 2026-11-29 | F9-06 | fatto | `docs/F9-06-first-release` | Primo rilascio da `main` fatto dall'utente: v1.4.0 con deploy, APK firmato nella release GitHub, tag. Login web e Android verificati; la foto profilo nell'app si è risolta da sola (nessuna modifica, commit `revert/android-avatar-referrer` già in `development`). Solo documentazione. Nessuna azione richiesta su DB o server. Prossimo task: F9-05 (parte del repository) |
| 2026-11-29 | F9-05 | fatto | `chore/F9-05-remove-drone` | Parte del repository. Tolti `.drone.yml`, `cicd/deploy-frontend.sh`, `cicd/systemd/frontend.service` e le fixture `boardgame-frontend.*` e `boardgame-coll*`. `deploy_scripts.bats` ora prova solo il backend di produzione (primo deploy, aggiornamento, unit, sudo, argomenti, `.env`, nome completo della unit) senza `coll`, frontend con `serve` e controlli sul testo di `.drone.yml`; `ENV_TESTING_BACKEND` → `ENV_BACKEND`; tolti il finto `npm` e `DRONE_BRANCH` (anche da `bump-version.sh`). `BIND_HOST` predefinito di `deploy-lib.sh`: `127.0.0.1` (prima `0.0.0.0`; la pipeline lo passava già). Commento sulla VM 104 tolto da `cicd/sudoers/boardgame-hub`: il file sul CT 170 non cambia. Riferimenti a Drone aggiornati in `CLAUDE.md`, `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `DEPLOYMENT.md`, `ENVIRONMENTS.md`, `ENVIRONMENT_VARIABLES.md`, `LOCAL_SETUP.md`, `LOGGING.md`, `database/README.md`, `frontend/README.md` e nei commenti del codice; `RELEASE.md` e `ANDROID.md` riscritti sulla pipeline di produzione (versione in due tempi, APK `boardgame-hub-v<versione>.apk`, build senza ricompilare React). Nessun test nuovo: non si testa ciò che non esiste più. AZIONE UTENTE: pulizia di Drone sul CT 105, eliminazione del vecchio tunnel `kranather-backend` e (tra qualche settimana) della VM 104 — in attesa. Prossimo task: F4-02 |
| 2026-11-29 | F4-02 | fatto | `fix/F4-02-jsonb-locks` | Tutti i read-modify-write su JSONB prendono `SELECT ... FOR UPDATE` con `populate_existing`: gruppi (inviti, accettazione invito, membri, ruolo, colore, eliminazione), sessioni (aggiornamento, annullamento, spareggio, auto-declino, chiusura, risposta del partecipante, opzioni dei poll; voti e ritiro lo avevano già), libreria (aggiunta e rimozione di giochi). `_get_or_404` dei gruppi con `for_update`. `tests/test_jsonb_locks.py` (8 test): copia vecchia nella sessione della richiesta con un altro commit nel mezzo, e secondo scrittore che aspetta il primo; tutti e 8 falliscono sul codice vecchio (un test che passava anche prima è stato tolto). 333 test, ruff e mypy verdi. `ARCHITECTURE.md` aggiornato. Effetto: chi modifica la stessa riga aspetta la fine della transazione dell'altro. Nessuna migrazione. Nessuna azione richiesta su DB o server. Prossimo task: F5-12 |
| 2026-11-29 | F5-12 | fatto | `fix/F5-12-lost-invites` | Il menu delle notifiche carica le ultime 100 (non solo le non lette) e mostra quelle non lette più gli inviti a un gruppo senza risposta, anche letti (`dropdownNotifications` in `src/lib/notifications.js`); "Mark all read" segna come lette ma lascia gli inviti con Accetta/Rifiuta, il contatore conta le voci mostrate. `NotificationsHistoryPage` mostra Accetta/Rifiuta sugli inviti pendenti e l'etichetta Accepted/Declined su quelli risposti (`inviteAnswerLabel`). Gli errori di `invite-response` compaiono come toast (`inviteResponseErrorMessage`: 404 invito non più valido, 409 già risposto, altro generico); dopo ogni risposta, anche in errore, l'elenco si ricarica. 12 test Jest nuovi sulle funzioni (non esistevano prima); 29 test e `CI=true yarn build` verdi. Nessun test del componente: il frontend non ha test di rendering. Limite noto: un invito di un gruppo poi eliminato resta nel menu con l'errore 404, perché l'eliminazione del gruppo non toglie le notifiche (da valutare in un task a parte). Nessuna modifica al backend. Nessuna azione richiesta su DB o server; prova manuale facoltativa dopo il deploy: invita un utente, "Mark all read", l'invito resta e si può accettare. Prossimo task: F5-13 |
| 2026-11-29 | F5-13 | fatto | `fix/F5-13-group-color` | `PlayGroupDetailPage` e `CreateSessionPage` univano membro e profilo con `{ ...m, ...profilo }`, e il `preferred_color` globale copriva quello del gruppo. Nuova `mergeMemberProfile` in `src/lib/members.js`: colore di gruppo, poi globale, poi `null`; gli altri campi come prima. 4 test Jest (falliscono senza la funzione: il primo verifica che il colore di gruppo vinca); 33 test e `CI=true yarn build` verdi. Nessuna modifica al backend. Nessuna azione richiesta su DB o server; prova manuale facoltativa: in un gruppo scegli un colore diverso dal globale e controlla la pagina del gruppo e la creazione di una sessione. Prossimo task: F8-09 (residui), come da ordine del piano |
| 2026-11-29 | F8-09 | fatto | `fix/F8-09-bump-version` | Residui di F8-09 in `cicd/bump-version.sh`: `prepare` si ferma se `HEAD` non è l'ultimo commit di `origin/<branch>` (messaggio chiaro, prima del deploy); major solo con `!` nell'oggetto o `BREAKING CHANGE:`/`BREAKING-CHANGE:` a inizio riga del corpo (prima bastava la frase ovunque); `feat`/`fix`/`perf`/`refactor` contano solo nell'oggetto (prima anche in una riga del corpo); commit e tag con un solo `git push --atomic`. La versione si legge e si scrive con `sed`, non più con `node`, perché l'immagine `bats/bats` non lo ha; lo step `bats` installa `git`. Nuovo `cicd/tests/bump_version.bats` (16 test su un repository temporaneo con origin locale): 5 falliscono sul vecchio script (BREAKING-CHANGE, frase nel corpo, riga del corpo, HEAD indietro, tag già su origin). `test_helper.bash`: `setup()` chiama `common_setup()`, così un file `.bats` può avere un setup proprio. 53 test `bats` verdi in locale; `shellcheck` non eseguito qui (lo fa la pipeline). `RELEASE.md` e `PRODUCTION.md` aggiornati. Nota: `npx bats` ha contattato il registro npm come nelle esecuzioni precedenti. Nessuna azione richiesta su DB o server; al prossimo avvio della pipeline controlla che lo step `bats` installi `git` (`apk add`) e passi. Prossimo task: F8-13 (F8-07 aspetta la risposta a Q12: dove e quanti backup del DB) |
| 2026-11-29 | F8-07 | fatto | `feat/F8-07-pre-migration-backup` | Decisione Q12 dell'utente. Due step nuovi prima di `migrate` in `.woodpecker/production.yaml`: `db-backup` (`cicd/ci/db-backup.sh`, immagine `postgres:15`: `pg_dump -Fc` in rete come `boardgame_hub_migrations`, verifica con `pg_restore --list`, file in `db-backup/` modo 600, scartato se vuoto o illeggibile) e `db-backup-store` (`cicd/ci/db-backup-store.sh`, `alpine:3.20`: `rsync` sul CT 170 in `/opt/boardgame-hub/backups/` con la chiave `SSH_KEY_DEPLOY` e `known_hosts` rigoroso, cartella 700, file 600, confronto `sha256`, poi cancella i dump oltre gli ultimi 5 e solo quelli con il nome atteso; `BACKUP_KEEP`; cancella la copia locale). Se uno dei due fallisce la pipeline si ferma prima di `migrate`. `db-backup/` in `.gitignore`. 13 test `bats` in `cicd/tests/db_backup.bats` (rotazione eseguita davvero su una cartella finta, `BACKUP_KEEP`, copia diversa dall'originale, nessun dump o due dump, `known_hosts`, ordine degli step e segreti), fake `pg_dump`/`pg_restore` e `ssh`/`rsync` che possono agire in `test_helper.bash`; ordine degli step aggiornato nel test esistente. 66 test `bats` verdi in locale (i controlli sui modi 600/700 solo su Linux: in locale su NTFS sono saltati, girano nella pipeline). `PRODUCTION.md`: step, segreti, sezione "Backup del database prima delle migrazioni" con ripristino (prova su un DB a parte, poi sostituzione), problemi comuni. Nessun segreto nuovo. AZIONE UTENTE: pre-controllo di sola lettura e primo avvio — in attesa. Prossimo task: F8-13 |
| 2026-11-29 | F8-13 | fatto | `feat/F8-13-real-client-ip` | `cicd/nginx/site.conf`: `set_real_ip_from @TRUSTED_PROXY@` (NPM, `192.168.1.168`, un solo indirizzo) e `real_ip_header CF-Connecting-IP`; `X-Forwarded-For $remote_addr` verso il backend al posto di `$proxy_add_x_forwarded_for` (non si accoda più a quello del client). `deploy-nginx.sh` ha un sesto argomento `<ip_proxy>` (solo un IPv4, niente reti), passato da `remote-deploy.sh` dalla variabile `TRUSTED_PROXY` dello step `deploy-frontend`. Unit di uvicorn con `--proxy-headers --forwarded-allow-ips 127.0.0.1` (erano già i valori predefiniti, ora espliciti). 4 test `bats` nuovi (solo NPM fidato, `X-Forwarded-For` non accodato, indirizzi non validi rifiutati, flag della unit) e fixture aggiornate; 70 test `bats` verdi. Non fatto, deciso: l'IP non va nei log di Seq finché l'informativa privacy non lo elenca tra i log tecnici (oggi no); `allow`/`deny` sulla porta 80 non funzionano dopo `real_ip` (confrontano l'IP dell'utente): al posto di quello, firewall del CT, a scelta dell'utente. Non provato: nginx non è eseguibile qui, quindi `nginx -t` e il comportamento reale li vede il deploy; la parte uvicorn non ha un test (lo farà F4-11 con il rate limit). `PRODUCTION.md` aggiornato con la verifica. AZIONE UTENTE: deploy (la pipeline applica `nginx -t`) e controllo del log di accesso dal telefono senza Wi-Fi — in attesa. Prossimo task: F8-11 |
| 2026-11-29 | F8-11 (1) | fatto | `build/F8-11-pin-images` | `mingc/android-build-box:latest` → `mingc/android-build-box@sha256:47a26138...` in `.woodpecker/production.yaml`. Tag letti su Docker Hub (una richiesta GET, con il permesso dell'utente): `latest`, `master` e `nightly` puntano allo stesso digest, ultimo aggiornamento 2026-08-10 (5,94 GB, solo amd64); il tag numerato più recente, `1.29.0`, è dell'aprile 2025 e più vecchio, quindi non è un'alternativa sicura (non verificato se ha JDK 21 e SDK 36 come richiede Capacitor 8). Il digest coincide con la `latest` in uso al rilascio v1.4.0 (28-29 novembre, dopo il 10 agosto). Nuovo test `bats`: ogni immagine ha un digest o un tag numerato, mai `latest`, `master`, `nightly` o niente. Resta aperta la cache di pip e yarn (serve il repository *trusted* in Woodpecker e una misura prima e dopo: AZIONE UTENTE) e l'aggiornamento periodico dell'immagine. Nessuna azione richiesta su DB o server. Prossimo task: F8-06 |
| 2026-11-29 | F8-06 | annullato | `docs/F8-06-not-needed` | Decisione utente: non necessario. Disservizio accettabile: fino a 5 minuti a rilascio, in casi gravi anche 2 giorni. Oggi il backend resta fermo durante `pip install` (stima 20-60 s, non misurata) e la copia del frontend può dare per pochi secondi una pagina bianca: entrambi accettati. Non si fa neanche la versione ridotta proposta (`pip install` prima dell'arresto, copia del frontend in due passaggi). Rollback: nuovo avvio della pipeline su un commit vecchio con `DEPLOY_ANY_BRANCH=yes`. Testo del task conservato nel piano. Solo documentazione. Nessuna azione richiesta su DB o server. Prossimo task: F8-16 (aspetta Q14) |
| 2026-11-29 | F8-16 | fatto | `feat/F8-16-release-notes` | Decisioni Q14 dell'utente: note per chi usa l'app e per chi sviluppa; parte utenti solo dalle righe `Nota: ...` del corpo dei commit; niente pagina nell'app. Nuovi `cicd/commit-rules.sh` (regole condivise, ora usate anche da `bump-version.sh`: salto di versione e note non possono divergere) e `cicd/release-notes.sh` (sezioni Modifiche incompatibili, Novità, Correzioni, Prestazioni, Refactor, Pipeline e deploy; esclusi docs/test/style/chore/revert, `chore(release)` e merge; riga del build con `CI_PIPELINE_NUMBER`/`CI_PIPELINE_URL`/`CI_COMMIT_SHA`; link ai commit da `CI_REPO`; `--heading-level`). `bump-version.sh prepare` scrive `.release-notes.md` e aggiunge la sezione in cima a `CHANGELOG.md`; `publish` la committa con la versione nel push atomico. `github-release.sh` usa le note come testo, JSON con `jq --rawfile`, e si ferma se mancano. `CHANGELOG.md` iniziale ricostruito dai tag v1.1.3 → v1.4.0. Lo step `bats` installa anche `jq`. Test: `release_notes.bats` (17) e 3 nuovi in `bump_version.bats`; 91 test `bats` verdi in locale, quello del JSON della release saltato qui (manca `jq`, gira nella pipeline). Nota: un commit poi annullato da un `revert` resta nelle note (il `revert` è escluso). Docs: `RELEASE.md` (sezione Note di rilascio), `CONTRIBUTING.md` (riga `Nota:`). AZIONE UTENTE: al prossimo rilascio controlla il testo della release su GitHub e la sezione nuova in `CHANGELOG.md` — in attesa. Prossimo task: F8-14 (aspetta Q11) |
| 2026-11-29 | F8-14 | annullato | `docs/F8-14-not-needed` | Decisione utente: le notifiche dei build falliti non interessano; l'esito della pipeline si guarda in Woodpecker. Q11 chiusa. F8 completa (F8-11 resta aperto solo per la cache di pip e yarn). Solo documentazione. Nessuna azione richiesta su DB o server. Prossimo task: F9-07 quando l'utente crea il CT del testing, altrimenti il resto di F4 (F4-03) |
| 2026-11-29 | F8-11 (2) | annullato | `docs/F8-11-no-cache` | Decisione utente: la cache di pip e yarn su un volume dell'agent non si fa. Risparmio stimato di qualche minuto per rilascio, non misurato; costi: repository *trusted* in Woodpecker (i volumi lo richiedono), pulizia periodica della cache, errori più oscuri se si corrompe. Con rilasci manuali e poco frequenti non conviene. F8-11 chiuso con la sola parte delle immagini fissate (F8-11 (1)). F8 completa. Solo documentazione. Nessuna azione richiesta su DB o server. Prossimo task: F4-03 (F9-07 quando l'utente crea il CT del testing) |
| 2026-11-30 | F8-16 (2) | fatto | `build/F8-16-shellcheck-fixes` | Il primo avvio della pipeline su `main` dopo F8-07…F8-16 si è fermato allo step `shellcheck` (avvisi accumulati in quei task: `shellcheck` non era stato eseguito in locale). Corretti: SC2016 sui backtick di Markdown in `release-notes.sh` e sui testi letterali di `release_notes.bats` (disattivato riga per riga, con il motivo), SC1083 in `bump_version.bats` (`"v1.3.0^{commit}"` tra virgolette), SC2030/SC2031 in `bump_version.bats` e `release_notes.bats` (disattivati per file come in `production_pipeline.bats`), SC2012 in `db_backup.bats` (nomi creati dal test). Verificato in locale con `shellcheck` 0.10.0 (pacchetto PyPI `shellcheck-py`, la stessa versione della pipeline, scaricato con il permesso dell'utente in un venv fuori dal repository): esce 1 su `development`, 0 con le correzioni; 91 test `bats` verdi. D'ora in poi `shellcheck` si esegue in locale prima di consegnare un task che tocca `cicd/`. Nessuna azione su DB o server oltre al nuovo avvio della pipeline |
| 2026-11-30 | F8-16 (3) | fatto | `build/F8-16-bats-ci-variables` | Secondo avvio su `main`: lo step `bats` falliva sul test "without CI variables and repository the notes still work", perché Woodpecker passa a ogni step `CI_PIPELINE_NUMBER`, `CI_PIPELINE_URL` e `CI_REPO`, che `common_setup` non cancellava (stesso errore di F9-04 (3)). `common_setup` ora cancella tutte le variabili `CI_*` in un colpo (`unset "${!CI_@}"`), più quelle lette dagli script nuovi (`REPO_URL`, `RELEASE_DATE`, `BACKUP_KEEP`, `TRUSTED_PROXY`, `GITHUB_TOKEN`). Riprodotto in locale con le variabili della CI impostate (1 test fallisce prima, 0 dopo); 91 test `bats` verdi con e senza quelle variabili; `shellcheck` pulito. D'ora in poi i test `bats` si provano in locale anche con le variabili di Woodpecker impostate. Nessuna azione su DB o server oltre al nuovo avvio della pipeline |
| 2026-11-30 | F8-17 | fatto | `build/F8-17-quiet-apk-build` | Due avvii su `main` (pipeline 10 e 11) uccisi durante `build-apk`: nel log dell'agent `database is locked` su report_health ed extend, poi `queue: task expired`; nel server `database is locked` per circa 30 s; step `build-apk` senza log. Causa: SQLite di Woodpecker (CT 105, Woodpecker 3.21.0, già con le correzioni #7264 e #7503) bloccato mentre Gradle satura lo stesso disco lento. Escluse: RAM (nessun OOM), timeout (60 min), disco pieno (17 GB liberi), riavvii dei container. Utente: `WOODPECKER_DATABASE_DATASOURCE=/var/lib/woodpecker/woodpecker.sqlite?_busy_timeout=30000&_journal_mode=WAL` (backup `woodpecker.sqlite.bak-2026-11-30`); l'assenza dei file `-wal`/`-shm` a server fermo non prova che WAL sia spento (Woodpecker chiude le connessioni inattive dopo 3 s). Repository: `build-apk.sh` con `quietly` (output di `npx cap sync` e Gradle in un file, una riga per comando, ultime `BUILD_LOG_TAIL`=200 righe se fallisce), Gradle con `--console=plain`. Nuovo `cicd/tests/build_apk.bats` (4 test, 3 falliscono sul vecchio script); 95 test `bats` verdi anche con le variabili di Woodpecker; `shellcheck` pulito. Docs: `ANDROID.md`, `PRODUCTION.md` (problemi comuni). Ricerca sulla documentazione e sul codice di Woodpecker e del driver SQLite fatta con il permesso dell'utente. AZIONE UTENTE: nuovo avvio su `main` per pubblicare v1.5.0 (release, tag, APK) — in attesa. Prossimo task: F4-11 dopo la verifica dell'IP (F8-13) |
