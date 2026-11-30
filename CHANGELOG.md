# Changelog

Una sezione per versione, la più recente in alto, scritta dalla pipeline al rilascio (cicd/release-notes.sh, docs/RELEASE.md). Le versioni fino a v1.4.0 sono state ricostruite dai tag il 2026-11-29: non hanno righe per gli utenti né il numero del build.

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

