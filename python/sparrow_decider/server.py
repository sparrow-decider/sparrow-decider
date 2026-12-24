"""A small standard-library server for one local model: POST /v1/systemone, GET /health, GET /v1/packs.

It is for development and small local use. It has no sign-in and no TLS: keep it on 127.0.0.1
(or ::1, the same for IPv6) or put a proxy in front. On 0.0.0.0 or :: it listens on every network
interface, and anyone who can reach the computer can ask the model.
"""
from __future__ import annotations

import ipaddress
import json
import re
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Iterable
from urllib.parse import urlsplit

MAX_BODY = 1 << 20


class _Refuse(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code


def answer(decider: Any, req: Any) -> dict[str, Any]:
    """One request body -> one response body. Raises _Refuse for anything it cannot do."""
    if not isinstance(req, dict):
        raise _Refuse(422, "invalid_request", "the body must be a JSON object: {state, questions}")
    if req.get("pack"):
        raise _Refuse(404, "unknown_pack", f"no pack {req['pack']!r}: this server does not load packs")
    for k in ("images", "audio"):
        if req.get(k):
            raise _Refuse(422, "unsupported_input", f"{k}: {decider.name} reads text only")
    try:
        ans = decider.ask(req.get("state", ""), req.get("questions"))
    except ValueError as e:
        raise _Refuse(422, "invalid_request", str(e)) from None
    return {"model": ans.model, "answers": ans, "usage": {"input_tokens": 0, "output_tokens": 0},
            "latency_ms": ans.latency_ms}


def _hostname(netloc: str) -> str:
    try:
        return (urlsplit("//" + netloc).hostname or "").lower()
    except ValueError:
        return ""


def _same(name: str) -> str:
    """An IP address in one spelling, so that ::0001 in a Host header matches ::1 in --allow-host."""
    try:
        return str(ipaddress.ip_address(name))
    except ValueError:
        return name.rstrip(".")


def _is_loopback(name: str) -> bool:
    try:
        return name == "localhost" or ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False


_NAME = re.compile(r"(?=.{1,253}$)[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?(\.[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?)*\.?")


def _bare(host: str) -> str:
    """'[::1]' -> '::1'. Other text is returned as it is."""
    return host[1:-1] if host.startswith("[") and host.endswith("]") else host


def _allowed_name(value: Any) -> str:
    """One --allow-host value as the lower-case name to compare a Host header with. Raises ValueError."""
    name = _bare(value.strip().lower()) if isinstance(value, str) else ""
    try:
        return str(ipaddress.ip_address(name))
    except ValueError:
        pass
    if not _NAME.fullmatch(name) or name == ".":
        raise ValueError(f"--allow-host takes one host name or IP address, such as desk.example.com or 192.168.1.20, "
                         f"with no http://, port, path or space; got {value!r}")
    return name.rstrip(".")


def _family(host: str, port: int) -> socket.AddressFamily:
    """IPv6 for an IPv6 address, or for a name that has no IPv4 address. IPv4 otherwise, as before."""
    try:
        return socket.AF_INET6 if ipaddress.ip_address(host).version == 6 else socket.AF_INET
    except ValueError:
        pass
    if host:
        try:
            socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        except OSError:
            try:
                socket.getaddrinfo(host, port, socket.AF_INET6, socket.SOCK_STREAM)
                return socket.AF_INET6
            except OSError:
                pass
    return socket.AF_INET


def url_host(host: str) -> str:
    """The host as it is written in a URL: an IPv6 address goes in square brackets."""
    return f"[{host}]" if ":" in host else host


class Server(ThreadingHTTPServer):
    daemon_threads = True


    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):  # the client left; model errors never get here
            super().handle_error(request, client_address)


class _Server6(Server):
    address_family = socket.AF_INET6


def make_server(decider: Any, host: str = "127.0.0.1", port: int = 8000, *,
                allow_hosts: Iterable[str] | None = None) -> Server:
    """host: an IPv4 or IPv6 address or a name. 127.0.0.1 and ::1 are this computer only; 0.0.0.0 and ::
    are every network interface, with no sign-in.

    allow_hosts: the names this server answers to. By default that is any name when `host` is a network
    address, and only this computer's own names when it is a loopback address, so that a web page that
    points its own name at 127.0.0.1 (DNS rebinding) is refused. Raises ValueError for a value that is
    not a host name or an IP address."""
    from . import __version__
    if isinstance(allow_hosts, str):
        allow_hosts = [allow_hosts]
    names = {_allowed_name(h) for h in allow_hosts} if allow_hosts else set()
    host = _bare(host.strip())
    any_host = not names and not _is_loopback(host.lower())

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True
        wbufsize = 1 << 16  # headers and body leave in one packet
        timeout = 30

        def _send(self, status: int, obj: Any, close: bool = False):
            b = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(b)))
            if close:
                self.send_header("connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(b)

        def _error(self, status: int, code: str, message: str, close: bool = False):
            self._send(status, {"error": {"code": code, "message": message}}, close)

        def _foreign(self) -> bool:
            """Refuses what a web page of another site can make the user's browser send."""
            host = self.headers.get("host", "")
            name = _hostname(host)
            if not (any_host or not host or _same(name) in names or _is_loopback(name)):
                self._error(421, "bad_host", f"this server does not answer for host {name!r}. "
                            "Use http://127.0.0.1, or start it with --allow-host NAME", close=True)
                return True
            origin = self.headers.get("origin")
            if origin is not None and origin.lower().partition("://")[2] != host.lower():
                self._error(403, "bad_origin", "requests from a web page of another site are refused; "
                            "call this server from your own backend", close=True)
                return True
            return False

        def do_GET(self):
            if self._foreign():
                return
            path = self.path.split("?")[0].rstrip("/")
            if path in ("", "/health"):
                self._send(200, {"status": "ok", "model": decider.name, "inputs": ["text"], "version": __version__})
            elif path == "/v1/packs":
                self._send(200, {"packs": []})
            else:
                self._error(404, "not_found", f"no route GET {path}")

        def do_POST(self):
            if self._foreign():
                return
            if "transfer-encoding" in self.headers:
                return self._error(411, "length_required", "send a content-length header, not a chunked body", close=True)
            try:
                n = int(self.headers.get("content-length", ""))
                if n < 0:
                    raise ValueError
            except ValueError:
                return self._error(411, "length_required", "send a content-length header", close=True)
            if n > MAX_BODY:
                return self._error(413, "too_large", f"the body is over {MAX_BODY} bytes", close=True)
            raw = self.rfile.read(n)
            if self.path.split("?")[0].rstrip("/") != "/v1/systemone":
                return self._error(404, "not_found", "the route is POST /v1/systemone")
            if self.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                return self._error(415, "bad_type", "send the header Content-Type: application/json")
            try:
                req = json.loads(raw)
            except (ValueError, RecursionError) as e:
                return self._error(400, "invalid_json", f"the body is not JSON: {e}")
            try:
                out = answer(decider, req)
            except _Refuse as e:
                return self._error(e.status, e.code, str(e))
            except Exception as e:  # noqa: BLE001 - the client gets a clean 500, the log gets the cause
                print(f"sparrow-decider: request failed: {type(e).__name__}: {e}", file=sys.stderr)
                return self._error(500, "internal", "internal server error")
            self._send(200, out)

        def log_message(self, *args):
            pass

    return (_Server6 if _family(host, port) == socket.AF_INET6 else Server)((host, port), Handler)
