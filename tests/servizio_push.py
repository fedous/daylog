"""Un servizio push finto: un server HTTP locale al posto di quello di Google.

daylog cifra e spedisce davvero; qui si decide la risposta e si decifra come farebbe il browser.
"""

import base64
import json
from dataclasses import dataclass, field
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import http_ece
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def base64url(dati: bytes) -> str:
    return base64.urlsafe_b64encode(dati).rstrip(b"=").decode()


def chiave_vapid() -> str:
    """Una chiave privata VAPID nuova, nel formato delle variabili d'ambiente."""
    segreto = ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value
    return base64url(segreto.to_bytes(32, "big"))


@dataclass
class Browser:
    """Un browser iscritto: tiene la chiave privata, e a daylog dà solo quella pubblica."""

    endpoint: str
    chiave: ec.EllipticCurvePrivateKey = field(
        default_factory=lambda: ec.generate_private_key(ec.SECP256R1())
    )
    segreto: bytes = b"0123456789abcdef"

    @property
    def p256dh(self) -> str:
        punto = self.chiave.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        return base64url(punto)

    @property
    def auth(self) -> str:
        return base64url(self.segreto)

    def decifra(self, corpo: bytes) -> dict:
        testo = http_ece.decrypt(
            corpo, private_key=self.chiave, auth_secret=self.segreto, version="aes128gcm"
        )
        return json.loads(testo)


class ServizioPush:
    """Risponde 201, o lo stato scritto in `stati` per quel percorso, e ricorda le richieste."""

    def __init__(self) -> None:
        self.stati: dict[str, int] = {}
        # Message e non dict: i nomi delle intestazioni HTTP non distinguono le maiuscole
        self.ricevute: dict[str, tuple[Message, bytes]] = {}
        servizio = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                corpo = self.rfile.read(int(self.headers["Content-Length"]))
                servizio.ricevute[self.path] = (self.headers, corpo)
                self.send_response(servizio.stati.get(self.path, 201))
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args) -> None:
                """Niente righe di log nell'output dei test."""

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=self.server.serve_forever, daemon=True).start()

    def browser(self, nome: str, stato: int = 201) -> Browser:
        self.stati[f"/{nome}"] = stato
        return Browser(f"http://127.0.0.1:{self.server.server_port}/{nome}")

    def browser_irraggiungibile(self) -> Browser:
        """Un browser il cui servizio push è spento: la connessione viene rifiutata."""
        spento = ServizioPush()
        browser = spento.browser("spento")
        spento.chiudi()
        return browser

    def chiudi(self) -> None:
        self.server.shutdown()
        self.server.server_close()
