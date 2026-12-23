"""Start the dashboard with `python -m playground.markets`."""

import argparse
import json
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playground.markets.dashboard import get_dashboard

HERE = Path(__file__).parent
# The only files that can be requested. Nothing else on the computer is reachable.
FILES = {
    "/": ("page.html", "text/html"),
    "/page.css": ("page.css", "text/css"),
    "/page.js": ("page.js", "text/javascript"),
}
SECURITY_HEADERS = {
    # The browser may only load and contact this program, never another website.
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        # Refuse requests that another website routed here under its own name.
        if self.headers.get("Host") not in self.own_addresses():
            self.reply(403, "text/plain", b"Forbidden")
        elif self.path in FILES:
            name, content_type = FILES[self.path]
            self.reply(200, content_type, (HERE / name).read_bytes())
        elif self.path == "/api/markets":
            data = json.dumps(asdict(get_dashboard()), default=str)  # str() turns dates into text
            self.reply(200, "application/json", data.encode())
        else:
            self.reply(404, "text/plain", b"Not found")

    def own_addresses(self) -> set[str]:
        port = self.connection.getsockname()[1]
        return {f"127.0.0.1:{port}", f"localhost:{port}"}

    def reply(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for header, value in SECURITY_HEADERS.items():
            self.send_header(header, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Keep the terminal quiet instead of printing every request."""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Daily crypto, currency and stock index dashboard."
    )
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="don't open the page")
    args = parser.parse_args()

    try:
        # 127.0.0.1 means only this computer can open the page.
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as error:
        parser.error(f"can't use port {args.port} ({error.strerror}). Try --port {args.port + 1}")

    url = f"http://127.0.0.1:{args.port}"
    print(f"Dashboard running at {url}  (press Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
