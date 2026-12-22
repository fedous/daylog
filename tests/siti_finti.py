"""Siti finti: un server HTTP locale al posto dei giornali e di YouTube."""

import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


class SitiFinti:
    """Risponde con le pagine pubblicate dal test, e ricorda quali sono state chieste."""

    def __init__(self) -> None:
        self.pagine: dict[str, tuple[int, dict[str, str], bytes]] = {}
        self.attese: dict[str, float] = {}
        self.chieste: list[str] = []
        siti = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                siti.chieste.append(self.path)
                stato, intestazioni, corpo = siti.pagine.get(self.path, (404, {}, b""))
                self.send_response(stato)
                for nome, valore in intestazioni.items():
                    self.send_header(nome, valore)
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                try:
                    if attesa := siti.attese.get(self.path):
                        # Un sito che manda la risposta a gocce, senza mai fermarsi del tutto
                        for i in range(len(corpo)):
                            self.wfile.write(corpo[i : i + 1])
                            time.sleep(attesa)
                    else:
                        self.wfile.write(corpo)
                except BrokenPipeError, ConnectionResetError:
                    pass  # daylog ha smesso di leggere

            def log_message(self, *args) -> None:
                """Niente righe di log nell'output dei test."""

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.server.block_on_close = False
        Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def url(self, percorso: str) -> str:
        return f"http://127.0.0.1:{self.server.server_port}{percorso}"

    def pubblica(
        self, percorso: str, corpo: str | bytes, stato: int = 200, attesa: float = 0, **intestazioni
    ) -> str:
        """Mette online una pagina e ne restituisce l'indirizzo."""
        dati = corpo.encode() if isinstance(corpo, str) else corpo
        self.pagine[percorso] = (stato, intestazioni, dati)
        if attesa:
            self.attese[percorso] = attesa
        return self.url(percorso)

    def chiudi(self) -> None:
        self.server.shutdown()
        self.server.server_close()
