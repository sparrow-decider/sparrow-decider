"""The HTTP client and the bundled server: same answers as local, errors, retries, timeouts, reuse."""
import asyncio
import http.client
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from sparrow_decider import (Decider, RemoteDecider, SparrowAPIError, SparrowConnectionError, SparrowTimeout, connect,
                             connect_async)
from sparrow_decider.server import MAX_BODY, make_server

Q = {"q": {"type": "choice", "instructions": "Which team?", "criteria": {"billing": "charges, refunds", "travel": "flights"}},
     "u": {"type": "noul", "instructions": "Is it urgent?"},
     "s": {"type": "score", "instructions": "How urgent?", "criteria": ["low", "mid", "high"]}}
NOUL = {"q": {"type": "noul", "instructions": "?"}}
GOOD = {"model": "fake", "answers": {"q": {"type": "noul", "noul": 0.9}}, "usage": {"input_tokens": 3}, "latency_ms": 1.5}


def _run(srv):
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"


@pytest.fixture(scope="module")
def local():
    return Decider.load()


@pytest.fixture(scope="module")
def url(local):
    srv = make_server(local, port=0)
    yield _run(srv)
    srv.shutdown()
    srv.server_close()


@pytest.fixture
def fake():
    """A scripted server: append (status, headers, body-or-callable); it records what it was sent."""
    script, seen, conns = [], [], set()

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("content-length", 0)))
            seen.append((self.path, dict(self.headers.items()), json.loads(raw) if raw else None))
            conns.add(self.client_address)
            status, headers, body = script.pop(0) if len(script) > 1 else script[0]
            if callable(body):
                return body(self)
            b = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.send_header("content-length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        do_GET = do_POST

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    srv.handle_error = lambda *a: None
    srv.script, srv.seen, srv.conns, srv.url = script, seen, conns, _run(srv)
    yield srv
    srv.shutdown()
    srv.server_close()


# ---- the bundled server ------------------------------------------------------------------------

def test_remote_equals_local(local, url):
    with connect(url) as r:
        a, b = r.ask("I was charged twice", Q), local.ask("I was charged twice", Q)
        assert a == b and a.model == b.model == local.name
        assert r.choose("refund me", "Which team?", Q["q"]["criteria"]) == \
            local.choose("refund me", "Which team?", Q["q"]["criteria"])
        assert r.health()["status"] == "ok" and r.packs() == {"packs": []}


def test_async_remote_and_local(local, url):
    async def go(target):
        async with connect_async(target) as d:
            return await asyncio.gather(*(d.ask(f"message {i}", Q) for i in range(40)), d.yes_no("x", "?"))
    remote, here = asyncio.run(go(url)), asyncio.run(go("nano-general"))
    assert remote == here and len(remote) == 41


def test_url_may_name_the_route(url):
    assert connect(url + "/v1/systemone/").health()["status"] == "ok"


def test_unicode_and_structured_state(local, url):
    state = {"note": "caf\u00e9 \u2615", "battery": 6}
    assert connect(url).ask(state, Q) == local.ask(state, Q)


def _raw(url, method, path, body=None, headers=None):
    c = http.client.HTTPConnection(url.split("//")[1], timeout=5)
    c.request(method, path, body, {"content-type": "application/json", **(headers or {})})
    r = c.getresponse()
    out = r.status, json.loads(r.read())
    c.close()
    return out


@pytest.mark.parametrize("body,status,code", [
    (b"{nope", 400, "invalid_json"), (b"[]", 422, "invalid_request"), (b"{}", 422, "invalid_request"),
    (json.dumps({"state": "x", "questions": {}}).encode(), 422, "invalid_request"),
    (json.dumps({"state": 3, "questions": NOUL}).encode(), 422, "invalid_request"),
    (json.dumps({"state": "x", "questions": NOUL, "images": ["aGk="]}).encode(), 422, "unsupported_input"),
    (json.dumps({"state": "x", "questions": NOUL, "audio": "aGk="}).encode(), 422, "unsupported_input"),
    (json.dumps({"state": "x", "questions": NOUL, "pack": "legal@1"}).encode(), 404, "unknown_pack"),
    (b"[" * 200000, 400, "invalid_json")])
def test_server_refusals(url, body, status, code):
    got, obj = _raw(url, "POST", "/v1/systemone", body)
    assert (got, obj["error"]["code"]) == (status, code) and obj["error"]["message"]


def test_server_routes_and_limits(url):
    assert _raw(url, "GET", "/nope")[0] == 404
    assert _raw(url, "POST", "/nope", b"{}")[0] == 404
    assert _raw(url, "POST", "/v1/systemone", headers={"content-length": str(MAX_BODY + 1)})[0] == 413
    assert _raw(url, "POST", "/v1/systemone", headers={"content-length": "-1"})[0] == 411


def test_server_survives_a_client_that_leaves(url, capfd):
    s = socket.create_connection(("127.0.0.1", int(url.rsplit(":", 1)[1])))
    s.sendall(b"POST /v1/systemone HTTP/1.1\r\ncontent-length: 100\r\n\r\nabc")
    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\x01\0\0\0\0\0\0\0")
    s.close()
    time.sleep(0.1)
    assert connect(url).health()["status"] == "ok"
    assert "Traceback" not in capfd.readouterr().err


# ---- what is sent ------------------------------------------------------------------------------

def test_request_fields_and_key(fake):
    fake.script.append((200, {}, GOOD))
    r = RemoteDecider(fake.url + "/base/", api_key="k", model="m", pack="legal@1", headers={"x-team": "a"})
    a = r.ask("x", NOUL, images=["aGk="])
    path, headers, body = fake.seen[0]
    headers = {k.lower(): v for k, v in headers.items()}
    assert path == "/base/v1/systemone" and headers["authorization"] == "Bearer k" and headers["x-team"] == "a"
    assert body == {"state": "x", "questions": NOUL, "model": "m", "pack": "legal@1", "images": ["aGk="]}
    assert (a.model, a.latency_ms, a.usage) == ("fake", 1.5, {"input_tokens": 3})
    assert "k" not in repr(r).replace(fake.url, "")[len("RemoteDecider"):]


def test_optional_fields_are_left_out(fake):
    fake.script.append((200, {}, GOOD))
    connect(fake.url).ask("x", NOUL)
    assert set(fake.seen[0][2]) == {"state", "questions"}


def test_bad_questions_never_leave(fake):
    with pytest.raises(ValueError):
        connect(fake.url).ask("x", {"q": {"type": "choice", "instructions": "?", "criteria": {"a": ""}}})
    assert not fake.seen


# ---- errors and retries ------------------------------------------------------------------------

@pytest.mark.parametrize("status,body,code,text", [
    (404, {"error": {"code": "unknown_pack", "message": "no such pack"}}, "unknown_pack", "no such pack"),
    (422, {"detail": "questions: Field required"}, "", "Field required"),
    (422, {"detail": [{"loc": ["q"], "msg": "bad"}]}, "", "bad"),
    (400, {"error": "plain text"}, "", "plain text"),
    (401, b"", "", "set api_key"),
    (500, b"<html>oops</html>", "", "oops"),
    (307, b"", "", "307")])
def test_errors_are_typed_and_not_retried(fake, status, body, code, text):
    fake.script.append((status, {"location": "http://127.0.0.1:9/"} if status == 307 else {}, body))
    with pytest.raises(SparrowAPIError, match=text) as e:
        connect(fake.url).ask("x", NOUL)
    assert (e.value.status, e.value.code, len(fake.seen)) == (status, code, 1)


@pytest.mark.parametrize("status", [429, 502, 503, 504])
def test_busy_server_is_retried(fake, status):
    fake.script += [(status, {}, {"detail": "busy"}), (200, {}, GOOD)]
    assert connect(fake.url).yes_no("x", "?").value is True
    assert len(fake.seen) == 2


def test_retries_run_out(fake):
    fake.script.append((503, {}, {"detail": "the engine queue is full"}))
    with pytest.raises(SparrowAPIError, match="queue is full"):
        connect(fake.url, retries=1).ask("x", NOUL)
    assert len(fake.seen) == 2


def test_retry_after_is_obeyed_within_the_timeout(fake):
    fake.script += [(503, {"retry-after": "0.4"}, b""), (200, {}, GOOD)]
    t = time.monotonic()
    connect(fake.url).ask("x", NOUL)
    assert time.monotonic() - t >= 0.4
    fake.script[:] = [(503, {"retry-after": "60"}, b"")]
    t = time.monotonic()
    with pytest.raises(SparrowAPIError):  # no point in waiting past the deadline
        connect(fake.url, timeout=2).ask("x", NOUL)
    assert time.monotonic() - t < 1


def test_refused_connection():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        dead = f"http://127.0.0.1:{s.getsockname()[1]}"
    with pytest.raises(SparrowConnectionError, match="cannot reach") as e:
        connect(dead, retries=1).ask("x", NOUL)
    assert isinstance(e.value, ConnectionError)


def test_timeout_is_a_total(fake):
    def drip(h):  # one byte at a time: each read succeeds, the whole never ends
        h.send_response(200)
        h.send_header("content-length", "1000")
        h.end_headers()
        for _ in range(100):
            h.wfile.write(b" ")
            h.wfile.flush()
            time.sleep(0.05)
    for slow in (drip, lambda h: time.sleep(3)):
        fake.script[:] = [(200, {}, slow)]
        t = time.monotonic()
        with pytest.raises(SparrowTimeout) as e:
            connect(fake.url, timeout=0.4).ask("x", NOUL)
        assert time.monotonic() - t < 1 and isinstance(e.value, TimeoutError)


@pytest.mark.parametrize("body", [b"not json", [1], {"answers": {}}, {"answers": {"q": {"type": "noul"}}}])
def test_unusable_answers(fake, body):
    fake.script.append((200, {}, body))
    with pytest.raises(SparrowAPIError) as e:
        connect(fake.url).ask("x", NOUL)
    assert e.value.code == "bad_response"


def test_connections_are_reused_and_stale_ones_replaced(fake):
    fake.script.append((200, {}, GOOD))
    r = connect(fake.url, retries=0)
    for _ in range(5):
        r.ask("x", NOUL)
    assert len(fake.conns) == 1

    def close(h):
        b = json.dumps(GOOD).encode()
        h.send_response(200)
        h.send_header("content-length", str(len(b)))
        h.end_headers()
        h.wfile.write(b)
        h.close_connection = True  # without saying so
    fake.script[:] = [(200, {}, close), (200, {}, GOOD)]
    r.ask("x", NOUL)
    time.sleep(0.1)
    r.ask("x", NOUL)  # retries=0, so only the stale-connection path can save this
    assert len(fake.conns) == 2


@pytest.mark.parametrize("error", [ConnectionResetError, ConnectionAbortedError, BrokenPipeError, http.client.RemoteDisconnected])
def test_every_kind_of_dropped_connection_is_replaced(fake, error):
    fake.script.append((200, {}, GOOD))
    r = connect(fake.url, retries=0)
    r.ask("x", NOUL)

    def dropped(*args, **kw):   # Windows reports ConnectionAbortedError where Linux reports a reset
        raise error("dropped")
    r._idle[0].request = dropped
    r.ask("x", NOUL)
    assert len(fake.conns) == 2


# ---- connect() ---------------------------------------------------------------------------------

def test_connect_targets(monkeypatch, local):
    monkeypatch.delenv("SPARROW_URL", raising=False)
    assert connect().name == "sparrow-nano-general-v1.1" and connect("nano-robot").name == "sparrow-nano-robot-v1.2"
    assert connect(local) is local
    monkeypatch.setenv("SPARROW_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("SPARROW_API_KEY", "secret")
    assert connect()._headers["authorization"] == "Bearer secret"
    assert "authorization" not in connect("http://other.example")._headers  # the key belongs to $SPARROW_URL
    assert isinstance(connect("nano-robot"), Decider)


def test_connect_refusals(local):
    with pytest.raises(TypeError, match="only for a server URL"):
        connect("nano-robot", timeout=3)
    with pytest.raises(TypeError):
        connect(local, timeout=3)
    for bad in ("http://", "http://user:pw@host", "http://host?x=1"):
        with pytest.raises(ValueError):
            connect(bad)
    for kw in ({"timeout": 0}, {"retries": -1}):
        with pytest.raises(ValueError):
            connect("http://host", **kw)


# ---- answers a caller must not act on ------------------------------------------------------------

def _choice(choice, probs):
    return {"type": "choice", "choice": choice, "probabilities": probs, "confidence": 0.5}


@pytest.mark.parametrize("answer,call,say", [
    (_choice("delete_all", {"delete_all": 0.95, "b": 0.05}), "choose", "not the options"),
    (_choice("zz", {"a": 0.9, "b": 0.1}), "choose", "not one of the options"),
    (_choice("a", {"a": 5.0, "b": 0}), "choose", "5.0"),
    (_choice("a", {"a": "0.9", "b": 0.1}), "choose", "'0.9'"),
    (_choice("a", {"a": float("nan"), "b": 0.1}), "choose", "nan"),
    ({"type": "noul", "noul": 0.9}, "choose", "choice question"),
    ({"type": "noul", "noul": 7.0}, "yes_no", "7.0"),
    ({"type": "noul", "noul": True}, "yes_no", "True"),
    ({"type": "score", "score": 9, "legend": {"0": "", "1": ""}, "probabilities": {"0": 0.1, "1": 0.9}}, "score", "from 0 to 1"),
    ({"type": "score", "score": 1, "legend": {}, "probabilities": {"0": 0.1, "1": 0.9}}, "score", "legend"),
    (None, "yes_no", "missing")])
def test_an_answer_that_was_not_offered_is_refused(fake, answer, call, say):
    fake.script.append((200, {}, {"answers": {"q": answer}}))
    d = connect(fake.url)
    with pytest.raises(SparrowAPIError, match=say) as e:
        {"choose": lambda: d.choose("hi", "which", {"a": "x", "b": "y"}), "yes_no": lambda: d.yes_no("hi", "?"),
         "score": lambda: d.score("hi", "?", ["low", "high"])}[call]()
    assert e.value.code == "bad_response"


def test_correct_answers_are_not_refused(fake):
    """Rounded to 4 places, they need not add up to 1. The shapes are those of a Strands Decider server."""
    fake.script.append((200, {}, {"answers": {
        "c": {"type": "choice", "choice": "a", "probabilities": {"b": 0, "a": 1.0000001, "c": 0.0001}, "confidence": 1.0, "extra": 1},
        "s": {"type": "score", "score": 1.0, "legend": {"0": "low", "1": "high"}, "probabilities": {"0": 0.3334, "1": 0.6667}, "confidence": 0.2},
        "n": {"type": "noul", "noul": 1}}}))
    out = connect(fake.url).ask("x", {"c": {"instructions": "?", "criteria": {"a": "", "b": "", "c": ""}},
                                      "s": {"instructions": "?", "criteria": ["low", "high"]}, "n": {"instructions": "?"}})
    assert out["c"]["choice"] == "a" and out["n"]["noul"] == 1


@pytest.mark.parametrize("status", [200, 400])
def test_a_deeply_nested_reply_is_an_api_error(fake, status):
    fake.script.append((status, {}, b"[" * 200000 + b"]" * 200000))
    with pytest.raises(SparrowAPIError):
        connect(fake.url).ask("x", NOUL)


def test_what_cannot_be_sent_is_a_value_error(fake):
    with pytest.raises(ValueError, match="cannot be sent as JSON"):
        connect(fake.url).ask({"x": {1, 2}}, NOUL)
    for key in ("k\u20acy", "abc\n"):
        with pytest.raises(ValueError, match="api_key must be"):
            connect(fake.url, api_key=key)
    assert not fake.seen


def test_a_refused_connection_names_the_next_step():
    with pytest.raises(SparrowConnectionError, match="sparrow-decider serve --port 9"):
        connect("http://127.0.0.1:9", retries=0).health()


# ---- the bundled server and web pages of other sites ---------------------------------------------

def test_server_refuses_other_sites(url, local):
    ask, host = json.dumps({"state": "x", "questions": NOUL}), url.split("//")[1]
    assert _raw(url, "POST", "/v1/systemone", ask, {"origin": "http://evil.example"})[1]["error"]["code"] == "bad_origin"
    assert _raw(url, "POST", "/v1/systemone", ask, {"origin": "null"})[0] == 403
    for method, path in (("POST", "/v1/systemone"), ("GET", "/health")):
        assert _raw(url, method, path, ask if method == "POST" else None, {"host": "evil.example"})[0] == 421
    assert _raw(url, "POST", "/v1/systemone", ask, {"content-type": "text/plain"})[0] == 415
    assert _raw(url, "POST", "/v1/systemone", ask, {"transfer-encoding": "chunked"})[0] == 411
    assert _raw(url, "POST", "/v1/systemone", ask, {"origin": f"http://{host}"})[0] == 200
    assert _raw(url, "POST", "/v1/systemone", ask, {"content-type": "application/json; charset=utf-8", "host": "localhost:1"})[0] == 200
    for kw, want in (({"host": "0.0.0.0"}, 200), ({"host": "0.0.0.0", "allow_hosts": ["edge"]}, 421), ({"allow_hosts": ["evil.example"]}, 200)):
        srv = make_server(local, port=0, **kw)
        assert _raw(_run(srv), "GET", "/health", headers={"host": "evil.example"})[0] == want
        srv.shutdown()
        srv.server_close()
