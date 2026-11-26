# Log del backend

Cosa finisce nei log del backend e cosa non ci deve finire mai. Oggi i log vanno sulla console, quindi in journald sui server (`journalctl -u boardgame`). L'invio a Seq arriva con F7-01 → F7-06 del [piano](plans/IMPROVEMENT_PLAN.md); questa pagina verrà completata allora con variabili, livelli e query utili.

## Dati personali e segreti (F7-04)

### Mai nei log

| Cosa | Al suo posto |
|---|---|
| password, anche sbagliate | niente: al massimo il motivo del rifiuto |
| token: JWT, verifica email, `calendar_token`, OAuth (`code`, `state`, `id_token`, access e refresh token), API key | niente |
| header `Authorization` e cookie | niente |
| corpo delle richieste e delle risposte | i campi che servono, uno per uno, se non sono tra questi |
| indirizzi email | l'id dell'utente (`UserId`) |

Le regole valgono per il codice che scrive i log: si registra l'id dell'utente, mai l'email, e i valori si passano come parametri (`logger.info("... %s", user.id)`), non dentro una f-string.

### Rete di sicurezza: `app/log_redaction.py`

Alcuni testi non li scrive il nostro codice: i messaggi delle eccezioni delle librerie, i corpi di errore delle API esterne, il log di accesso di uvicorn. Il log di accesso di uvicorn, per esempio, stampa l'URL completo, e quindi conteneva in chiaro il token di `/api/auth/verify-email?token=…`, quello del feed `/api/calendar/feed.ics?token=…` e il `code` del callback Google.

Per questo `server.py` chiama all'avvio `install_log_redaction()`. La funzione sostituisce la fabbrica dei record di `logging`, quindi ogni record viene ripulito **quando nasce**: vale per ogni logger e ogni handler, compresi quelli aggiunti dopo (Seq).

| Trovato nel messaggio, negli argomenti, nel traceback o nello stack | Diventa |
|---|---|
| valore dei parametri `token`, `code`, `state`, `id_token`, `access_token`, `refresh_token`, `client_secret`, `password`, `api_key`, `apikey`, `key` in un URL (`?token=abc`) | `?token=[REDACTED]` |
| `Bearer <token>` | `Bearer [REDACTED]` |
| JWT (`eyJ….….…`), token Google (`ya29.…`, `1//…`) | `[REDACTED]` |
| indirizzi email | `[EMAIL]` |

- Il modello del messaggio resta invariato e ogni argomento viene ripulito singolarmente: il log di accesso di uvicorn mantiene metodo, percorso e status, e Seq continuerà a ricevere modello e proprietà separati.
- Le password non hanno una forma riconoscibile: le protegge solo la regola di non loggare mai i corpi delle richieste.
- Un'eccezione nota: google-auth mette l'intero `id_token` nel messaggio quando il token è malformato. `google_oauth_verifier.py` lo toglie prima di loggare, perché un token malformato non ha la forma di un JWT.
- Chi aggiunge un handler che formatta le eccezioni per conto suo (senza `exc_text`) deve controllare che non scavalchi la pulizia del traceback.

### Test

`backend/tests/test_log_redaction.py`:

- le singole regole di pulizia;
- il log di accesso di uvicorn senza il token;
- i traceback senza email;
- il token Google malformato;
- un flusso completo, cioè registrazione con invio email fallito, nuovo invio, verifica, login sbagliato e riuscito, `GET /api/auth/me`. Al termine controlla che nei log non ci siano la password, il JWT, il token di verifica e l'email.

Per un nuovo punto di log che tocca dati dell'utente, aggiungi un caso a quel file.
