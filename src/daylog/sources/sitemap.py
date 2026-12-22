"""Le sitemap, per i siti che non hanno un feed: danno gli indirizzi, il resto sta nelle pagine."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from html.parser import HTMLParser
from xml.etree import ElementTree

# Un indice può elencare centinaia di sitemap: se ne aprono al massimo queste
MAX_SITEMAPS = 3
# Il mese nel nome di una sitemap: sitemap-2026-12.xml
MONTH_IN_NAME = re.compile(r"(\d{4}-\d{2})\.xml$")
# Il giorno negli indirizzi dei giornali: /2026/12/22/titolo/
DAY_IN_PATH = re.compile(r"/(\d{4})/(\d{2})/(\d{2})/")

# Le rubriche de Il Post che escono ogni giorno e non sono notizie
FIXED_COLUMNS = re.compile(r"/(peanuts-|le-prime-pagine-di-oggi)")


@dataclass(frozen=True)
class Page:
    title: str
    published: datetime | None


def is_sitemap(content: bytes) -> bool:
    return re.search(rb"<(urlset|sitemapindex)\b", content[:2000]) is not None


def article_urls(
    content: bytes, first: date, last: date, fetch: Callable[[str], bytes]
) -> list[str]:
    """Gli indirizzi degli articoli usciti tra i due giorni compresi, i giorni più recenti prima."""
    root = ElementTree.fromstring(content)
    if root.tag.endswith("sitemapindex"):
        useful = [url for url, modified in _locations(root) if _covers(url, modified, first, last)]
        contents = [fetch(url) for url in useful[:MAX_SITEMAPS]]
        urls = [url for c in contents for url in article_urls(c, first, last, fetch)]
        return sorted(urls, key=_day, reverse=True)
    return [
        url
        for url, _ in _locations(root)
        if (day := _day(url)) and first <= day <= last and not FIXED_COLUMNS.search(url)
    ]


def _covers(url: str, modified: str, first: date, last: date) -> bool:
    """Se la sitemap può avere articoli di quei giorni.

    Il mese nel nome vale più della data di modifica: gli articoli vecchi si ritoccano spesso.
    """
    if month := MONTH_IN_NAME.search(url):
        return f"{first:%Y-%m}" <= month[1] <= f"{last:%Y-%m}"
    return modified[:10] >= first.isoformat()


def _locations(root: ElementTree.Element) -> list[tuple[str, str]]:
    """Indirizzo e data di modifica di ogni voce."""
    return [
        (entry.findtext("{*}loc", "").strip(), entry.findtext("{*}lastmod", "").strip())
        for entry in root
    ]


def _day(url: str) -> date | None:
    match = DAY_IN_PATH.search(url)
    try:
        return date(*map(int, match.groups())) if match else None
    except ValueError:
        return None


class _MetaTags(HTMLParser):
    """Raccoglie i <meta property="..." content="..."> di una pagina."""

    def __init__(self) -> None:
        super().__init__()
        self.found: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "meta" and values.get("property"):
            self.found.setdefault(values["property"], values.get("content") or "")


def read_page(content: bytes) -> Page:
    parser = _MetaTags()
    parser.feed(content.decode("utf-8", errors="replace"))
    try:
        published = datetime.fromisoformat(parser.found.get("article:published_time", ""))
    except ValueError:
        published = None
    # Senza fuso non si sa che ora sia davvero
    if published and published.tzinfo is None:
        published = None
    return Page(parser.found.get("og:title", ""), published)
