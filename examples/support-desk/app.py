"""The support desk web page: standard library only, for one computer. It has no sign-in, so it listens on 127.0.0.1 only."""
from __future__ import annotations

import json
import os
import signal
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from messages import DeskError, read_messages

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_BODY = 20 << 20
PAGE_SIZE = 50


def make_server(desk, port=8765, sample=False):
    with open(os.path.join(HERE, "page.html"), "rb") as f:
        page = f.read()

    def number(x, default=0):
        try:
            return max(0, int(x))
        except (TypeError, ValueError):
            return default

    def add(b):
        n, skipped = desk.add(read_messages(str(b.get("text", "")), str(b.get("name", ""))))
        return {"added": n, "skipped": skipped}

    actions = {"add": add, "answer": lambda b: desk.answer(number(b.get("id")), b.get("team")), "reopen": lambda b: desk.reopen(number(b.get("id"))),
               "tune": lambda b: desk.start_tuning(), "use": lambda b: desk.use_tuned(), "discard": lambda b: desk.drop_candidate(),
               "shipped": lambda b: desk.back_to_shipped(), "clear": lambda b: desk.clear(),
               "urgency": lambda b: (desk.option("urgency", bool(b.get("on"))), desk.redecide())}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 60

        def send(self, status, body, kind="application/json", extra=()):
            body = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            for k, v in (("content-type", kind), ("content-length", str(len(body))), ("cache-control", "no-store"), ("x-content-type-options", "nosniff"),
                         ("content-security-policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; "
                          "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"), *extra):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def fail(self, status, text):
            self.close_connection = True
            self.send(status, {"error": text}, extra=(("connection", "close"),))

        def ours(self):
            """Only this page may talk to the desk, not another web site open in the same browser."""
            host = self.headers.get("host", "")
            name = host.rsplit(":", 1)[0]
            origin = self.headers.get("origin")
            return name in ("127.0.0.1", "localhost") and (origin is None or origin == f"http://{host}")

        def do_GET(self):
            if not self.ours():
                return self.fail(403, "open the desk at http://127.0.0.1")
            u = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if u.path == "/":
                self.send(200, page, "text/html; charset=utf-8")
            elif u.path == "/api/state":
                self.send(200, {**desk.state(), "sample": sample})
            elif u.path == "/api/messages":
                n, rows = desk.rows(q.get("status"), q.get("team"), q.get("search", ""), PAGE_SIZE, number(q.get("offset")))
                self.send(200, {"total": n, "rows": rows, "page": PAGE_SIZE})
            elif u.path == "/export.csv":
                self.send(200, ("\ufeff" + desk.export()).encode(), "text/csv; charset=utf-8", (("content-disposition", 'attachment; filename="support-desk.csv"'),))
            else:
                self.fail(404, "not found")

        def do_POST(self):
            if not self.ours() or self.headers.get("content-type", "").split(";")[0] != "application/json":
                return self.fail(403, "not allowed")
            n = number(self.headers.get("content-length"), -1)
            if n < 0 or n > MAX_BODY:
                return self.fail(413, "The file is over 20 MB. Split it.")
            action = actions.get(urlsplit(self.path).path.removeprefix("/api/"))
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
                if action is None or not isinstance(body, dict):
                    return self.fail(404, "not found")
                out = action(body)
                self.send(200, out if isinstance(out, dict) else {"ok": True})
            except (DeskError, ValueError) as e:
                self.fail(400, str(e))
            except Exception as e:  # noqa: BLE001
                print(f"desk: {type(e).__name__}: {e}", file=sys.stderr)
                self.fail(500, "Something went wrong. The terminal shows the details.")

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server


def stop_on_signals():
    """Closing the terminal or stopping the process ends like Ctrl+C, so the clean-up always runs."""
    def stop(*_):
        for s in names:
            signal.signal(s, signal.SIG_IGN)   # a second signal must not interrupt the clean-up
        raise KeyboardInterrupt
    names = [getattr(signal, n) for n in ("SIGTERM", "SIGHUP", "SIGBREAK") if hasattr(signal, n)]
    for s in names:
        signal.signal(s, stop)


def serve(desk, port, browser, sample):
    try:
        server = make_server(desk, port, sample)
    except OSError:
        raise DeskError(f"Port {port} is in use. Try --port {port + 1}") from None
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"Support desk ready: {url}\nStop it with Ctrl+C." + ("\nThis is a sample desk. Nothing is kept." if sample else f"\nMessages are kept in {desk.folder}"), flush=True)
    if browser:
        threading.Timer(0.3, webbrowser.open, (url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        try:
            print("\nStopped.")
        except OSError:   # the terminal is gone
            pass
    finally:
        server.server_close()
        desk.close()
    return 0
