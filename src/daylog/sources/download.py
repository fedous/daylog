"""Scaricare una pagina scritta da altri, con dei limiti: tempo, dimensione e indirizzi ammessi."""

import ipaddress
import socket
import time
from urllib.parse import urljoin, urlsplit

import requests
import urllib3

# Ogni attesa della rete, e tutta la lettura della pagina
TIMEOUT_SECONDS = 10
DEADLINE_SECONDS = 20
MAX_BYTES = 5_000_000
MAX_REDIRECTS = 5
# Chi siamo, detto chiaramente
HEADERS = {"User-Agent": "daylog/0.1 (+https://github.com/fedous/daylog)"}


class SourceUnavailable(Exception):
    """La pagina non si può leggere: sito spento, lento, enorme, o indirizzo non ammesso."""


def download(url: str, allow_private: bool = False) -> bytes:
    """Il contenuto della pagina. I redirect si seguono a mano, per controllare ogni indirizzo."""
    deadline = time.monotonic() + DEADLINE_SECONDS
    try:
        for _ in range(MAX_REDIRECTS + 1):
            _check_address(url, allow_private)
            with requests.get(
                url, headers=HEADERS, timeout=TIMEOUT_SECONDS, stream=True, allow_redirects=False
            ) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers["Location"])
                    continue
                if response.status_code != 200:
                    raise SourceUnavailable(f"il sito ha risposto {response.status_code}")
                return _read_body(response, deadline)
    except (requests.RequestException, urllib3.exceptions.HTTPError) as exc:
        raise SourceUnavailable("il sito non risponde") from exc
    raise SourceUnavailable("troppi redirect")


def _read_body(response: requests.Response, deadline: float) -> bytes:
    body = bytearray()
    # read1 restituisce quello che è arrivato, senza aspettare di riempire il blocco:
    # così il tempo si controlla anche con un sito che manda pochi byte alla volta
    while chunk := response.raw.read1(65536, decode_content=True):
        body += chunk
        if len(body) > MAX_BYTES:
            raise SourceUnavailable("pagina troppo grande")
        if time.monotonic() > deadline:
            raise SourceUnavailable("sito troppo lento")
    return bytes(body)


def _check_address(url: str, allow_private: bool) -> None:
    """Solo pagine web pubbliche: il server non deve aprire indirizzi della rete in cui gira."""
    refused = SourceUnavailable("indirizzo non ammesso")
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError as exc:
        raise refused from exc
    if parts.scheme not in ("http", "https") or not host:
        raise refused
    if allow_private:
        return
    try:
        found = socket.getaddrinfo(host, port or 443, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as exc:
        raise SourceUnavailable("sito non trovato") from exc
    if not all(_is_public(address[4][0]) for address in found):
        raise refused


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    # Un indirizzo IPv4 scritto dentro uno IPv6 vale per quello che è davvero
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast
