"""Da un indirizzo scritto a mano alla fonte: il nome e l'indirizzo che si legge davvero."""

import pytest
from siti_finti import SitiFinti

from daylog import sources
from daylog.sources import FoundSource, NotASource, SourceUnavailable


@pytest.fixture
def siti():
    siti = SitiFinti()
    yield siti
    siti.chiudi()


def feed(nome: str) -> str:
    return f'<rss version="2.0"><channel><title>{nome}</title></channel></rss>'


def cerca(url: str) -> FoundSource:
    return sources.discover(url, allow_private=True)


def test_un_feed_e_gia_la_fonte(siti):
    url = siti.pubblica("/rss.xml", feed("Formula &amp; Finta"))

    assert cerca(url) == FoundSource(name="Formula & Finta", url=url)


def test_di_un_canale_youtube_trova_il_feed_dichiarato_nella_pagina(siti):
    dichiarato = siti.pubblica("/feeds/videos.xml?channel_id=UC1", feed("Canale Finto"))
    canale = siti.pubblica(
        "/@canale",
        f"""<html><head>
          <link rel="stylesheet" href="/stile.css">
          <link rel="alternate" type="application/rss+xml" title="RSS" href="{dichiarato}">
        </head></html>""",
    )

    assert cerca(canale) == FoundSource(name="Canale Finto", url=dichiarato)


def test_tra_piu_feed_dichiarati_prende_il_primo_anche_con_indirizzo_relativo(siti):
    articoli = siti.pubblica("/articoli.xml", feed("Articoli"))
    siti.pubblica("/commenti.xml", feed("Commenti"))
    sito = siti.pubblica(
        "/",
        """<link rel="alternate" type="application/atom+xml" href="/articoli.xml">
           <link rel="alternate" type="application/rss+xml" href="/commenti.xml">""",
    )

    assert cerca(sito) == FoundSource(name="Articoli", url=articoli)


@pytest.mark.parametrize("pagina", ["/", "/notizie", "/notizie/"])
def test_senza_un_feed_dichiarato_prova_ad_aggiungere_feed(siti, pagina):
    sito = siti.pubblica(pagina, "<html>niente feed qui</html>")
    atteso = siti.pubblica(f"{pagina.rstrip('/')}/feed", feed("Notizie"))

    assert cerca(sito) == FoundSource(name="Notizie", url=atteso)


def test_un_sito_senza_feed_non_e_una_fonte(siti):
    with pytest.raises(NotASource):
        cerca(siti.pubblica("/", "<html>niente feed qui</html>"))


def test_un_sito_che_non_risponde_non_e_disponibile(siti):
    with pytest.raises(SourceUnavailable):
        cerca(siti.url("/non-esiste"))


def test_un_feed_senza_nome_prende_quello_del_sito(siti):
    assert cerca(siti.pubblica("/rss.xml", feed(""))).name == "127.0.0.1"


@pytest.mark.parametrize(
    "indirizzo", ["ilpost.it", "https://www.ilpost.it/", "https://www.ilpost.it/feed/"]
)
def test_il_post_si_legge_dalla_sua_sitemap(indirizzo):
    assert sources.discover(indirizzo) == FoundSource(
        name="Il Post", url="https://www.ilpost.it/sitemaps/sitemap-posts-index.xml"
    )


def test_anche_la_ricerca_rifiuta_gli_indirizzi_interni(siti):
    with pytest.raises(SourceUnavailable, match="non ammesso"):
        sources.discover(siti.pubblica("/rss.xml", feed("Interno")))
