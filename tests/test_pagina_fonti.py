"""La pagina delle fonti, provata via HTTP: aggiungere, modificare, spegnere ed eliminare."""

from functools import partial

import pytest
from pannelli import pannelli
from siti_finti import SitiFinti

from daylog import sources
from daylog.main import app
from daylog.sources.routes import get_discover


@pytest.fixture
def siti():
    """I siti finti stanno su 127.0.0.1: solo qui la ricerca accetta anche indirizzi interni."""
    siti = SitiFinti()
    app.dependency_overrides[get_discover] = lambda: partial(sources.discover, allow_private=True)
    yield siti
    siti.chiudi()


def feed(siti: SitiFinti, nome: str) -> str:
    return siti.pubblica(
        f"/{nome}", f'<rss version="2.0"><channel><title>{nome}</title></channel></rss>'
    )


def test_una_fonte_aggiunta_compare_sotto_il_suo_argomento(client, siti):
    dati = {"url": feed(siti, "FormulaFinta"), "topic": " Formula 1 "}

    risposta = client.post("/sources", data=dati, follow_redirects=False)

    assert risposta.status_code == 303
    assert risposta.headers["location"] == "/sources"
    pagina = client.get("/sources").text
    assert pagina.index("<h2>Formula 1</h2>") < pagina.index("FormulaFinta")


def test_gli_argomenti_sono_in_ordine_alfabetico_e_suggeriti_nel_form(client, siti):
    for nome, argomento in [("a", "Magic"), ("b", "Formula 1"), ("c", "Magic")]:
        client.post("/sources", data={"url": feed(siti, nome), "topic": argomento})

    pagina = client.get("/sources").text

    assert pagina.index("<h2>Formula 1</h2>") < pagina.index("<h2>Magic</h2>")
    assert pagina.count("<h2>Magic</h2>") == 1
    assert pagina.count('<option value="Magic">') == 1


def test_un_argomento_scritto_con_altre_maiuscole_e_lo_stesso(client, siti):
    client.post("/sources", data={"url": feed(siti, "a"), "topic": "Formula 1"})

    pagina = client.post("/sources", data={"url": feed(siti, "b"), "topic": "formula 1"}).text

    assert "<h2>Formula 1</h2>" in pagina
    assert "<h2>formula 1</h2>" not in pagina


def test_un_sito_senza_feed_da_un_messaggio_e_tiene_quello_che_ho_scritto(client, siti):
    url = siti.pubblica("/", "<html>niente feed</html>")

    risposta = client.post("/sources", data={"url": url, "topic": "Varie"})

    assert risposta.status_code == 422
    assert "non ho trovato un feed" in risposta.text
    assert f'value="{url}"' in risposta.text
    assert 'value="Varie"' in risposta.text


def test_un_sito_che_non_risponde_da_un_messaggio(client, siti):
    risposta = client.post("/sources", data={"url": siti.url("/spento"), "topic": "Varie"})

    assert risposta.status_code == 422
    assert "il sito ha risposto 404" in risposta.text


def test_la_stessa_fonte_non_si_aggiunge_due_volte(client, siti):
    dati = {"url": feed(siti, "FormulaFinta"), "topic": "Formula 1"}
    client.post("/sources", data=dati)

    risposta = client.post("/sources", data=dati)

    assert risposta.status_code == 422
    assert "già tra le fonti" in risposta.text


def test_l_argomento_non_puo_essere_vuoto(client, siti):
    risposta = client.post("/sources", data={"url": feed(siti, "a"), "topic": "  "})

    assert risposta.status_code == 422
    assert "argomento" in risposta.text


@pytest.fixture
def fonte(sessione, io):
    return sources.add(sessione, io.id, "DTM - Storie", "https://example.com/feed", "Motori")


def test_nome_e_argomento_si_possono_cambiare(client, fonte):
    pagina = client.post(
        f"/sources/{fonte.id}", data={"name": "Motorsport", "topic": "Formula 1"}
    ).text

    assert "Motorsport" in pagina
    assert "<h2>Formula 1</h2>" in pagina
    assert "DTM - Storie" not in pagina
    assert "<h2>Motori</h2>" not in pagina


def test_l_argomento_della_fonte_si_puo_riscrivere_con_altre_maiuscole(client, fonte):
    pagina = client.post(f"/sources/{fonte.id}", data={"name": "M", "topic": "MOTORI"}).text

    assert "<h2>MOTORI</h2>" in pagina


@pytest.mark.parametrize("dati", [{"name": " ", "topic": "x"}, {"name": "x", "topic": " "}])
def test_nome_e_argomento_non_possono_restare_vuoti(client, fonte, dati):
    risposta = client.post(f"/sources/{fonte.id}", data=dati)

    assert risposta.status_code == 422
    assert "DTM - Storie" in risposta.text


def test_una_fonte_si_spegne_e_si_riaccende(client, sessione, io, fonte):
    pagina = client.post(f"/sources/{fonte.id}/active", data={"active": "false"}).text
    assert "Riaccendi" in pagina
    assert sources.list_sources(sessione, io.id, active_only=True) == []

    pagina = client.post(f"/sources/{fonte.id}/active", data={"active": "true"}).text
    assert "Spegni" in pagina
    assert sources.list_sources(sessione, io.id, active_only=True) == [fonte]


def test_ogni_fonte_e_una_riga_chiusa_che_dice_se_e_spenta(client, sessione, io, fonte):
    spenta = sources.add(sessione, io.id, "Vecchia", "https://example.com/vecchia", "Motori")
    sources.set_active(sessione, io.id, spenta.id, False)

    assert pannelli(client.get("/sources").text) == {
        "Aggiungi una fonte": False,
        "DTM - Storie": False,
        "Vecchia spenta": False,
    }


def test_senza_fonti_il_form_per_aggiungerne_una_e_gia_aperto(client):
    assert pannelli(client.get("/sources").text) == {"Aggiungi una fonte": True}


def test_con_un_errore_si_apre_il_form_da_correggere(client, siti, fonte):
    aggiunta = client.post("/sources", data={"url": siti.url("/spento"), "topic": "Varie"})
    modifica = client.post(f"/sources/{fonte.id}", data={"name": " ", "topic": "x"})

    assert pannelli(aggiunta.text) == {"Aggiungi una fonte": True, "DTM - Storie": False}
    assert pannelli(modifica.text) == {"Aggiungi una fonte": False, "DTM - Storie": True}


def test_una_fonte_eliminata_sparisce_con_il_suo_argomento(client, fonte):
    pagina = client.post(f"/sources/{fonte.id}/delete").text

    assert "DTM - Storie" not in pagina
    assert "Motori" not in pagina


@pytest.mark.parametrize("azione", ["", "/active", "/delete"])
def test_le_fonti_di_un_altro_non_si_toccano(client, sessione, altro, azione):
    sua = sources.add(sessione, altro.id, "Sua", "https://example.com/feed", "Suo")

    risposta = client.post(
        f"/sources/{sua.id}{azione}", data={"name": "x", "topic": "x", "active": "false"}
    )

    assert risposta.status_code == 404
    assert "Sua" not in client.get("/sources").text
    assert sua.name == "Sua" and sua.active


def test_due_utenti_possono_seguire_la_stessa_fonte(sessione, io, altro):
    for utente in (io, altro):
        sources.add(sessione, utente.id, "Finta", "https://example.com/feed", "Varie")

    assert len(sources.list_sources(sessione, io.id)) == 1


def test_il_nome_di_una_fonte_non_diventa_html(client, sessione, io):
    sources.add(sessione, io.id, "<script>alert(1)</script>", "https://example.com/feed", "Varie")

    assert "<script>alert(1)" not in client.get("/sources").text


def test_dalla_rassegna_si_arriva_alle_fonti(client):
    assert '<a href="/sources">' in client.get("/digest").text.split("<main>")[1]
