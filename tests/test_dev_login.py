"""La modalità di sviluppo (ADR-DAY-008): in locale Easy Auth non c'è, e senza intestazione si entra
come DAYLOG_USER_EMAIL. Solo se la si accende, e mai dentro Container Apps.

Qui l'app parte con il lifespan vero, su un database nuovo: il lifespan fa commit dell'utente.
"""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError

from daylog.config import Settings
from daylog.main import app


@pytest.fixture
def ambiente(config_vuoto: Config, monkeypatch, tmp_path) -> pytest.MonkeyPatch:
    """Variabili d'ambiente di un'app appena installata, su un database migrato e vuoto."""
    command.upgrade(config_vuoto, "head")
    url = config_vuoto.get_main_option("sqlalchemy.url")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DAYLOG_USER_EMAIL", "io@example.com")
    # Fuori dalla repo: un .env di sviluppo non deve cambiare l'esito dei test
    monkeypatch.chdir(tmp_path)
    for variabile in ("DAYLOG_DEV_LOGIN", "CONTAINER_APP_NAME"):
        monkeypatch.delenv(variabile, raising=False)
    return monkeypatch


def test_con_il_dev_login_si_entra_senza_easy_auth(ambiente):
    ambiente.setenv("DAYLOG_DEV_LOGIN", "true")

    with TestClient(app) as client:
        risposta = client.get("/")

    assert risposta.status_code == 200


def test_di_default_il_dev_login_e_spento(ambiente):
    with TestClient(app) as client:
        risposta = client.get("/")

    assert risposta.status_code == 401


def test_il_dev_login_dentro_container_apps_blocca_l_avvio(ambiente):
    ambiente.setenv("DAYLOG_DEV_LOGIN", "true")
    # Container Apps la imposta da sé in ogni container
    ambiente.setenv("CONTAINER_APP_NAME", "daylog")

    with pytest.raises(ValidationError, match="DAYLOG_DEV_LOGIN"):
        Settings()
