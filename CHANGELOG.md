# Changelog

Una sezione per versione, la più recente in alto, scritta dalla pipeline al rilascio (cicd/release-notes.sh, docs/RELEASE.md). Le versioni fino a v1.4.0 sono state ricostruite dai tag il 2026-11-29: non hanno righe per gli utenti né il numero del build.

## v1.7.0 — 2026-12-09

### Per chi usa l'app

- nella libreria le immagini dei giochi compaiono subito in versione leggera e poi diventano nitide; per i giochi già in libreria serve rifare l'import della collezione BGG.
- la foto del profilo Google si aggiorna a ogni accesso e, se non si carica, al suo posto compare l'iniziale del nome.
- nell'app Android e sugli smartphone il cestino per togliere un gioco dalla libreria ora si vede sempre.
- nella libreria il filtro dei giocatori mostra solo i giochi che si giocano con quel numero, e l'interruttore "Solo Best" lascia quelli migliori secondo BoardGameGeek.
- dalle impostazioni ora si può svuotare tutta la libreria dei giochi, dopo una conferma.

### Per chi sviluppa

Build: [Woodpecker #32](https://cicd.lan.kranather.eu/repos/1/pipeline/32) · commit [f794d99](https://github.com/kranather/Bgg.Test.Ai/commit/f794d9962962d622ac595b06deb81024d596fb1f) · 2026-12-09

#### Novità

- **library**: BGG thumbnails for lists and a light library grid ([dbdad75](https://github.com/kranather/Bgg.Test.Ai/commit/dbdad754b3780626ae5ae9ce88d4f526dc90ba33))
- **library**: players filter with a "Best only" switch ([88a9044](https://github.com/kranather/Bgg.Test.Ai/commit/88a90447986da39b153c764840c033a3ea19bc49))
- **library**: clear the whole library from Settings ([c363215](https://github.com/kranather/Bgg.Test.Ai/commit/c363215f53f97babe055853d4d28e0fd9b237862))

#### Correzioni

- **avatar**: keep the Google photo up to date and fall back to the initial ([a520bfa](https://github.com/kranather/Bgg.Test.Ai/commit/a520bfabe1d994e057e8fee0b21f84ec857a20b5))
- **library**: show the remove button on touch screens ([456ab92](https://github.com/kranather/Bgg.Test.Ai/commit/456ab9296ad97e8a64be5ffc17a695c1d285a551))

#### Refactor

- remove manual game creation ([e71b5b8](https://github.com/kranather/Bgg.Test.Ai/commit/e71b5b88a712a95632159c8fd4560afae4d976b7))

## v1.6.0 — 2026-12-04

### Per chi usa l'app

- quando la sessione scade o viene chiusa da un altro dispositivo, l'app riporta al login invece di mostrare errori, e i messaggi d'errore sui dati inseriti sono leggibili.
- l'accesso con Google non chiede più ogni volta i permessi, e l'app ti tiene connesso per 30 giorni dall'ultima apertura. Dalle impostazioni puoi uscire da tutti i dispositivi.
- se il server si riavvia durante l'import della collezione BGG, l'app lo dice e si può rilanciare; i giochi già importati restano.
- le pagine dei gruppi e delle sessioni si aprono più velocemente.
- se un collegamento a Google non è più leggibile, basta collegarlo di nuovo; il resto dell'app continua a funzionare.
- nella libreria puoi nascondere un gioco dalle proposte quando crei una sessione.
- dalle impostazioni si può cancellare il proprio account e tutti i propri dati.
- se l'email di verifica non arriva, si può chiederne una nuova con un pulsante.
- dopo troppi tentativi di accesso, registrazione o invito l'app chiede di attendere qualche minuto.

### Per chi sviluppa

Build: [Woodpecker #28](https://cicd.lan.kranather.eu/repos/1/pipeline/28) · commit [623fb31](https://github.com/kranather/Bgg.Test.Ai/commit/623fb31ef9a6d156bf703ebdad8159b932da4785) · 2026-12-04

#### Novità

- **backend**: REGISTRATION_ENABLED closes the register endpoint ([c72a560](https://github.com/kranather/Bgg.Test.Ai/commit/c72a560d7e433095e2f6b35a3c0d9d293a6425fc))
- **frontend**: serve the fonts and the images from the app ([95686e1](https://github.com/kranather/Bgg.Test.Ai/commit/95686e1629cff3cab0628717dca46eebc8072383))
- **frontend**: translate the dashboard, landing page and the rest ([95ca0a1](https://github.com/kranather/Bgg.Test.Ai/commit/95ca0a1c9f533d42e39c1deabc4513fbce7d79e0))
- **frontend**: translate the library ([082f2d7](https://github.com/kranather/Bgg.Test.Ai/commit/082f2d72b293c77e362493e7b20259d5cc720551))
- **frontend**: translate the session creation wizard ([08927bc](https://github.com/kranather/Bgg.Test.Ai/commit/08927bc0edc29a457ec2977d3259597b768a1d3a))
- **frontend**: translate the sessions list, calendar and detail ([d6cec88](https://github.com/kranather/Bgg.Test.Ai/commit/d6cec8823be16c504167f3c9f7d2798eaaca0527))
- **frontend**: translate the groups pages ([8a4a96b](https://github.com/kranather/Bgg.Test.Ai/commit/8a4a96b1304c2f36357a1d6d18882f23006ba266))
- **frontend**: translate sign-in, settings and the footer ([fe0e83f](https://github.com/kranather/Bgg.Test.Ai/commit/fe0e83f03147eb4a7915c8a6ce8e5b1ae4240c93))
- **frontend**: add i18n with English as the reference language ([f66462f](https://github.com/kranather/Bgg.Test.Ai/commit/f66462f53112010cf2ed415b39de22335a7fc91d))
- show the editions of a game as one entry when choosing a game ([116f7f9](https://github.com/kranather/Bgg.Test.Ai/commit/116f7f977a1c3102a04e8ddbe3b5e1ab9a079a24))
- **frontend**: read server data through TanStack Query ([edaacdb](https://github.com/kranather/Bgg.Test.Ai/commit/edaacdb41011c566af695252c0f0b8515eee4b94))
- **auth**: consent once, 30-day sessions renewed at start, sign out everywhere ([1f948b9](https://github.com/kranather/Bgg.Test.Ai/commit/1f948b9bdd4053be3178fcac6623382d145fc556))
- **bgg**: keep the state of the collection import in the database ([2b87ffa](https://github.com/kranather/Bgg.Test.Ai/commit/2b87ffa119e67902aa49eeaaa1744f3a1db0b7d0))
- **db**: look games up by an indexed normalized name for the deduplication ([147aeca](https://github.com/kranather/Bgg.Test.Ai/commit/147aeca0999c614a37dc7977034d00c40555ec49))
- **db**: drop the legacy column gamesessions.date_options ([3e22f5e](https://github.com/kranather/Bgg.Test.Ai/commit/3e22f5ecd902e3bc8ded434b9534bd7ce7d68553))
- **db**: use a date for the token expiry and a uuid with a foreign key for the favourite group ([410165e](https://github.com/kranather/Bgg.Test.Ai/commit/410165e2d4d430b97ca113c2d29483f4b84f019b))
- **db**: add indexes for the sessions of a group, the scheduler and notifications ([8d49e9a](https://github.com/kranather/Bgg.Test.Ai/commit/8d49e9aa6ac533421df2057bc4f5afcd5f812a1e))
- **db**: add GIN indexes on the JSONB lists searched with @> ([e1063aa](https://github.com/kranather/Bgg.Test.Ai/commit/e1063aa809b57527faaaf2b60e4d5b07d31ba754))
- **db**: add the missing foreign keys ([8580cdd](https://github.com/kranather/Bgg.Test.Ai/commit/8580cdd9f8c288aaa7855b19a2de797ece0fd5ce))
- **api**: put member and participant profiles in group and session responses ([c74f505](https://github.com/kranather/Bgg.Test.Ai/commit/c74f5059992cb3b49bb07569b8756e5fc38a5e1c))
- **library**: let users hide a game from the sessions they create ([56153f1](https://github.com/kranather/Bgg.Test.Ai/commit/56153f1ac556baa1e24d4a71d1aaa23fcb47e9d1))
- **auth**: require a custom header on cookie-authenticated writes (CSRF) ([66b73b2](https://github.com/kranather/Bgg.Test.Ai/commit/66b73b20534842cf54734258b7008f91cdf83252))
- **users**: let users delete their account and all their data ([c266a38](https://github.com/kranather/Bgg.Test.Ai/commit/c266a3834b4190d8c95a0674ac25fcf172d3d492))
- **auth**: let users ask for a new verification email ([c3c8753](https://github.com/kranather/Bgg.Test.Ai/commit/c3c8753fb545a704d293b11ffd721cbba9fe5c8b))
- **auth**: rate limit login, register, resend-verification and direct-invite ([a2c8640](https://github.com/kranather/Bgg.Test.Ai/commit/a2c86401fdf6090529effa06738d243f836fc94a))

#### Correzioni

- **frontend**: give the page tests 30 seconds on the CI ([e79a52e](https://github.com/kranather/Bgg.Test.Ai/commit/e79a52ef5b93e5994db7ea452692a9444090c892))
- **backend**: grant the app role the group tables and every later table ([7cc4a66](https://github.com/kranather/Bgg.Test.Ai/commit/7cc4a66d941797eeebf4b1ccb97269e172beb42a))
- **backend**: minor cleanups of the review (sort order, LIKE wildcards, invite code) ([c5a38df](https://github.com/kranather/Bgg.Test.Ai/commit/c5a38dff4b86e485423a85b364e578c8a1c177ac))
- **auth**: treat a Google token that cannot be decrypted as missing ([9d3c529](https://github.com/kranather/Bgg.Test.Ai/commit/9d3c529095ab76e43b6eba3592ca40a7d0c906af))
- **email**: send emails in a thread so they do not block the event loop ([20d4ed0](https://github.com/kranather/Bgg.Test.Ai/commit/20d4ed0a17c0f7f0944c699c36224ea7e3f89054))
- **auth**: create Google users with one shared function and a valid nickname ([14f35b6](https://github.com/kranather/Bgg.Test.Ai/commit/14f35b694a873e734f20ddfb4f3161a19d217f83))

#### Prestazioni

- **frontend**: read members and participants from the responses, not one request each ([4ade932](https://github.com/kranather/Bgg.Test.Ai/commit/4ade9321eb2856ad72ea4b07fee561a03ab8e18f))

#### Refactor

- **auth**: the web keeps its session in the HttpOnly cookie only ([9e3dea4](https://github.com/kranather/Bgg.Test.Ai/commit/9e3dea4a8724df406263ad2a0f862362ee66956d))
- **frontend**: convert the pages, App and index to TypeScript ([8d95e2a](https://github.com/kranather/Bgg.Test.Ai/commit/8d95e2a9994d19d7a6a3b692f5f1eab6538bdd2d))
- **frontend**: convert the components to TypeScript ([0d387a4](https://github.com/kranather/Bgg.Test.Ai/commit/0d387a40c8303ad729ccc1e903b2fd3bfd825a78))
- **frontend**: convert the shadcn ui components to TypeScript ([80662c5](https://github.com/kranather/Bgg.Test.Ai/commit/80662c584925c4efbde50f3e7c0271554ba09dee))
- **frontend**: convert helpers and AuthContext to TypeScript ([77ead0f](https://github.com/kranather/Bgg.Test.Ai/commit/77ead0f0b49d26ed1b0401953269c084d505f2b4))
- **frontend**: add TypeScript and convert src/lib ([cabab55](https://github.com/kranather/Bgg.Test.Ai/commit/cabab556d44aa2910693361a1df00bff582e456a))
- **backend**: the polls of a session become tables ([63ccb23](https://github.com/kranather/Bgg.Test.Ai/commit/63ccb2347979a34c1952a0c1cf016f65e22a5dd4))
- **backend**: the participants of a session become a table ([639cbad](https://github.com/kranather/Bgg.Test.Ai/commit/639cbadd6defc3111eca15bab79dc7aad8b07ccd))
- **backend**: members and invitations of a group become tables ([4dd6f1c](https://github.com/kranather/Bgg.Test.Ai/commit/4dd6f1c196b5a858320ab90e411bc0049c2f0949))
- **frontend**: split the library page into a hook and one component per block ([0b35a48](https://github.com/kranather/Bgg.Test.Ai/commit/0b35a48d81454589b2a1b01e4fa37fba7f4c25c0))
- **frontend**: split the session detail page into a hook and one component per section ([031d4f5](https://github.com/kranather/Bgg.Test.Ai/commit/031d4f55c3282ed8da29b243ddbc261714a78ade))
- **frontend**: split the session creation wizard into a hook and one component per step ([41ebbb4](https://github.com/kranather/Bgg.Test.Ai/commit/41ebbb46e0c8494de97cf26631c01ff3f1ebf08e))
- **frontend**: keep the session statuses in one module ([45bc995](https://github.com/kranather/Bgg.Test.Ai/commit/45bc995f4d12d8f7a3460e175fa62d88d0adda22))
- **frontend**: one API client, back to the login on a 401, readable errors ([f9959b3](https://github.com/kranather/Bgg.Test.Ai/commit/f9959b319dc0e60d21e895ebeeb4e0073449d2e1))
- **api**: declare the response model of every JSON endpoint ([a0fd8a7](https://github.com/kranather/Bgg.Test.Ai/commit/a0fd8a7717c0190511fa4b540a6ae046afb312ab))
- **gamesessions**: move the session rules from the router to a service ([1c177c2](https://github.com/kranather/Bgg.Test.Ai/commit/1c177c2ed8333a93f8a642bf769e9d30c465d972))

#### Pipeline e deploy

- **cicd**: the bats check of the test runner matches only the command line ([03ecc79](https://github.com/kranather/Bgg.Test.Ai/commit/03ecc79f75868e64daddbc48d3cb79a10a61be4b))
- **cicd**: run the production pipeline as a graph and use uv in migrate ([41b031c](https://github.com/kranather/Bgg.Test.Ai/commit/41b031c86fdef57ff4ad1e2fcf8044d107460440))
- **backend**: run the backend tests in parallel processes ([72b2ea8](https://github.com/kranather/Bgg.Test.Ai/commit/72b2ea87c4b2aa8996b714b845181f69d9e5592f))
- **frontend**: move from Create React App to Vite, Vitest and pnpm ([6ac4c53](https://github.com/kranather/Bgg.Test.Ai/commit/6ac4c53504ebdd35afa79c79a34daf9e30b20816))
- **ci**: run the testing checks side by side and drop the noise of the builds ([396f29d](https://github.com/kranather/Bgg.Test.Ai/commit/396f29dc6158690357c6105af3223a116e977919))
- **cicd**: start only one workflow on a manual run ([a9725b7](https://github.com/kranather/Bgg.Test.Ai/commit/a9725b74a5c2fccebf2c10b40f544a29fa5a130a))
- **cicd**: always pick the workflow when starting a pipeline by hand ([33779e7](https://github.com/kranather/Bgg.Test.Ai/commit/33779e72591c1d39a4d7d1dd98700266db3dfe3d))
- **cicd**: add the testing environment pipeline for CT 171 ([f6cc022](https://github.com/kranather/Bgg.Test.Ai/commit/f6cc0222f871354ff8903e97e69da29d5be7c4d6))

## v1.5.1 — 2026-11-30

### Per chi usa l'app

Miglioramenti interni.

### Per chi sviluppa

Build: [Woodpecker #13](https://cicd.lan.kranather.eu/repos/1/pipeline/13) · commit [59e2afc](https://github.com/kranather/Bgg.Test.Ai/commit/59e2afc10d91e488325c00585f6495352c751bff) · 2026-11-30

#### Pipeline e deploy

- **cicd**: create the GitHub release under the repository's current name ([a0b4be2](https://github.com/kranather/Bgg.Test.Ai/commit/a0b4be28da31e142d59b56cccc597079bf341f39))

## v1.5.0 — 2026-11-30

### Per chi usa l'app

Miglioramenti interni.

### Per chi sviluppa

Build: [Woodpecker #12](https://cicd.lan.kranather.eu/repos/1/pipeline/12) · commit [330d863](https://github.com/kranather/Bgg.Test.Ai/commit/330d863d06d765d7434ad333c9e2e30cd29289db) · 2026-11-30

#### Correzioni

- **frontend**: the group colour wins over the global one ([c88382d](https://github.com/kranather/Bgg.Test.Ai/commit/c88382d5fbcd0ecdd44c37eac9884fef41caae83))
- **frontend**: keep pending group invites reachable after "mark all read" ([fac9cce](https://github.com/kranather/Bgg.Test.Ai/commit/fac9ccec9d1f3a203c8986f5607e70aeaa44f13c))
- **backend**: lock the row in every JSONB read-modify-write ([e591ff7](https://github.com/kranather/Bgg.Test.Ai/commit/e591ff7473a7f497dd156713ebbc83466e0ea2bc))
- **frontend**: send no Referer, so Google profile pictures load in the Android app ([6f4fe70](https://github.com/kranather/Bgg.Test.Ai/commit/6f4fe70c31a75666ecbba7a5aa6a842329e4daec))

#### Pipeline e deploy

- **cicd**: keep Capacitor and Gradle output out of the build-apk log ([ef71ebe](https://github.com/kranather/Bgg.Test.Ai/commit/ef71ebe1fa775595c2a433ba8d156887050c7ec0))
- **cicd**: clear every Woodpecker CI_ variable before each bats test ([4961ddc](https://github.com/kranather/Bgg.Test.Ai/commit/4961ddc2cf884dac8537270130297ac63d2c9e6d))
- **cicd**: fix the shellcheck findings that stopped the pipeline ([7d3bfb2](https://github.com/kranather/Bgg.Test.Ai/commit/7d3bfb2954bab001b6a07523a52609febac1b8b1))
- **release**: release notes for users and developers, CHANGELOG.md ([9f73566](https://github.com/kranather/Bgg.Test.Ai/commit/9f735668aa9c511435558f40a2cf9d272d22c563))
- **ci**: pin the Android build image by digest ([1cacc23](https://github.com/kranather/Bgg.Test.Ai/commit/1cacc23677279bf2ea5db6ebb944da9a05363e82))
- **cicd**: nginx takes the real user address from Cloudflare via the trusted proxy ([e27e243](https://github.com/kranather/Bgg.Test.Ai/commit/e27e243d77b85821af42a41ade1997d7bca40028))
- **cicd**: back up the database with pg_dump before every migration ([7825034](https://github.com/kranather/Bgg.Test.Ai/commit/7825034730f1efa6ea7f00d74e07f7c3f6b0c21d))
- **cicd**: bump-version stops on a stale HEAD, stricter major rule, atomic push ([1c66452](https://github.com/kranather/Bgg.Test.Ai/commit/1c664520d1bee4f47d5fbb6b5cb97f2912fe14e5))
- **cicd**: remove Drone, the old frontend deploy and the VM 104 leftovers ([ec8f862](https://github.com/kranather/Bgg.Test.Ai/commit/ec8f8627a065f6ae7d67bca5bad564373399d848))

## v1.4.0 — 2026-11-29

### Per chi usa l'app

Miglioramenti interni.

### Per chi sviluppa

Build: ricostruita dai tag · 2026-11-29

#### Novità

- **frontend**: public privacy policy page, linked from the footers and the sign-in page ([540aea8](https://github.com/kranather/Bgg.Test.Ai/commit/540aea8cb7b3041c614be0ee73783be86b33fa1d))
- **logging**: structured events at the critical points, no silent excepts ([36f5689](https://github.com/kranather/Bgg.Test.Ai/commit/36f56894fb65695e384ae980fb15381be6468ed0))
- **logging**: log every request with its RequestId and unhandled errors once ([3d9feec](https://github.com/kranather/Bgg.Test.Ai/commit/3d9feeca562b310ca754c5dc52b9a2338cf7fe4f))
- **logging**: central logging setup with optional Seq sink ([0798360](https://github.com/kranather/Bgg.Test.Ai/commit/0798360611faa7ea66805788cb04ee228b82f350))

#### Correzioni

- **logging**: redact tokens and email addresses from every log record ([cf82697](https://github.com/kranather/Bgg.Test.Ai/commit/cf826977969e5fe098f7acb118487987bff0ff2d))

#### Refactor

- **backend**: remove the synchronous BGG collection import endpoint ([c7940b3](https://github.com/kranather/Bgg.Test.Ai/commit/c7940b3128b7dea38e684ba605f13cf9c6b21ee3))
- **backend**: remove the unused HaveIBeenPwned password check ([9077263](https://github.com/kranather/Bgg.Test.Ai/commit/9077263e3325fe3d238c63cadb2e8c85624a0800))

#### Pipeline e deploy

- **deploy**: production behind the new tunnel, VM 104, Drone and coll retired ([80fdb01](https://github.com/kranather/Bgg.Test.Ai/commit/80fdb01db58130e16b5368460bb1b0e0ee64107e))
- **woodpecker**: switch off fsync on the throwaway test database ([384aff4](https://github.com/kranather/Bgg.Test.Ai/commit/384aff4d051eb1a2e95b6c455121a7dd4b40cb60))
- **cicd**: isolate the bats tests from the variables of the pipeline run ([ff0e3b8](https://github.com/kranather/Bgg.Test.Ai/commit/ff0e3b8f555ee5215dde5844dd8b1db7db64a381))
- **woodpecker**: name the BGG secret BGG_API_TOKEN like the backend variable ([bb7467a](https://github.com/kranather/Bgg.Test.Ai/commit/bb7467a05b65569b5f84ac39a7d048f60de934c1))
- **android**: sign-in fingerprint of the new production keystore in assetlinks ([657ed1d](https://github.com/kranather/Bgg.Test.Ai/commit/657ed1d3915403693605422f19695ba7006a483a))
- **cicd**: add the CT 170 host key and document the traffic through NPM ([0f796e1](https://github.com/kranather/Bgg.Test.Ai/commit/0f796e122ac125ed3e2ca6659519d04ffbdad83d))
- **woodpecker**: production pipeline for CT 170 with nginx ([296aba0](https://github.com/kranather/Bgg.Test.Ai/commit/296aba0ed407c7dd57d2703b0cd8197aadf5666f))
- **cicd**: run the fake commands with env bash, as the bats image has no /bin/bash ([d04f47a](https://github.com/kranather/Bgg.Test.Ai/commit/d04f47a8025ab060cf6d7908a8965325707941c4))
- **cicd**: rewrite systemd units at every deploy and check server prerequisites ([59209b7](https://github.com/kranather/Bgg.Test.Ai/commit/59209b749d79beb6d5f67f5cd5a4ed6d4482914a))
- **cicd**: one deploy script per component, environments as arguments ([8688456](https://github.com/kranather/Bgg.Test.Ai/commit/8688456eccfd33c5fe06c395cb62a74147d8452a))
- **cicd**: lint and test the deploy scripts before every deploy ([10c8ece](https://github.com/kranather/Bgg.Test.Ai/commit/10c8ecea7ccc65354f532a21df338ccfbf65eea9))
- **deploy**: restrict .env permissions and match full service names ([8a5513c](https://github.com/kranather/Bgg.Test.Ai/commit/8a5513cff574a5adeeb8e00c1cac54f3e415cd7a))

## v1.3.1 — 2026-11-25

### Per chi usa l'app

Miglioramenti interni.

### Per chi sviluppa

Build: ricostruita dai tag · 2026-11-25

#### Correzioni

- **config**: check JWT_SECRET when the server starts, not on import ([cf8c59f](https://github.com/kranather/Bgg.Test.Ai/commit/cf8c59fddc30804d500b540f90ce3bd2064a1bda))

#### Refactor

- **backend**: one database transaction per request ([5ed38d8](https://github.com/kranather/Bgg.Test.Ai/commit/5ed38d88fcc43e03c0c7b456fcb27e212bf1a6a0))

## v1.3.0 — 2026-11-25

### Per chi usa l'app

Miglioramenti interni.

### Per chi sviluppa

Build: ricostruita dai tag · 2026-11-25

#### Novità

- **auth**: add resend-verification and survive email failures ([c7036d4](https://github.com/kranather/Bgg.Test.Ai/commit/c7036d42456f7ef18b4ae76f7899a6d630b17543))

#### Correzioni

- **gamesessions**: drop votes of participants who decline ([84da1b3](https://github.com/kranather/Bgg.Test.Ai/commit/84da1b3768306a9a7a2cdc9c4c33cb4c607681b1))
- **gamesessions**: withdraw former group members from open sessions ([2a722e9](https://github.com/kranather/Bgg.Test.Ai/commit/2a722e998026519ae25814b35adc7983546c0e69))
- **gamesessions**: cancel sessions that nobody accepted ([ed4fda1](https://github.com/kranather/Bgg.Test.Ai/commit/ed4fda1fdc3442749edb4361194144ada3af9147))
- **frontend**: make every dropdown notification readable by clicking it ([8cfc339](https://github.com/kranather/Bgg.Test.Ai/commit/8cfc339444445151c10a722bb3054201ff19b4c3))
- **frontend**: stop register storing an undefined token and guard available games ([76094da](https://github.com/kranather/Bgg.Test.Ai/commit/76094da7be963e08992edc79868b73e28a4a736e))
- **auth**: harden config, login and request validation ([3a288e2](https://github.com/kranather/Bgg.Test.Ai/commit/3a288e2fc93bdfd8493d24596d234bfa511127c6))
- **email**: escape user-provided text and validate names ([59166bc](https://github.com/kranather/Bgg.Test.Ai/commit/59166bceca91287bf243e0340d99571a3ce87a42))
- **boardgames**: stop merging different games with the same name ([66a92ef](https://github.com/kranather/Bgg.Test.Ai/commit/66a92efae5d7283cb785f8dad8b4a7a8d640221b))
- **boardgames**: persist new metadata sources when merging a game ([fb11ed4](https://github.com/kranather/Bgg.Test.Ai/commit/fb11ed4065747abb2c754683e2a565dd6eb84e15))
- **auth**: treat emails case-insensitively ([d4083fc](https://github.com/kranather/Bgg.Test.Ai/commit/d4083fcd5f1c936c4a787b35ea1b8ace60e103f9))
- **models**: compute default timestamps per instance ([0ff453a](https://github.com/kranather/Bgg.Test.Ai/commit/0ff453ab43c14628881be505352c120f2bc19294))
- **gamesessions**: restrict available-games to group members ([17378b8](https://github.com/kranather/Bgg.Test.Ai/commit/17378b800a17737860fd2224a65cd68f6bad2811))
- **library**: toggle visibility for the current user's library ([9bed560](https://github.com/kranather/Bgg.Test.Ai/commit/9bed5606edb7898ed953ab2abd0e7f324920ec30))
- **notifications**: make marking a single notification read work ([450c442](https://github.com/kranather/Bgg.Test.Ai/commit/450c442c3c2519cea2ecf05c60b631a7fdad27df))
- **gamesessions**: notify participants when a session is cancelled ([724c2bd](https://github.com/kranather/Bgg.Test.Ai/commit/724c2bd7e12d00253582d8c4c502e6de9ab4e812))
- **users**: expose only a public profile to users sharing a group ([362e9b5](https://github.com/kranather/Bgg.Test.Ai/commit/362e9b56f4f28065d2cab5cf1fea9395c17098c0))
- **gamesessions**: validate voters and ballots on session polls ([e1dd9f3](https://github.com/kranather/Bgg.Test.Ai/commit/e1dd9f3c2c18852fdb4e6a8c29609cedd2ef7419))
- **playgroups**: require a pending invite to answer invite-response ([2864646](https://github.com/kranather/Bgg.Test.Ai/commit/2864646647d27b9873b0e61034d665f315de3319))
- **playgroups**: remove the target member instead of the admin ([d683dc2](https://github.com/kranather/Bgg.Test.Ai/commit/d683dc270f81bbf672540f38a7a7f16e081d7d9f))
- **boardgames**: match partial unique index in bgg_id upsert ([2a34582](https://github.com/kranather/Bgg.Test.Ai/commit/2a345822445516093c5bbcf539c84d9633007cba))

#### Pipeline e deploy

- **drone**: run ESLint in the frontend build ([a8cb88e](https://github.com/kranather/Bgg.Test.Ai/commit/a8cb88e93c4526b778e8877b3b5bf75428bb127e))
- **frontend**: lint with the full Create React App rule set ([cf1c82d](https://github.com/kranather/Bgg.Test.Ai/commit/cf1c82df42b7e0f84ac82a59bfcd9a6b1b02636d))
- **drone**: gate migrations and deploy on backend checks and Jest tests ([c390949](https://github.com/kranather/Bgg.Test.Ai/commit/c390949d8c33988e2bf7eb7ff26ecae885405bc1))
- **backend**: make ruff, mypy and alembic check pass ([19f7800](https://github.com/kranather/Bgg.Test.Ai/commit/19f78007458fe5bffd921559c641c81420e9719f))

## v1.2.0 — 2026-04-26

### Per chi usa l'app

Miglioramenti interni.

### Per chi sviluppa

Build: ricostruita dai tag · 2026-04-26

#### Novità

- added direct open link from calendar to app in android ([3ae064f](https://github.com/kranather/Bgg.Test.Ai/commit/3ae064f59a7323c1be7067f759f9c0db95f41bfc))

## v1.1.4 — 2026-04-26

### Per chi usa l'app

Miglioramenti interni.

### Per chi sviluppa

Build: ricostruita dai tag · 2026-04-26

#### Correzioni

- fixed google oauth on android ([b95f091](https://github.com/kranather/Bgg.Test.Ai/commit/b95f091a3194343217949c55f66da32182a62303))

## v1.1.3 — 2026-04-24

### Per chi usa l'app

Miglioramenti interni.

### Per chi sviluppa

Build: ricostruita dai tag · 2026-04-24

#### Pipeline e deploy

- fix ci apk ([616fdfd](https://github.com/kranather/Bgg.Test.Ai/commit/616fdfd562086fbae7cd1d19299feb02c039e8b4))

