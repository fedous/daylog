"""La lettura di una fonte: da un indirizzo ai titoli nuovi, con link e data."""

from datetime import UTC, datetime, timedelta

import pytest
from siti_finti import SitiFinti

from daylog import sources
from daylog.sources import Headline, NotASource, SourceUnavailable, download

IERI_ALLE_7 = datetime(2026, 12, 21, 6, 0, tzinfo=UTC)
OGGI_ALLE_7 = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)


@pytest.fixture
def siti():
    siti = SitiFinti()
    yield siti
    siti.chiudi()


def leggi(url: str, limit: int = 5) -> list[Headline]:
    # allow_private: i siti finti stanno su 127.0.0.1, che di norma è rifiutato
    return sources.read(url, since=IERI_ALLE_7, until=OGGI_ALLE_7, limit=limit, allow_private=True)


def test_legge_i_titoli_di_un_feed_rss(siti):
    url = siti.pubblica(
        "/feed",
        """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>Formula Finta</title>
          <item>
            <title>Horner &amp; Elkann: &#8220;ci siamo&#8221;</title>
            <link>https://example.com/horner</link>
            <pubDate>Tue, 22 Dec 2026 06:10:00 +0100</pubDate>
          </item>
        </channel></rss>""",
    )

    assert leggi(url) == [
        Headline(
            title="Horner & Elkann: “ci siamo”",
            url="https://example.com/horner",
            published=datetime(2026, 12, 22, 5, 10, tzinfo=UTC),
        )
    ]


def test_legge_i_titoli_di_un_feed_atom(siti):
    url = siti.pubblica(
        "/feed",
        """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom"><title>Carte Finte</title>
          <entry>
            <title>Podcast 619</title>
            <link rel="alternate" href="https://example.com/619"/>
            <published>2026-12-22T00:15:02Z</published>
            <updated>2026-12-22T09:00:00Z</updated>
          </entry>
        </feed>""",
    )

    assert leggi(url) == [
        Headline(
            title="Podcast 619",
            url="https://example.com/619",
            published=datetime(2026, 12, 22, 0, 15, 2, tzinfo=UTC),
        )
    ]


def test_il_link_e_quello_dell_articolo_e_non_dell_immagine_allegata(siti):
    # Come nel feed di DDay: l'allegato ha l'indirizzo dentro il tag invece che in href
    url = siti.pubblica(
        "/feed",
        """<feed xmlns="http://www.w3.org/2005/Atom"><title>Tecnologia Finta</title>
          <entry>
            <title>Il vetro che produce energia</title>
            <link rel="alternate" type="text/html" href="https://example.com/vetro"/>
            <link rel="enclosure" type="image/jpeg">https://example.com/vetro.jpg</link>
            <published>2026-12-22T05:00:00Z</published>
          </entry>
        </feed>""",
    )

    assert [h.url for h in leggi(url)] == ["https://example.com/vetro"]


def rss(*voci: tuple[str, str, str]) -> str:
    """Un feed RSS con le voci (titolo, link, data) nell'ordine dato."""
    corpo = "".join(
        f"<item><title>{titolo}</title><link>{link}</link><pubDate>{data}</pubDate></item>"
        for titolo, link, data in voci
    )
    return f'<rss version="2.0"><channel><title>Finto</title>{corpo}</channel></rss>'


def test_da_solo_le_novita_dalla_piu_recente_fino_al_massimo(siti):
    url = siti.pubblica(
        "/feed",
        rss(
            ("vecchia", "https://example.com/0", "Mon, 21 Dec 2026 05:59:00 GMT"),
            ("prima", "https://example.com/1", "Mon, 21 Dec 2026 06:00:00 GMT"),
            ("futura", "https://example.com/4", "Tue, 22 Dec 2026 06:01:00 GMT"),
            ("terza", "https://example.com/3", "Tue, 22 Dec 2026 05:00:00 GMT"),
            ("seconda", "https://example.com/2", "Mon, 21 Dec 2026 18:00:00 GMT"),
        ),
    )

    assert [h.title for h in leggi(url)] == ["terza", "seconda", "prima"]
    assert [h.title for h in leggi(url, limit=2)] == ["terza", "seconda"]


def test_salta_le_voci_senza_data_titolo_o_link_web(siti):
    data = "Tue, 22 Dec 2026 05:00:00 GMT"
    url = siti.pubblica(
        "/feed",
        rss(
            ("senza data", "https://example.com/1", ""),
            ("", "https://example.com/2", data),
            ("senza link", "", data),
            ("link pericoloso", "javascript:alert(1)", data),
            ("buona", "https://example.com/3", data),
        ),
    )

    assert [h.title for h in leggi(url)] == ["buona"]


def test_il_titolo_e_testo_semplice_su_una_riga(siti):
    url = siti.pubblica(
        "/feed",
        rss(
            (
                "<![CDATA[Ferrari:\n   <b>nuova</b> <script>alert(1)</script>ala]]>",
                "https://example.com/1",
                "Tue, 22 Dec 2026 05:00:00 GMT",
            )
        ),
    )

    assert [h.title for h in leggi(url)] == ["Ferrari: nuova ala"]


def test_di_youtube_salta_gli_short(siti):
    url = siti.pubblica(
        "/feeds/videos.xml",
        """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">
          <title>Canale Finto</title>
          <entry><yt:videoId>a</yt:videoId><title>Uno short</title>
            <link rel="alternate" href="https://www.youtube.com/shorts/a"/>
            <published>2026-12-22T05:00:00+00:00</published></entry>
          <entry><yt:videoId>b</yt:videoId><title>Un video</title>
            <link rel="alternate" href="https://www.youtube.com/watch?v=b"/>
            <published>2026-12-22T04:00:00+00:00</published></entry>
        </feed>""",
    )

    assert [h.title for h in leggi(url)] == ["Un video"]


def articolo(titolo: str, pubblicato: str) -> str:
    return f"""<html><head><title>{titolo} - Il Finto</title>
        <meta property="og:title" content="{titolo}"/>
        <meta property="article:published_time" content="{pubblicato}"/></head></html>"""


def sitemap(siti: SitiFinti, *percorsi: str) -> str:
    voci = "".join(
        f"<url><loc>{siti.url(p)}</loc><lastmod>2026-12-22</lastmod></url>" for p in percorsi
    )
    return f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{voci}</urlset>'


def test_di_una_sitemap_prende_titolo_e_ora_dalle_pagine(siti):
    siti.pubblica("/2026/12/22/b/", articolo("L&#x27;articolo b", "2026-12-22T06:30:00+01:00"))
    siti.pubblica("/2026/12/21/a/", articolo("Articolo a", "2026-12-21T15:00:00+01:00"))
    siti.pubblica("/2026/12/21/presto/", articolo("Troppo presto", "2026-12-21T06:00:00+01:00"))
    url = siti.pubblica(
        "/sitemap.xml",
        sitemap(
            siti, "/2026/12/22/b/", "/2026/12/21/a/", "/2026/12/21/presto/", "/2026/12/20/vecchio/"
        ),
    )

    assert leggi(url) == [
        Headline(
            "L'articolo b", siti.url("/2026/12/22/b/"), datetime(2026, 12, 22, 5, 30, tzinfo=UTC)
        ),
        Headline("Articolo a", siti.url("/2026/12/21/a/"), datetime(2026, 12, 21, 14, tzinfo=UTC)),
    ]
    assert "/2026/12/20/vecchio/" not in siti.chieste


def test_di_una_sitemap_apre_solo_le_pagine_che_servono(siti):
    percorsi = [f"/2026/12/21/articolo-{n}/" for n in range(20)]
    for percorso in percorsi:
        siti.pubblica(percorso, articolo(percorso, "2026-12-21T15:00:00+01:00"))
    url = siti.pubblica("/sitemap.xml", sitemap(siti, *percorsi))

    assert len(leggi(url, limit=2)) == 2
    assert len(siti.chieste) == 3  # la sitemap e due articoli


def indice(siti: SitiFinti, *sitemap: tuple[str, str]) -> str:
    voci = "".join(
        f"<sitemap><loc>{siti.url(p)}</loc><lastmod>{data}</lastmod></sitemap>"
        for p, data in sitemap
    )
    return (
        f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{voci}</sitemapindex>'
    )


def test_di_un_indice_legge_il_mese_giusto_anche_se_ne_ritoccano_di_vecchi(siti):
    siti.pubblica("/2026/12/21/a/", articolo("Articolo a", "2026-12-21T15:00:00+01:00"))
    siti.pubblica("/sitemap-2026-12.xml", sitemap(siti, "/2026/12/21/a/"))
    url = siti.pubblica(
        "/indice.xml",
        indice(
            siti,
            ("/sitemap-2010-12.xml", "2026-12-22"),
            ("/sitemap-2020-12.xml", "2026-12-22"),
            ("/sitemap-2025-05.xml", "2026-12-22"),
            ("/sitemap-2026-12.xml", "2026-12-21"),
            ("/sitemap-2027-01.xml", "2026-12-22"),
        ),
    )

    assert [h.title for h in leggi(url)] == ["Articolo a"]
    assert siti.chieste == ["/indice.xml", "/sitemap-2026-12.xml", "/2026/12/21/a/"]


def test_di_un_indice_senza_mesi_legge_le_sitemap_modificate_di_recente(siti):
    siti.pubblica("/2026/12/21/a/", articolo("Articolo a", "2026-12-21T15:00:00+01:00"))
    siti.pubblica("/articoli.xml", sitemap(siti, "/2026/12/21/a/"))
    url = siti.pubblica(
        "/indice.xml", indice(siti, ("/pagine.xml", "2026-12-20"), ("/articoli.xml", "2026-12-22"))
    )

    assert [h.title for h in leggi(url)] == ["Articolo a"]
    assert "/pagine.xml" not in siti.chieste


def test_a_cavallo_tra_due_mesi_comincia_dagli_articoli_piu_recenti(siti):
    for percorso, ora in [
        ("/2026/12/31/a/", "2026-12-31T12:00"),
        ("/2027/01/01/b/", "2027-01-01T06:00"),
    ]:
        siti.pubblica(percorso, articolo(percorso, f"{ora}:00+01:00"))
    siti.pubblica("/sitemap-2026-12.xml", sitemap(siti, "/2026/12/31/a/"))
    siti.pubblica("/sitemap-2027-01.xml", sitemap(siti, "/2027/01/01/b/"))
    url = siti.pubblica(
        "/indice.xml",
        indice(
            siti, ("/sitemap-2026-12.xml", "2027-01-01"), ("/sitemap-2027-01.xml", "2027-01-01")
        ),
    )

    capodanno = datetime(2027, 1, 1, 6, 0, tzinfo=UTC)
    letti = sources.read(
        url, since=capodanno - timedelta(days=1), until=capodanno, limit=1, allow_private=True
    )
    assert [h.title for h in letti] == ["/2027/01/01/b/"]


def test_salta_le_rubriche_fisse_del_post(siti):
    percorsi = [
        "/2026/12/22/peanuts-2026-dicembre-22/",
        "/2026/12/22/le-prime-pagine-di-oggi-4771/",
        "/2026/12/22/una-notizia/",
    ]
    for percorso in percorsi:
        siti.pubblica(percorso, articolo(percorso, "2026-12-22T06:00:00+01:00"))

    letti = leggi(siti.pubblica("/sitemap.xml", sitemap(siti, *percorsi)))

    assert [h.title for h in letti] == ["/2026/12/22/una-notizia/"]


UNA_VOCE = ("buona", "https://example.com/1", "Tue, 22 Dec 2026 05:00:00 GMT")


def test_segue_i_redirect(siti):
    siti.pubblica("/feed/", rss(UNA_VOCE))
    url = siti.pubblica("/feed", "", stato=301, Location="/feed/")

    assert [h.title for h in leggi(url)] == ["buona"]


def test_un_sito_che_risponde_con_un_errore_non_e_disponibile(siti):
    with pytest.raises(SourceUnavailable, match="403"):
        leggi(siti.pubblica("/feed", "vietato", stato=403))


def test_un_sito_spento_non_e_disponibile():
    spento = SitiFinti()
    url = spento.url("/feed")
    spento.chiudi()

    with pytest.raises(SourceUnavailable):
        leggi(url)


def test_un_sito_che_risponde_a_gocce_non_blocca_la_lettura(siti, monkeypatch):
    monkeypatch.setattr(download, "DEADLINE_SECONDS", 0.3)
    url = siti.pubblica("/feed", rss(UNA_VOCE), attesa=0.05)

    with pytest.raises(SourceUnavailable, match="lento"):
        leggi(url)


def test_una_risposta_enorme_si_interrompe(siti, monkeypatch):
    monkeypatch.setattr(download, "MAX_BYTES", 1000)

    with pytest.raises(SourceUnavailable, match="grande"):
        leggi(siti.pubblica("/feed", b" " * 1001))


def test_troppi_redirect_si_interrompono(siti):
    with pytest.raises(SourceUnavailable, match="redirect"):
        leggi(siti.pubblica("/giro", "", stato=302, Location="/giro"))


@pytest.mark.parametrize(
    "corpo", ["<html><body>Una pagina</body></html>", "", "<urlset><url></urlset>"]
)
def test_una_pagina_che_non_e_un_feed_non_e_una_fonte(siti, corpo):
    with pytest.raises(NotASource):
        leggi(siti.pubblica("/", corpo))


def test_un_feed_senza_novita_e_una_fonte_vuota(siti):
    assert leggi(siti.pubblica("/feed", rss())) == []


def test_di_una_sitemap_salta_le_pagine_che_non_rispondono(siti):
    siti.pubblica("/2026/12/21/b/", articolo("Articolo b", "2026-12-21T15:00:00+01:00"))
    url = siti.pubblica("/sitemap.xml", sitemap(siti, "/2026/12/21/tolto/", "/2026/12/21/b/"))

    assert [h.title for h in leggi(url)] == ["Articolo b"]


@pytest.mark.parametrize(
    "indirizzo",
    [
        "http://localhost/feed",
        "http://10.0.0.1/feed",
        "http://[::1]/feed",
        "http://169.254.169.254/metadata/instance",  # dove il cloud dà le credenziali
        "http://[::ffff:169.254.169.254]/",
        "file:///etc/passwd",
        "ftp://example.com/feed",
        "https://",
        "non un indirizzo",
    ],
)
def test_rifiuta_gli_indirizzi_interni_e_quelli_non_web(indirizzo):
    with pytest.raises(SourceUnavailable, match="non ammesso"):
        sources.read(indirizzo, since=IERI_ALLE_7, until=OGGI_ALLE_7, limit=5)


def test_rifiuta_un_sito_interno_senza_contattarlo(siti):
    url = siti.pubblica("/feed", rss(UNA_VOCE))

    with pytest.raises(SourceUnavailable, match="non ammesso"):
        sources.read(url, since=IERI_ALLE_7, until=OGGI_ALLE_7, limit=5)
    assert siti.chieste == []


def test_controlla_anche_l_indirizzo_di_arrivo_di_un_redirect(siti):
    with pytest.raises(SourceUnavailable, match="non ammesso"):
        leggi(siti.pubblica("/feed", "", stato=302, Location="file:///etc/passwd"))
