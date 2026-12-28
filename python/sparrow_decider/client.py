"""One ask() for a model in this process or a server at a URL.

    from sparrow_decider import connect, connect_async

    d = connect()                              # bundled model, in process
    d = connect("nano-robot")                  # another local model
    d = connect("http://127.0.0.1:8000")       # any server with POST /v1/systemone
    a = connect_async("http://127.0.0.1:8000") # the same calls, awaited

Standard library only. HTTP connections are kept open and reused. The proxy environment
variables are not used, and redirects are refused rather than followed.
"""
from __future__ import annotations

import asyncio
import http.client
import json
import os
import random
import socket
import ssl
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any, Mapping, TypeVar, Union, overload
from urllib.parse import urlsplit

from .friendly import AsyncFriendly, Friendly
from .questions import as_sent, check_questions, check_state
from .results import Answers, check_answers

if TYPE_CHECKING:
    from . import Decider

_D = TypeVar("_D", bound=Friendly)

RETRY_STATUS = (429, 502, 503, 504)
MAX_RESPONSE = 16 << 20
_USER_AGENT = "sparrow-decider-python"


class SparrowError(Exception):
    """Base of every error the client raises, except ValueError for a malformed question."""


class SparrowConnectionError(SparrowError, ConnectionError):
    """The server could not be reached."""


class SparrowTimeout(SparrowError, TimeoutError):
    """No answer within `timeout` seconds, retries included."""


class SparrowAPIError(SparrowError):
    """The server answered with an error, or with something that is not an answer."""

    def __init__(self, message: str, status: int = 0, code: str = ""):
        super().__init__(message)
        self.status = status  #: HTTP status
        self.code = code      #: machine-readable code, when the server sends one


def _error_from(status: int, body: bytes) -> SparrowAPIError:
    """Reads {"error": {"code", "message"}}, {"error": "text"} and {"detail": ...} bodies."""
    code, msg = "", ""
    try:
        obj = json.loads(body)
        e = obj.get("error", obj.get("detail"))
        if isinstance(e, dict):
            code, msg = str(e.get("code") or ""), str(e.get("message") or "")
        elif isinstance(e, str):
            msg = e
        elif e is not None:
            msg = json.dumps(e)
    except (ValueError, AttributeError, RecursionError):
        pass
    msg = msg or body[:200].decode("utf-8", "replace").strip() or http.client.responses.get(status, "")
    hint = {401: " (set api_key)", 403: " (check api_key)", 404: " (is this a Sparrow server URL?)" if not code else ""}
    return SparrowAPIError(f"HTTP {status}: {msg}{hint.get(status, '')}", status, code)


class _Stale(Exception):
    """A kept-open connection turned out to be closed by the server."""


class RemoteDecider(Friendly):
    """A Sparrow or Strands Decider server. Safe to share between threads.

    timeout   seconds for the whole call, retries and waits included
    retries   extra attempts after a failed connection or HTTP 429/502/503/504
    api_key   sent as `Authorization: Bearer ...`
    model     sent as the request's `model` field; a single-model server may ignore it
    pack      "name@version", for servers that load packs
    """

    def __init__(self, url: str, *, timeout: float = 10.0, retries: int = 2, api_key: str | None = None,
                 headers: Mapping[str, str] | None = None, model: str | None = None, pack: str | None = None,
                 ssl_context: ssl.SSLContext | None = None):
        u = urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            raise ValueError(f"not a server URL: {url!r}; expected http://host:port or https://host")
        if u.username or u.password or u.query or u.fragment:
            raise ValueError("the server URL must not hold credentials, a query or a fragment; use api_key")
        if timeout <= 0 or retries < 0:
            raise ValueError("timeout must be positive and retries zero or more")
        self._scheme, self._host, self._port = u.scheme, u.hostname, u.port
        path = u.path.rstrip("/")
        self._base = path[:-len("/v1/systemone")] if path.endswith("/v1/systemone") else path
        self.url = f"{u.scheme}://{u.netloc}{self._base}"
        self.name = self.url
        self.timeout, self.retries, self.model, self.pack = float(timeout), int(retries), model, pack
        self._headers = {"accept": "application/json", "user-agent": _USER_AGENT, **(headers or {})}
        if api_key:
            self._headers["authorization"] = f"Bearer {api_key}"
        for k, v in self._headers.items():  # http.client would fail on these at the first call, with no hint
            if not (isinstance(v, str) and v.isascii() and v.isprintable()):
                raise ValueError(("api_key" if k == "authorization" and api_key else f"the header {k!r}")
                                 + " must be one line of plain ASCII characters; check for a stray line break or quote")
        self._ssl = ssl_context
        self._idle: list[http.client.HTTPConnection] = []
        self._lock = threading.Lock()

    # ---- calls ---------------------------------------------------------------------------
    def ask(self, state: Any, questions: Mapping[str, dict], *, images: list[str] | None = None,
            audio: Any = None, pack: str | None = None, timeout: float | None = None) -> Answers:
        """Same request and same answers as Decider.ask. images and audio are passed to the
        server as given; a server that cannot read them refuses the request."""
        check_state(state)
        check_questions(questions)
        questions = as_sent(questions)  # option names as text: True is "True" here and in process, not JSON's "true"
        body: dict[str, Any] = {"state": state, "questions": questions}
        for k, v in (("model", self.model), ("pack", pack or self.pack), ("images", images), ("audio", audio)):
            if v is not None:
                body[k] = v
        out = self._call("POST", "/v1/systemone", body, timeout)
        try:
            check_answers(out.get("answers"), questions)
        except ValueError as e:
            raise SparrowAPIError(f"the server sent an unusable answer: {e}", 200, "bad_response") from None
        return Answers(out["answers"], model=str(out.get("model", "")), latency_ms=out.get("latency_ms"),
                       usage=out.get("usage"))

    __call__ = ask

    def health(self, timeout: float | None = None) -> dict[str, Any]:
        return self._call("GET", "/health", None, timeout)

    def packs(self, timeout: float | None = None) -> dict[str, Any]:
        return self._call("GET", "/v1/packs", None, timeout)

    def close(self) -> None:
        with self._lock:
            idle, self._idle = self._idle, []
        for c in idle:
            c.close()

    def __enter__(self) -> "RemoteDecider":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def __repr__(self) -> str:
        return f"RemoteDecider({self.url!r})"

    # ---- transport -----------------------------------------------------------------------
    def _call(self, method: str, path: str, obj: Any, timeout: float | None) -> dict[str, Any]:
        limit = self.timeout if timeout is None else timeout
        if limit <= 0:
            raise ValueError("timeout must be positive")
        deadline = time.monotonic() + limit
        try:
            body = None if obj is None else json.dumps(obj).encode()
        except (TypeError, ValueError, RecursionError) as e:
            raise ValueError(f"the request cannot be sent as JSON: {e}. Use text, numbers, true/false, None, "
                             "lists and dicts with text keys") from None
        for attempt in range(self.retries + 1):
            wait = min(2.0, 0.1 * 2 ** attempt) * (0.5 + random.random() / 2)
            err: SparrowError
            try:
                status, headers, data = self._send(method, path, body, deadline)
            except TimeoutError:
                raise SparrowTimeout(f"no answer from {self.url} within {limit:g} s") from None
            except (OSError, http.client.HTTPException) as e:
                if isinstance(e, ssl.SSLCertVerificationError):
                    raise SparrowConnectionError(f"cannot verify the certificate of {self.url}: {e}") from e
                hint = ""
                if isinstance(e, ConnectionRefusedError):
                    hint = (". Nothing is listening there: check the address, or start a server with "
                            f"`sparrow-decider serve --port {self._port or 8000}`")
                elif isinstance(e, socket.gaierror):
                    hint = ". There is no computer with that name: check the address"
                err = SparrowConnectionError(f"cannot reach {self.url}: {e or type(e).__name__}{hint}")
                err.__cause__ = e
            else:
                if status == 200:
                    try:
                        out = json.loads(data)
                    except (ValueError, RecursionError):
                        out = None
                    if not isinstance(out, dict):
                        raise SparrowAPIError(f"{self.url}{path} did not answer with a JSON object", 200, "bad_response")
                    return out
                err = _error_from(status, data)
                if status not in RETRY_STATUS:
                    raise err
                try:
                    wait = max(wait, float(headers.get("retry-after") or 0))
                except ValueError:
                    pass  # an HTTP date: use the backoff
            if attempt == self.retries or time.monotonic() + wait >= deadline:
                raise err
            time.sleep(wait)
        raise AssertionError("unreachable")

    def _send(self, method: str, path: str, body: bytes | None, deadline: float):
        # A decision has no side effects, so resending on a fresh connection is safe.
        with self._lock:
            conn = self._idle.pop() if self._idle else None
        if conn is not None:
            try:
                return self._exchange(conn, method, path, body, deadline, reused=True)
            except _Stale:
                pass
        return self._exchange(self._connection(), method, path, body, deadline)

    def _connection(self) -> http.client.HTTPConnection:
        if self._scheme == "https":
            return http.client.HTTPSConnection(self._host, self._port, context=self._ssl or ssl.create_default_context())
        return http.client.HTTPConnection(self._host, self._port)

    @staticmethod
    def _left(deadline: float) -> float:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError
        return left

    def _exchange(self, conn, method, path, body, deadline, reused=False):
        keep = False
        try:
            headers = dict(self._headers)
            if body is not None:
                headers["content-type"] = "application/json"
            conn.timeout = self._left(deadline)
            try:
                if conn.sock is None:
                    conn.connect()
                    conn.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                conn.sock.settimeout(self._left(deadline))
                conn.request(method, self._base + path, body, headers)
                r = conn.getresponse()
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):  # RemoteDisconnected is a ConnectionResetError
                if reused:
                    raise _Stale from None
                raise
            chunks, size = [], 0
            while True:
                left = self._left(deadline)
                if conn.sock is not None:
                    conn.sock.settimeout(left)
                chunk = r.read1(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_RESPONSE:
                    raise SparrowAPIError("the response is larger than 16 MB", r.status, "bad_response")
                chunks.append(chunk)
            if r.length:  # closed before content-length bytes arrived
                raise http.client.IncompleteRead(b"", r.length)
            r.close()  # older Pythons' read1 leaves a finished response open and that blocks reuse
            keep = not r.will_close
            return r.status, r.headers, b"".join(chunks)
        finally:
            if keep:
                with self._lock:
                    self._idle.append(conn)
            else:
                conn.close()


class AsyncDecider(AsyncFriendly):
    """Awaitable calls to a local model or a server. The work runs on up to `max_concurrency`
    threads, so the event loop is never blocked. Cancelling a call stops waiting for it; the
    thread itself ends when the call does, at the latest after its timeout."""

    def __init__(self, sync: "Union[Decider, RemoteDecider]", max_concurrency: int = 32):
        self.sync = sync               #: the decider that does the work: a local model or a RemoteDecider
        self.name: str = sync.name
        self._pool = ThreadPoolExecutor(max_concurrency, thread_name_prefix="sparrow")

    async def _run(self, fn: Any, *args: Any, **kw: Any) -> Any:
        return await asyncio.get_running_loop().run_in_executor(self._pool, lambda: fn(*args, **kw))

    async def ask(self, state: Any, questions: Mapping[str, dict], **kw: Any) -> Answers:
        return await self._run(self.sync.ask, state, questions, **kw)

    __call__ = ask

    async def health(self) -> dict[str, Any]:
        """The server's /health answer. Only for a server: a local model has none, and this raises TypeError."""
        health = getattr(self.sync, "health", None)
        if health is None:
            raise TypeError("health() asks a server; this decider is a local model")
        return await self._run(health)

    async def aclose(self) -> None:
        self._pool.shutdown(wait=False)
        self.sync.close()

    async def __aenter__(self) -> "AsyncDecider":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()


def is_url(target: Any) -> bool:
    return isinstance(target, str) and target.lower().startswith(("http://", "https://"))


@overload
def connect(target: _D, **options: Any) -> _D: ...
@overload
def connect(target: "Union[str, os.PathLike[str], None]" = None, **options: Any) -> "Union[Decider, RemoteDecider]": ...


def connect(target: Any = None, **options: Any) -> Any:
    """A decider for `target`: a model name or .sparrow path (runs here) or an http(s) URL.

    With no target it uses $SPARROW_URL if set (with $SPARROW_API_KEY), else the bundled default
    model. `options` go to RemoteDecider and are refused for a local model, which has no use for
    them. A decider object is returned unchanged.

    For a type checker the result is `Decider | RemoteDecider`: a name and a URL are both text, so
    it cannot tell which one comes back. ask, yes_no, choose, score, close and `with` are on both.
    For health() or packs(), build `RemoteDecider(url)` yourself or test with isinstance.
    """
    from . import Decider
    if target is not None and not isinstance(target, (str, os.PathLike)):
        if options:
            raise TypeError("options cannot be applied to an existing decider")
        return target
    if target is None and os.environ.get("SPARROW_URL"):
        target = os.environ["SPARROW_URL"]
        if os.environ.get("SPARROW_API_KEY"):
            options.setdefault("api_key", os.environ["SPARROW_API_KEY"])
    if is_url(target):
        return RemoteDecider(target, **options)
    if isinstance(target, str) and re.match(r"[A-Za-z][A-Za-z0-9+.-]*://", target):
        raise ValueError(f"{target!r} is not an address this package can call: a server URL starts with http:// or https://")
    if options:
        raise TypeError(f"{', '.join(sorted(options))}: only for a server URL, not a local model")
    return Decider.load(None if target is None else os.fspath(target))


def connect_async(target: "Union[str, os.PathLike[str], Decider, RemoteDecider, None]" = None, *,
                  max_concurrency: int = 32, **options: Any) -> AsyncDecider:
    """connect(), with awaitable ask, yes_no, choose and score."""
    return AsyncDecider(connect(target, **options), max_concurrency)
