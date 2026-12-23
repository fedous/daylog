"""La lettura di una fonte: dall'indirizzo ai suoi titoli."""

import html
import re
from calendar import timegm
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from xml.etree import ElementTree

import feedparser

from daylog.deps import ROME
from daylog.sources.download import SourceUnavailable, download
from daylog.sources.sitemap import article_urls, is_sitemap, read_page

# Alcune pagine non servono (fuori orario, senza titolo): dopo un po' si smette di cercare
MAX_PAGES_PER_HEADLINE = 3
YOUTUBE_SHORTS = "https://www.youtube.com/shorts/"


@dataclass(frozen=True)
class Headline:
    """Una novità di una fonte, con il link all'originale."""

    title: str
    url: str
    published: datetime


class NotASource(Exception):
    """La pagina si legge, ma non è un feed né una sitemap."""


def read(
    url: str, since: datetime, until: datetime, limit: int, allow_private: bool = False
) -> list[Headline]:
    """I titoli usciti tra since e until, dal più recente, al massimo limit."""
    fetch = partial(download, allow_private=allow_private)
    content = fetch(url)
    if is_sitemap(content):
        headlines = _from_sitemap(content, since, until, limit, fetch)
    else:
        feed = feedparser.parse(content)
        if not feed.get("version"):
            raise NotASource(url)
        headlines = [
            h for h in map(_from_entry, feed.entries) if h and since <= h.published <= until
        ]
    headlines.sort(key=lambda h: h.published, reverse=True)
    return headlines[:limit]


def _from_sitemap(
    content: bytes, since: datetime, until: datetime, limit: int, fetch: Callable[[str], bytes]
) -> list[Headline]:
    """Apre le pagine una alla volta, e si ferma quando ha abbastanza titoli."""
    first, last = since.astimezone(ROME).date(), until.astimezone(ROME).date()
    try:
        urls = article_urls(content, first, last, fetch)
    except ElementTree.ParseError as exc:
        raise NotASource("sitemap non valida") from exc
    headlines: list[Headline] = []
    for url in urls[: limit * MAX_PAGES_PER_HEADLINE]:
        try:
            page = read_page(fetch(url))
        except SourceUnavailable:
            continue
        title = plain_text(page.title)
        if title and page.published and since <= page.published <= until:
            headlines.append(Headline(title, url, page.published.astimezone(UTC)))
        if len(headlines) == limit:
            break
    return headlines


def _from_entry(entry: feedparser.FeedParserDict) -> Headline | None:
    """None se la voce non serve: incompleta, con un link che non è una pagina web, o uno Short."""
    title = plain_text(entry.get("title", ""))
    url = _article_url(entry)
    published = entry.get("published_parsed")
    if not published and "updated_parsed" in entry:
        published = entry.updated_parsed
    if not title or not published or not url.startswith(("http://", "https://")):
        return None
    if url.startswith(YOUTUBE_SHORTS):
        return None
    return Headline(title, url, datetime.fromtimestamp(timegm(published), UTC))


def _article_url(entry: feedparser.FeedParserDict) -> str:
    """Il link alla pagina dell'articolo.

    entry.link da solo non basta: se un allegato ha l'indirizzo dentro il tag invece che in href
    (es. le immagini di DDay), feedparser ci mette quello.
    """
    for link in entry.get("links", []):
        if link.get("rel") == "alternate" and link.get("type") == "text/html" and link.get("href"):
            return link["href"]
    return entry.get("link", "")


def plain_text(markup: str) -> str:
    """Il testo senza tag e su una riga sola: i feed sono scritti da altri, e possono avere HTML."""
    without_scripts = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", markup)
    text = html.unescape(re.sub(r"<[^>]+>", "", without_scripts))
    return " ".join(text.split())
