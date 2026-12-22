# daylog

[![CD](https://github.com/fedous/daylog/actions/workflows/cd.yml/badge.svg)](https://github.com/fedous/daylog/actions/workflows/cd.yml)

Tracker personale per la costanza: abitudini fisse da spuntare ogni giorno (con un valore opzionale, es. minuti) e una nota libera al giorno. Webapp installabile come PWA.

Stack: Python con FastAPI, Jinja2 e HTMX, PostgreSQL. Si gestisce con uv.

> In sviluppo. Gira su Azure Container Apps, dietro il login Google, per un utente solo.

## Sviluppo

Serve [uv](https://docs.astral.sh/uv/): scarica da solo Python 3.14 e le dipendenze.

In produzione il login lo fa Easy Auth di Azure Container Apps, con Google, prima che la richiesta arrivi all'app. L'app ammette solo l'utente `DAYLOG_USER_EMAIL`, letto dall'intestazione `X-MS-CLIENT-PRINCIPAL`. In locale Easy Auth non c'è, quindi va acceso il dev login: senza, le pagine rispondono 401. Basta un file `.env` con:

```bash
DAYLOG_DEV_LOGIN=true
```

```bash
uv run fastapi dev src/daylog/main.py   # server con ricarica automatica su http://localhost:8000
uv run pytest                           # test
uv run ruff check && uv run ruff format # lint e formattazione
```

La CI (`.github/workflows/ci.yml`) rifà gli stessi controlli a ogni pull request: `ruff check`, `ruff format --check` e `pytest`, con Postgres in un container come in locale.

A ogni push su `main` la CD (`.github/workflows/cd.yml`) richiama la CI e, con lint e test verdi, pubblica l'app su Azure Container Apps:
- costruisce l'immagine e la pubblica su `ghcr.io/fedous/daylog`, con il tag uguale allo SHA del commit;
- fa il login ad Azure con OIDC, senza segreti a lunga scadenza;
- controlla che Easy Auth sia acceso;
- lancia le migrazioni con il Container Apps Job `daylog-migrate` e ne aspetta l'esito;
- aggiorna l'app e prova `/healthz`.

Il job `deploy` usa l'environment `production` di GitHub, che accetta solo il ramo `main`.

### Log

I log escono in JSON su stdout, una riga per evento: una per ogni richiesta (`daylog.access`, con `method`, `path` senza query string, `status`, `duration_ms`, `user_id`) e una con lo stack per ogni errore non gestito (`daylog.errors`). Si leggono con [jq](https://jqlang.org/):

```bash
PYTHONUNBUFFERED=1 uv run fastapi dev src/daylog/main.py | jq -R 'fromjson? // .'
jq 'select(.status >= 500)' log.txt   # solo gli errori del server
```

`PYTHONUNBUFFERED=1` serve quando stdout va in una pipe: senza, Python manda le righe a blocchi.

### Immagine Docker

La stessa immagine serve l'app (il comando di default, `fastapi run` sulla porta 8000) e le migrazioni (`alembic upgrade head`). Per provarla con il Postgres di `compose.yaml`, sulla sua rete `daylog_default`:

```bash
docker compose up -d --wait
docker build -t daylog .
docker run --rm --network daylog_default \
  -e DATABASE_URL=postgresql+psycopg://daylog:daylog@db:5432/daylog daylog alembic upgrade head
docker run --rm --network daylog_default -p 127.0.0.1:8000:8000 \
  -e DATABASE_URL=postgresql+psycopg://daylog:daylog@db:5432/daylog daylog
```

`/healthz` risponde `ok` senza toccare il database: è per le probe della piattaforma. I test dell'immagine (`tests/test_immagine.py`) sono lenti; per saltarli: `uv run pytest -m "not immagine"`.

## Configurazione

Variabili d'ambiente, anche da un file `.env` (non va nella repo). I default sono quelli dello sviluppo in locale.

| Variabile | Default | Cosa fa |
|---|---|---|
| `DATABASE_URL` | il Postgres di `compose.yaml` | connessione al database |
| `DAYLOG_USER_EMAIL` | `io@example.com` | l'utente unico, cercato o creato all'avvio, e l'unico ammesso dal login |
| `DAYLOG_EDIT_WINDOW_DAYS` | `7` | fino a quanti giorni fa si cambiano spunte e note |
| `DAYLOG_DEV_LOGIN` | `false` | solo in locale: senza Easy Auth si entra come `DAYLOG_USER_EMAIL`. Dentro Container Apps (dove c'è `CONTAINER_APP_NAME`) l'app non parte |

## Licenza

MIT, vedi [LICENSE](LICENSE).
