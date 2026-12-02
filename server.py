"""Servidor mínimo do site (só a biblioteca padrão do Python). Serve a pasta public/.

    python server.py            porta de PORT (o Railway define) ou 8000

- Cabeçalhos de segurança em toda resposta; HTML e CSS/JS sempre revalidados, imagens com cache de um dia.
- /saude responde "ok" (para o health check).
- Caminho inexistente devolve public/404.html com status 404; nunca sai da pasta public/.
"""
from __future__ import annotations

import os
import sys
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent / "public"

CABECALHOS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
}


class Manipulador(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".webp": "image/webp", ".svg": "image/svg+xml", ".js": "text/javascript", ".css": "text/css", "": "application/octet-stream"}

    def end_headers(self) -> None:
        for k, v in CABECALHOS.items():
            self.send_header(k, v)
        caminho = self.path.split("?", 1)[0].lower()
        if caminho.endswith((".webp", ".png", ".jpg", ".svg", ".ico")):
            self.send_header("Cache-Control", "public, max-age=86400")
        else:
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _saude(self) -> bool:
        if self.path.split("?", 1)[0] != "/saude":
            return False
        corpo = b"ok"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)
        return True

    def do_GET(self) -> None:
        if not self._saude():
            super().do_GET()

    def do_HEAD(self) -> None:
        if not self._saude():
            super().do_HEAD()

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        pagina = PUBLIC / "404.html"
        if code == HTTPStatus.NOT_FOUND and pagina.is_file():
            corpo = pagina.read_bytes()
            self.send_response(HTTPStatus.NOT_FOUND)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corpo)
            return
        super().send_error(code, message, explain)

    def log_message(self, formato: str, *args: object) -> None:  # um log por linha, sem IP
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), formato % args))


def criar(porta: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, porta), partial(Manipulador, directory=str(PUBLIC)))


if __name__ == "__main__":
    porta = int(os.environ.get("PORT", "8000"))
    print(f"SONHE no ar em http://0.0.0.0:{porta}", flush=True)
    criar(porta).serve_forever()
