"""L'endpoint delle probe di Container Apps (ADR-DAY-007): leggero, senza database."""

from fastapi.testclient import TestClient

from daylog.main import app


def test_healthz_risponde_anche_senza_database():
    # Fuori da un blocco with il TestClient non avvia il lifespan: niente engine né utente,
    # quindi una route che chiedesse una sessione fallirebbe
    client = TestClient(app)

    risposta = client.get("/healthz")

    assert risposta.status_code == 200
    assert risposta.text == "ok"
