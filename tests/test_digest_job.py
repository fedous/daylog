"""Il giro completo del job della rassegna, con un servizio push locale (ADR-DAY-010)."""

from contextlib import nullcontext
from datetime import UTC, date, datetime, timedelta

import pytest
from servizio_push import Browser, ServizioPush, chiave_vapid

from daylog import digest, push, sources
from daylog.sources import Headline

GIORNO = date(2026, 12, 22)
ALLE_7 = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)
ALLE_6 = datetime(2026, 12, 22, 5, 0, tzinfo=UTC)


@pytest.fixture
def servizio():
    servizio = ServizioPush()
    yield servizio
    servizio.chiudi()


@pytest.fixture
def lancia(sessione, io):
    """Lancia il job come farebbe Azure. Ogni fonte ha un titolo nuovo per ogni lancio."""
    lanci = 0

    def leggi(url: str, since: datetime, until: datetime, limit: int) -> list[Headline]:
        return [Headline("Titolo", f"{url}/{lanci}", until)]

    def lancia(adesso: datetime = ALLE_7, **opzioni) -> bool:
        nonlocal lanci
        lanci += 1
        return digest.run(
            open_session=lambda: nullcontext(sessione),
            user_email=io.email,
            vapid=push.Vapid(private_key=chiave_vapid(), subject="https://example.com"),
            now=adesso,
            read=leggi,
            **opzioni,
        )

    return lancia


def segui(sessione, utente, *fonti: tuple[str, str]) -> None:
    for nome, argomento in fonti:
        sources.add(sessione, utente.id, nome, f"https://example.com/{nome}", argomento)


def iscrivi(sessione, utente, browser: Browser) -> None:
    push.subscribe(sessione, utente.id, browser.endpoint, browser.p256dh, browser.auth)


def test_la_mattina_salva_la_rassegna_e_avvisa_ogni_browser(sessione, io, servizio, lancia):
    segui(sessione, io, ("a", "Magic"), ("b", "Formula 1"), ("c", "Formula 1"))
    telefono, computer = servizio.browser("telefono"), servizio.browser("computer")
    iscrivi(sessione, io, telefono)
    iscrivi(sessione, io, computer)

    assert lancia() is True

    assert len(digest.headlines_of(sessione, io.id, GIORNO)) == 3
    for browser, percorso in ((telefono, "/telefono"), (computer, "/computer")):
        intestazioni, corpo = servizio.ricevute[percorso]
        assert browser.decifra(corpo) == {
            "title": "Rassegna pronta",
            "body": "3 titoli in 2 argomenti",
            "url": "/digest",
            "tag": "rassegna",
        }
        # Se il telefono è spento la notifica aspetta fino alle 19
        assert intestazioni["TTL"] == "43200"


def test_un_titolo_solo_si_scrive_al_singolare(sessione, io, servizio, lancia):
    segui(sessione, io, ("a", "Magic"))
    telefono = servizio.browser("telefono")
    iscrivi(sessione, io, telefono)

    lancia()

    assert telefono.decifra(servizio.ricevute["/telefono"][1])["body"] == "1 titolo in 1 argomento"


@pytest.mark.parametrize(
    ("adesso", "parte"),
    [
        (datetime(2026, 12, 22, 5, 0, tzinfo=UTC), False),
        (datetime(2026, 12, 22, 6, 0, tzinfo=UTC), True),
        (datetime(2026, 7, 22, 5, 0, tzinfo=UTC), True),
        (datetime(2026, 7, 22, 6, 0, tzinfo=UTC), False),
    ],
    ids=["inverno-5", "inverno-6", "estate-5", "estate-6"],
)
def test_parte_solo_quando_a_roma_sono_le_7(sessione, io, lancia, adesso, parte):
    segui(sessione, io, ("a", "Magic"))

    assert lancia(adesso) is True

    assert bool(digest.headlines_of(sessione, io.id, adesso.date())) is parte


def test_fuori_orario_il_job_non_apre_nemmeno_il_database():
    def database_vietato():
        pytest.fail("il database non va aperto")

    vapid = push.Vapid(private_key=chiave_vapid(), subject="https://example.com")

    assert digest.run(database_vietato, "io@example.com", vapid, ALLE_6) is True


def test_a_mano_si_puo_lanciare_a_qualsiasi_ora(sessione, io, servizio, lancia):
    segui(sessione, io, ("a", "Magic"))
    iscrivi(sessione, io, servizio.browser("telefono"))

    assert lancia(ALLE_6, any_time=True) is True

    assert "/telefono" in servizio.ricevute


def test_senza_titoli_non_parte_nessuna_notifica(sessione, io, servizio, lancia):
    iscrivi(sessione, io, servizio.browser("telefono"))

    assert lancia() is True

    assert servizio.ricevute == {}


def test_se_la_rassegna_di_oggi_c_e_gia_non_avvisa_di_nuovo(sessione, io, servizio, lancia):
    segui(sessione, io, ("a", "Magic"))
    iscrivi(sessione, io, servizio.browser("telefono"))
    lancia()
    servizio.ricevute.clear()

    assert lancia(ALLE_7 + timedelta(minutes=5)) is True

    assert servizio.ricevute == {}


def test_se_un_invio_fallisce_la_rassegna_resta_e_il_job_risulta_fallito(
    sessione, io, servizio, lancia
):
    segui(sessione, io, ("a", "Magic"))
    iscrivi(sessione, io, servizio.browser("rotto", stato=500))
    iscrivi(sessione, io, servizio.browser("telefono"))

    assert lancia() is False

    assert "/telefono" in servizio.ricevute
    assert len(digest.headlines_of(sessione, io.id, GIORNO)) == 1


def test_la_rassegna_e_salvata_prima_di_mandare_le_notifiche(sessione, io, servizio, monkeypatch):
    # Ogni sessione è una transazione: se gli invii si rompono, la prima è già chiusa
    segui(sessione, io, ("a", "Magic"))
    chiuse = []

    class Sessione(nullcontext):
        def __exit__(self, *errore):
            chiuse.append(errore[0])

    def invio_rotto(*args, **kwargs):
        assert chiuse == [None]
        raise RuntimeError("rotto")

    monkeypatch.setattr(push, "send_to_all", invio_rotto)
    vapid = push.Vapid(private_key=chiave_vapid(), subject="https://example.com")

    with pytest.raises(RuntimeError):
        digest.run(
            lambda: Sessione(sessione),
            io.email,
            vapid,
            ALLE_7,
            read=lambda url, *_: [Headline("Titolo", url, ALLE_7)],
        )
