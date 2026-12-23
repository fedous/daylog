"""Trovare la fonte: da un indirizzo scritto a mano a quello che daylog sa leggere."""

from dataclasses import dataclass
from functools import partial
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import feedparser

from daylog.sources.download import SourceUnavailable, download
from daylog.sources.reader import NotASource, plain_text
from daylog.sources.sitemap import is_sitemap

FEED_TYPES = ("application/rss+xml", "application/atom+xml")


@dataclass(frozen=True)
class FoundSource:
    name: str
    url: str


# I siti che non danno il feed ai programmi, ma pubblicano una sitemap degli articoli (ADR-DAY-010)
WITHOUT_FEED = {
    "ilpost.it": FoundSource("Il Post", "https://www.ilpost.it/sitemaps/sitemap-posts-index.xml")
}


def discover(url: str, allow_private: bool = False) -> FoundSource:
    """L'indirizzo può essere un feed, una pagina che ne dichiara uno, o un sito con /feed."""
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    if known := WITHOUT_FEED.get(_site(url)):
        return known
    fetch = partial(download, allow_private=allow_private)
    content = fetch(url)
    if found := _as_source(url, content):
        return found
    for candidate in [*_declared_feeds(url, content), f"{url.rstrip('/')}/feed"]:
        try:
            if found := _as_source(candidate, fetch(candidate)):
                return found
        except SourceUnavailable:
            continue
    raise NotASource(url)


def _site(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").removeprefix("www.")
    except ValueError:
        return ""


def _as_source(url: str, content: bytes) -> FoundSource | None:
    """La fonte, se il contenuto è già un feed o una sitemap."""
    if is_sitemap(content):
        return FoundSource(_site(url), url)
    feed = feedparser.parse(content)
    if not feed.get("version"):
        return None
    return FoundSource(plain_text(feed.feed.get("title", "")) or _site(url), url)


class _FeedLinks(HTMLParser):
    """Raccoglie i <link rel="alternate"> che portano a un feed."""

    def __init__(self) -> None:
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "link" and values.get("type") in FEED_TYPES and values.get("href"):
            self.found.append(values["href"])


def _declared_feeds(url: str, content: bytes) -> list[str]:
    """Il primo basta: i successivi di solito sono i commenti."""
    parser = _FeedLinks()
    parser.feed(content.decode("utf-8", errors="replace"))
    return [urljoin(url, href) for href in parser.found[:1]]
