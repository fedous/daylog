# daylog

[![CD](https://github.com/fedous/daylog/actions/workflows/cd.yml/badge.svg)](https://github.com/fedous/daylog/actions/workflows/cd.yml)

Tracker personale per la costanza: abitudini fisse da spuntare ogni giorno (con un valore opzionale, es. minuti) e un diario, una nota libera al giorno. La mattina prepara una rassegna con i titoli nuovi delle fonti scelte. Webapp installabile come PWA.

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

A ogni push su `main` la CD (`.github/workflows/cd.yml`) fa tre passi, ognuno solo se il precedente è riuscito:
1. **`ci`**: gli stessi lint e test;
2. **`infra`**: applica `infra/` con Terraform, e si ferma se il piano cancella o ricrea qualcosa;
3. **`deploy`**: pubblica l'app su Azure Container Apps.

Il job `deploy`:
- costruisce l'immagine e la pubblica su `ghcr.io/fedous/daylog`, con il tag uguale allo SHA del commit;
- fa il login ad Azure con OIDC, senza segreti a lunga scadenza;
- controlla che Easy Auth sia acceso;
- lancia le migrazioni con il Container Apps Job `daylog-migrate` e ne aspetta l'esito;
- aggiorna i job a orario `daylog-reminder` e `daylog-digest`, poi l'app, e prova `/healthz`.

I job `infra` e `deploy` usano l'environment `production` di GitHub, che accetta solo il ramo `main`.

### Infrastruttura

`infra/` descrive con Terraform le risorse Azure di daylog: ambiente, app, job, Easy Auth, allarmi e raccolta dei log. La applica la CD. Per vedere le differenze dal PC:

```bash
cd infra
export ARM_SUBSCRIPTION_ID=$(az account show --query id -o tsv)
export TF_VAR_user_email=<l'utente ammesso>
terraform init
terraform plan
```

Prima devono già esistere, creati a parte: il gruppo di risorse `daylog`, lo Storage Account con lo stato, l'identità della CD con i suoi ruoli, l'archivio dei log (`log-base`), il destinatario degli avvisi (`avvisi-email`) e i record DNS del dominio (vedi `infra/domain.tf`). I segreti non stanno nel codice: i valori si impostano con `az containerapp secret set` (per i job `az containerapp job secret set`), e Terraform li ignora. Anche il tag dell'immagine lo cambia la CD, dopo le migrazioni.

### Log

I log escono in JSON su stdout, una riga per evento: una per ogni richiesta (`daylog.access`, con `method`, `path` senza query string, `status`, `duration_ms`, `user_id`) e una con lo stack per ogni errore non gestito (`daylog.errors`). Si leggono con [jq](https://jqlang.org/):

```bash
PYTHONUNBUFFERED=1 uv run fastapi dev src/daylog/main.py | jq -R 'fromjson? // .'
jq 'select(.status >= 500)' log.txt   # solo gli errori del server
```

`PYTHONUNBUFFERED=1` serve quando stdout va in una pipe: senza, Python manda le righe a blocchi.

### Promemoria serale

Dalla pagina Abitudini si attivano le notifiche push. La sera ne arriva una con le abitudini di oggi ancora da fare. La manda un comando a parte, che in produzione gira come Container Apps Job a orario:

```bash
uv run python -m daylog.reminders   # manda solo se a Roma sono le 21, altrimenti esce subito
```

### Rassegna del mattino

Dalla pagina Fonti si aggiungono siti e canali YouTube, divisi per argomento: basta l'indirizzo del sito, il feed RSS lo trova daylog. Un secondo comando legge i titoli delle ultime 24 ore, ne salva al massimo 5 per argomento e manda una notifica:

```bash
uv run python -m daylog.digest            # solo se a Roma sono le 7, altrimenti esce subito
uv run python -m daylog.digest --subito   # a qualsiasi ora
```

Se la rassegna di oggi c'è già, non fa niente. In produzione è il job a orario `daylog-digest`.

### Chiavi per le notifiche

Serve una coppia di chiavi VAPID, la stessa per l'app (la pubblica) e per i due comandi (la privata). Per crearla:

```bash
uv run python - <<'EOF'
import base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

chiave = ec.generate_private_key(ec.SECP256R1())
privata = chiave.private_numbers().private_value.to_bytes(32, "big")
pubblica = chiave.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
for nome, dati in (("PUBLIC", pubblica), ("PRIVATE", privata)):
    print(f"DAYLOG_VAPID_{nome}_KEY={base64.urlsafe_b64encode(dati).rstrip(b'=').decode()}")
EOF
```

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
| `DAYLOG_VAPID_PUBLIC_KEY` | nessuno | chiave pubblica VAPID: senza, la pagina non propone le notifiche |
| `DAYLOG_VAPID_PRIVATE_KEY` | nessuno | chiave privata VAPID, un segreto: serve solo ai comandi che mandano le notifiche |
| `DAYLOG_VAPID_SUBJECT` | nessuno | contatto per i servizi push, serve ai comandi che mandano le notifiche: `mailto:` o un URL senza percorso (`https://esempio.it`) |
| `DAYLOG_DEV_LOGIN` | `false` | solo in locale: senza Easy Auth si entra come `DAYLOG_USER_EMAIL`. Dentro Container Apps (dove c'è `CONTAINER_APP_NAME`) l'app non parte |

## Licenza

MIT, vedi [LICENSE](LICENSE).
