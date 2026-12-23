"""Il giro completo del job del promemoria serale, con un servizio push locale (ADR-DAY-009)."""

from contextlib import nullcontext
from datetime import UTC, datetime

import pytest
from servizio_push import Browser, ServizioPush, chiave_vapid

from daylog import habits, push, reminders

# Il 16 novembre 2026, il giorno della fixture oggi: le 20 UTC sono le 21 a Roma
ALLE_21 = datetime(2026, 11, 16, 20, 0, tzinfo=UTC)
ALLE_20 = datetime(2026, 11, 16, 19, 0, tzinfo=UTC)


@pytest.fixture
def servizio():
    servizio = ServizioPush()
    yield servizio
    servizio.chiudi()


@pytest.fixture
def lancia(sessione, io):
    """Lancia il job come farebbe Azure, a una certa ora, sul database dei test."""

    def lancia(adesso: datetime = ALLE_21) -> bool:
        return reminders.run(
            open_session=lambda: nullcontext(sessione),
            user_email=io.email,
            vapid=push.Vapid(private_key=chiave_vapid(), subject="https://example.com"),
            now=adesso,
        )

    return lancia


def iscrivi(sessione, utente, browser: Browser) -> None:
    push.subscribe(sessione, utente.id, browser.endpoint, browser.p256dh, browser.auth)


def test_il_promemoria_arriva_cifrato_a_ogni_browser_iscritto(sessione, io, servizio, lancia):
    habits.create_habit(sessione, io.id, "Leggere", "boolean")
    telefono, computer = servizio.browser("telefono"), servizio.browser("computer")
    iscrivi(sessione, io, telefono)
    iscrivi(sessione, io, computer)

    assert lancia() is True

    for browser, percorso in ((telefono, "/telefono"), (computer, "/computer")):
        intestazioni, corpo = servizio.ricevute[percorso]
        assert browser.decifra(corpo) == {"title": "Ti manca 1 abitudine", "body": "Leggere"}
        # Firmata con la chiave VAPID, e valida fino a mezzanotte se il telefono è spento
        assert intestazioni["Authorization"].startswith("vapid ")
        assert intestazioni["TTL"] == "10800"


def test_fuori_orario_il_job_non_apre_nemmeno_il_database():
    # Aprirlo sveglierebbe Neon ogni sera per niente
    def database_vietato():
        pytest.fail("il database non va aperto")

    vapid = push.Vapid(private_key=chiave_vapid(), subject="https://example.com")

    assert reminders.run(database_vietato, "io@example.com", vapid, ALLE_20) is True


def test_se_non_manca_niente_non_parte_nessuna_notifica(sessione, io, servizio, lancia):
    iscrivi(sessione, io, servizio.browser("telefono"))

    assert lancia() is True

    assert servizio.ricevute == {}


@pytest.mark.parametrize("stato", [404, 410])
def test_un_iscrizione_scaduta_si_cancella_e_le_altre_ricevono(
    sessione, io, servizio, lancia, stato
):
    habits.create_habit(sessione, io.id, "Leggere", "boolean")
    telefono = servizio.browser("telefono")
    iscrivi(sessione, io, servizio.browser("vecchio", stato=stato))
    iscrivi(sessione, io, telefono)

    # Un'iscrizione scaduta è normale (app disinstallata): il job è riuscito
    assert lancia() is True

    assert "/telefono" in servizio.ricevute
    assert [s.endpoint for s in push.list_subscriptions(sessione, io.id)] == [telefono.endpoint]


def test_un_errore_su_un_browser_non_ferma_gli_altri_e_il_job_risulta_fallito(
    sessione, io, servizio, lancia
):
    habits.create_habit(sessione, io.id, "Leggere", "boolean")
    iscrivi(sessione, io, servizio.browser("rotto", stato=500))
    iscrivi(sessione, io, servizio.browser_irraggiungibile())
    iscrivi(sessione, io, servizio.browser("telefono"))

    # False: su Azure il job risulta fallito, e si vede
    assert lancia() is False

    assert "/telefono" in servizio.ricevute
    # L'errore può essere passeggero: le iscrizioni restano per domani
    assert len(push.list_subscriptions(sessione, io.id)) == 3
