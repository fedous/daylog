# Immagine di daylog: la stessa per l'app (CMD) e per le migrazioni (alembic upgrade head).

# --- Stadio 1: installa le dipendenze e daylog in /app/.venv ---
FROM python:3.14-slim AS build

# uv copiato dalla sua immagine ufficiale, alla stessa versione usata in sviluppo
COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /bin/uv

# Bytecode compilato in anticipo (avvio più rapido), file copiati e non collegati alla cache,
# e il Python dell'immagine invece di uno scaricato da uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

# Prima solo le dipendenze: questo layer resta in cache finché non cambia uv.lock
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Poi il codice: daylog installato come pacchetto normale, non come collegamento a src/
COPY . .
RUN uv sync --locked --no-dev --no-editable

# --- Stadio 2: l'immagine finale, senza uv, cache e sorgenti ---
FROM python:3.14-slim

# Un utente senza privilegi per far girare l'app
RUN groupadd --system daylog && useradd --system --gid daylog --no-create-home daylog

WORKDIR /app
COPY --from=build /app/.venv ./.venv
COPY alembic.ini ./
COPY migrations ./migrations

# I comandi del virtualenv (fastapi, alembic) senza scrivere il percorso
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

USER daylog
EXPOSE 8000

# Forma JSON: fastapi è il processo principale e riceve SIGTERM quando Container Apps lo ferma
CMD ["fastapi", "run", "--entrypoint", "daylog.main:app", "--host", "0.0.0.0", "--port", "8000"]
