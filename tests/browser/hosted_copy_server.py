"""Serve an exported copy of the demo on this computer the way its host would.

    python3 tests/browser/hosted_copy_server.py SITE [--port 8790]

SITE is a folder written by `python3 -m traceability.demo_export --out SITE --live`. Static files are
served as they are. A request to /api/run, GET or POST, goes to the function the export wrote, api/run.py,
which is loaded from SITE and imports only the code the export put beside it. Nothing under /_function/ is served,
as on the host. With ANTHROPIC_API_KEY set the function runs the agent. Without it, every run is
refused with a message, which is what a host with no key does.

Run this from outside the repository folder, or with `python3 -I`, so the function's own copy of the
code is the one that is imported. It listens on the loopback address only.
"""

import argparse
import asyncio
import importlib.util
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


def load_function(site):
    spec = importlib.util.spec_from_file_location("hosted_run", site / "api" / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.app


class Handler(SimpleHTTPRequestHandler):
    function = None

    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/run" and self.function is not None:
            return self.run(url)
        if url.path.startswith(("/_function/", "/api/")):
            self.send_response(307)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        return super().do_GET()

    def do_POST(self):
        url = urlparse(self.path)
        if url.path == "/api/run" and self.function is not None:
            return self.run(url, self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        self.send_error(405)
        return None

    def run(self, url, body=b""):
        scope = {"type": "http", "method": self.command, "path": url.path, "query_string": url.query.encode("utf-8"),
                 "headers": [(name.lower().encode("latin-1"), value.encode("latin-1")) for name, value in self.headers.items()]}

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            if message["type"] == "http.response.start":
                self.send_response(message["status"])
                for name, value in message["headers"]:
                    self.send_header(name.decode("latin-1"), value.decode("latin-1"))
                self.send_header("Connection", "close")
                self.end_headers()
            elif message.get("body"):
                self.wfile.write(message["body"])
                self.wfile.flush()

        self.close_connection = True
        try:
            asyncio.run(type(self).function(scope, receive, send))
        except OSError:
            pass  # the reader left


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("site", type=Path)
    parser.add_argument("--port", type=int, default=8790)
    args = parser.parse_args()
    site = args.site.resolve()
    if not (site / "index.html").is_file():
        parser.exit(1, f"{site} is not an exported copy\n")
    if (site / "api" / "run.py").is_file():
        Handler.function = staticmethod(load_function(site))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(site)))
    kind = "with live runs" if Handler.function else "read-only"
    print(f"Hosted copy at http://127.0.0.1:{server.server_address[1]}/ ({kind}). Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    sys.exit(main())
