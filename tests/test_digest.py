"""La composizione della rassegna: quali titoli entrano, in che ordine, e se la rilancio."""

from datetime import UTC, date, datetime, timedelta

import pytest

from daylog import digest, sources
from daylog.sources import Headline, NotASource, SourceUnavailable

GIORNO = date(2026, 12, 22)
ADESSO = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)


class FontiFinte:
    """Al posto della lettura vera: per ogni indirizzo i titoli da dare, o l'errore."""

    def __init__(self):
        self.contenuto: dict[str, list[Headline] | Exception] = {}
        self.richieste: list[tuple[str, datetime, datetime]] = []

    def read(self, url: str, since: datetime, until: datetime, limit: int) -> list[Headline]:
        self.richieste.append((url, since, until))
        contenuto = self.contenuto[url]
        if isinstance(contenuto, Exception):
            raise contenuto
        return contenuto[:limit]


def titoli(prefisso: str, quanti: int) -> list[Headline]:
    """Dal più recente, come li dà la lettura vera."""
    return [
        Headline(f"{prefisso}{n}", f"https://{prefisso}.it/{n}", ADESSO - timedelta(hours=n))
        for n in range(1, quanti + 1)
    ]


@pytest.fixture
def finte():
    return FontiFinte()


@pytest.fixture
def segui(sessione, io, finte):
    """Aggiunge una fonte con il suo contenuto."""

    def _segui(nome: str, argomento: str, contenuto, utente=io):
        url = f"https://{nome}.it/feed"
        finte.contenuto[url] = contenuto
        return sources.add(sessione, utente.id, nome, url, argomento)

    return _segui


@pytest.fixture
def componi(sessione, io, finte):
    def _componi(giorno: date = GIORNO, adesso: datetime = ADESSO) -> list[tuple[str, str]]:
        rassegna = digest.compose(sessione, io.id, giorno, adesso, read=finte.read)
        return [(t.topic, t.title) for t in rassegna]

    return _componi


def test_i_titoli_sono_divisi_per_argomento_con_fonte_e_link(sessione, io, segui, finte):
    segui("carte", "Magic", titoli("carte", 1))
    segui("gare", "Formula 1", titoli("gare", 1))

    digest.compose(sessione, io.id, GIORNO, ADESSO, read=finte.read)

    salvati = digest.headlines_of(sessione, io.id, GIORNO)
    assert [(t.topic, t.source_name, t.title, t.url) for t in salvati] == [
        ("Formula 1", "gare", "gare1", "https://gare.it/1"),
        ("Magic", "carte", "carte1", "https://carte.it/1"),
    ]


def test_ogni_argomento_ha_al_massimo_cinque_titoli_alternando_le_fonti(segui, componi):
    segui("a", "Motori", titoli("a", 9))
    segui("b", "Motori", titoli("b", 9))

    assert [t for _, t in componi()] == ["a1", "b1", "a2", "b2", "a3"]


def test_se_una_fonte_ha_poco_le_altre_riempiono_i_posti(segui, componi):
    segui("a", "Motori", titoli("a", 1))
    segui("b", "Motori", titoli("b", 9))

    assert [t for _, t in componi()] == ["a1", "b1", "b2", "b3", "b4"]


def test_chiede_alle_fonti_le_ultime_24_ore(segui, componi, finte):
    segui("a", "Motori", [])

    assert componi() == []
    assert finte.richieste == [("https://a.it/feed", ADESSO - timedelta(days=1), ADESSO)]


@pytest.mark.parametrize(
    "errore", [SourceUnavailable("503"), NotASource("x"), ValueError("feed rotto")]
)
def test_una_fonte_che_non_si_legge_non_blocca_le_altre(segui, componi, errore, caplog):
    rotta = segui("a", "Motori", errore)
    segui("b", "Motori", titoli("b", 1))

    assert componi() == [("Motori", "b1")]
    assert [r.source_id for r in caplog.records if r.levelname == "WARNING"] == [rotta.id]


def test_le_fonti_spente_non_si_leggono(sessione, io, segui, componi, finte):
    spenta = segui("a", "Motori", titoli("a", 1))
    sources.set_active(sessione, io.id, spenta.id, False)

    assert componi() == []
    assert finte.richieste == []


def test_rilanciarla_nello_stesso_giorno_ridà_la_stessa_rassegna(segui, componi, finte):
    segui("a", "Motori", titoli("a", 1))
    prima = componi()
    finte.contenuto["https://a.it/feed"] = titoli("nuovi", 3)

    assert componi() == prima
    assert len(finte.richieste) == 1


def test_se_era_vuota_rilanciarla_riprova(segui, componi, finte):
    segui("a", "Motori", SourceUnavailable("503"))
    assert componi() == []
    finte.contenuto["https://a.it/feed"] = titoli("a", 1)

    assert componi() == [("Motori", "a1")]


def test_un_titolo_gia_uscito_non_torna_e_lascia_il_posto(segui, componi, finte):
    segui("a", "Motori", titoli("a", 5))
    componi()
    finte.contenuto["https://a.it/feed"] = titoli("a", 7)

    domani = componi(GIORNO + timedelta(days=1), ADESSO + timedelta(days=1))

    assert domani == [("Motori", "a6"), ("Motori", "a7")]


def test_lo_stesso_link_da_due_fonti_esce_una_volta_sola(segui, componi):
    segui("a", "Motori", titoli("x", 2))
    segui("b", "Motori", titoli("x", 2))
    segui("c", "Sport", titoli("x", 2))

    assert componi() == [("Motori", "x1"), ("Motori", "x2")]


def test_ognuno_ha_la_sua_rassegna(sessione, io, altro, segui, componi, finte):
    segui("a", "Motori", titoli("x", 1))
    segui("b", "Sport", titoli("x", 1), utente=altro)

    assert componi() == [("Motori", "x1")]
    assert digest.headlines_of(sessione, altro.id, GIORNO) == []
    sua = digest.compose(sessione, altro.id, GIORNO, ADESSO, read=finte.read)
    assert [t.topic for t in sua] == ["Sport"]


def test_eliminare_una_fonte_non_cambia_le_rassegne_passate(sessione, io, segui, componi):
    fonte = segui("a", "Motori", titoli("a", 1))
    componi()

    sources.delete(sessione, io.id, fonte.id)

    assert [t.source_name for t in digest.headlines_of(sessione, io.id, GIORNO)] == ["a"]
