"""L'immagine Docker di daylog, provata da fuori come la userà Container Apps (ADR-DAY-007).

Lenti (la prima build richiede circa un minuto): per saltarli, uv run pytest -m "not immagine".
"""

import uuid
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from easyauth import INTESTAZIONE, principal
from sqlalchemy import URL, create_engine, make_url, text
from testcontainers.community.postgres import PostgresContainer
from testcontainers.core.container import DockerContainer
from testcontainers.core.image import DockerImage
from testcontainers.core.network import Network
from testcontainers.core.wait_strategies import HttpWaitStrategy

pytestmark = pytest.mark.immagine

RADICE = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def rete() -> Network:
    """Una rete Docker: i container collegati si trovano per nome."""
    with Network() as rete:
        yield rete


@pytest.fixture(scope="module")
def postgres(rete: Network) -> PostgresContainer:
    """Postgres raggiungibile dagli altri container della rete con il nome db."""
    with (
        PostgresContainer("postgres:18", driver="psycopg")
        .with_network(rete)
        .with_network_aliases("db") as container
    ):
        yield container


@pytest.fixture(scope="module")
def immagine() -> str:
    """L'immagine costruita dal Dockerfile nella radice della repo, cancellata a fine modulo."""
    with DockerImage(path=RADICE, tag="daylog:test") as immagine:
        yield str(immagine)


def nuovo_database(postgres: PostgresContainer) -> tuple[URL, str]:
    """Crea un database vuoto e ne restituisce due URL: per pytest e per i container in rete."""
    nome = f"test_{uuid.uuid4().hex[:8]}"
    dall_host = make_url(postgres.get_connection_url())
    # CREATE DATABASE non può stare dentro una transazione: serve AUTOCOMMIT
    engine = create_engine(dall_host, isolation_level="AUTOCOMMIT")
    with engine.connect() as connessione:
        connessione.execute(text(f'CREATE DATABASE "{nome}"'))
    engine.dispose()
    dalla_rete = dall_host.set(host="db", port=5432, database=nome)
    return dall_host.set(database=nome), dalla_rete.render_as_string(hide_password=False)


def test_le_migrazioni_girano_con_l_immagine(rete, postgres, immagine):
    dall_host, dalla_rete = nuovo_database(postgres)
    # Come il Container Apps Job: stessa immagine, comando diverso
    job = (
        DockerContainer(immagine)
        .with_network(rete)
        .with_env("DATABASE_URL", dalla_rete)
        .with_command("alembic upgrade head")
    )

    with job:
        codice = job.wait()
        log = b"".join(job.get_logs()).decode()

    assert codice == 0, log
    engine = create_engine(dall_host)
    with engine.connect() as connessione:
        versione = connessione.execute(text("SELECT version_num FROM alembic_version")).scalar()
    engine.dispose()
    # L'ultima migrazione tra quelle in migrations/versions
    head = ScriptDirectory.from_config(Config(RADICE / "alembic.ini")).get_current_head()
    assert versione == head


def test_l_app_risponde_dal_container(rete, postgres, immagine):
    dall_host, dalla_rete = nuovo_database(postgres)
    # Il database lo migra pytest: questo test non dipende dal precedente
    config = Config(RADICE / "alembic.ini")
    config.set_main_option(
        "sqlalchemy.url", dall_host.render_as_string(hide_password=False).replace("%", "%%")
    )
    command.upgrade(config, "head")
    # Il CMD dell'immagine; testcontainers mappa la 8000 su una porta libera dell'host
    app = (
        DockerContainer(immagine)
        .with_network(rete)
        .with_env("DATABASE_URL", dalla_rete)
        .with_env("DAYLOG_USER_EMAIL", "io@example.com")
        .with_exposed_ports(8000)
        .waiting_for(HttpWaitStrategy(8000, "/healthz").with_startup_timeout(60))
    )

    with app:
        base = f"http://{app.get_container_host_ip()}:{app.get_exposed_port(8000)}"
        sonda = httpx.get(f"{base}/healthz")
        # L'intestazione che su Azure aggiunge Easy Auth, davanti al container (ADR-DAY-008)
        oggi = httpx.get(f"{base}/", headers={INTESTAZIONE: principal("io@example.com")})
        stile = httpx.get(f"{base}/static/style.css")

    assert sonda.text == "ok"
    # La pagina di oggi: database, utente creato dal lifespan e template
    assert oggi.status_code == 200
    assert "<h1>Oggi</h1>" in oggi.text
    assert stile.status_code == 200
    assert stile.headers["content-type"].startswith("text/css")
