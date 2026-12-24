"""La pagina della rassegna, provata via HTTP: quella di oggi e quelle passate."""

from datetime import UTC, date, datetime

import pytest

from daylog import digest, sources
from daylog.sources import Headline


@pytest.fixture
def rassegna(sessione, io):
    """Compone la rassegna di un giorno con i titoli dati, divisi per argomento."""

    def _rassegna(giorno: date, titoli: dict[str, list[str]], utente=io):
        # L'ora non è quella di Roma: d'inverno qui sono le 5:30, a Roma le 6:30
        uscita = datetime(giorno.year, giorno.month, giorno.day, 5, 30, tzinfo=UTC)
        contenuto = {}
        for argomento, nomi in titoli.items():
            url = f"https://example.com/{giorno}/{argomento}"
            sources.add(sessione, utente.id, f"Fonte {argomento}", url, argomento)
            contenuto[url] = [
                Headline(n, f"https://example.com/{giorno}/{n}", uscita) for n in nomi
            ]
        digest.compose(
            sessione, utente.id, giorno, uscita, read=lambda url, *_: contenuto.get(url, [])
        )

    return _rassegna


def test_la_rassegna_di_oggi_e_divisa_per_argomento(client, oggi, rassegna):
    rassegna(oggi, {"Magic": ["Carte nuove"], "Formula 1": ["Gara", "Prove"]})

    pagina = client.get("/digest").text

    posizioni = [
        pagina.index(testo)
        for testo in ["<h2>Formula 1</h2>", "Gara", "Prove", "<h2>Magic</h2>", "Carte nuove"]
    ]
    assert posizioni == sorted(posizioni)


def test_un_titolo_apre_l_originale_in_un_altra_scheda_con_fonte_e_ora_di_roma(
    client, oggi, rassegna
):
    rassegna(oggi, {"Motori": ["Gara"]})

    pagina = client.get("/digest").text

    link = f'<a href="https://example.com/{oggi}/Gara" target="_blank" rel="noopener noreferrer">'
    # Titolo, fonte e ora stanno tutti nel link: si tocca la riga intera
    riga = pagina.split(link)[1].split("</a>")[0]
    assert "Gara" in riga
    assert "Fonte Motori · 06:30" in riga


def test_un_titolo_non_diventa_html(client, oggi, rassegna):
    rassegna(oggi, {"Motori": ["<script>alert(1)</script>"]})

    assert "<script>alert(1)" not in client.get("/digest").text


def test_senza_fonti_la_pagina_dice_come_cominciare(client):
    risposta = client.get("/digest")

    assert risposta.status_code == 200
    assert 'href="/sources"' in risposta.text.split("<main>")[1]


def test_se_oggi_non_c_e_ancora_porta_all_ultima(client, rassegna):
    rassegna(date(2026, 11, 13), {"Motori": ["Gara"]})

    contenuto = client.get("/digest").text.split("<main>")[1]

    assert "Nessuna rassegna" in contenuto
    assert 'href="/digest/2026-11-13"' in contenuto
    assert "Gara" not in contenuto


def test_si_passa_da_una_rassegna_all_altra_saltando_i_giorni_senza(client, oggi, rassegna):
    rassegna(date(2026, 11, 10), {"A": ["Prima"]})
    rassegna(date(2026, 11, 13), {"B": ["Seconda"]})
    rassegna(oggi, {"C": ["Terza"]})

    pagina = client.get("/digest/2026-11-13").text

    assert "<h1>Venerdì 13 novembre</h1>" in pagina
    assert "Seconda" in pagina and "Prima" not in pagina and "Terza" not in pagina
    assert 'href="/digest/2026-11-10"' in pagina
    assert f'href="/digest/{oggi}"' in pagina
    assert "successiva" not in client.get("/digest").text
    assert "precedente" not in client.get("/digest/2026-11-10").text


def test_non_si_vede_la_rassegna_di_un_altro(client, oggi, altro, rassegna):
    rassegna(oggi, {"Suo": ["Segreto"]}, utente=altro)
    rassegna(date(2026, 11, 10), {"Suo": ["Vecchio"]}, utente=altro)

    contenuto = client.get("/digest").text.split("<main>")[1]

    assert "Segreto" not in contenuto
    assert "/digest/2026-11-10" not in contenuto


def test_dal_menu_si_arriva_alla_rassegna(client):
    assert '<a href="/digest" aria-current="page">Rassegna</a>' in client.get("/digest").text


def test_con_le_fonti_tutte_spente_dalla_rassegna_si_arriva_comunque_alle_fonti(
    client, sessione, io, oggi, rassegna
):
    rassegna(oggi, {"Motori": ["Gara"]})
    [fonte] = sources.list_sources(sessione, io.id)
    sources.set_active(sessione, io.id, fonte.id, False)

    assert '<a href="/sources">' in client.get("/digest").text
