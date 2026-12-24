"""The corrections of 0.5.0: one version everywhere, experimental models that say so, option names that are not
text, IPv6 and --allow-host on the server, model files that are cut short or damaged, types, and notices."""
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import tracemalloc
import warnings
import zipfile

import numpy as np
import pytest

import sparrow_decider
from sparrow_decider import Decider, add_model, available_models, bench, connect
from sparrow_decider.server import make_server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("SPARROW_", "_SPARROW_"))}
NANO = os.path.join(os.path.dirname(sparrow_decider.__file__), "models", "sparrow-nano-general-v1.1.sparrow")
VERSION = "0.5.0"


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def run(*args, env=None):
    return subprocess.run([*CLI, *args], capture_output=True, text=True, timeout=120, env=env or ENV)


def parts(path=NANO):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


def write_model(path, members):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    return str(path)


def renamed(path, name):
    """The nano model under another model name: enough for anything that goes by the name."""
    p = parts()
    p["config.json"] = json.dumps({**json.loads(p["config.json"]), "name": name})
    return write_model(path, p)


# ---- 1. one version, everywhere it is stated --------------------------------------------------------------

def test_the_version_is_the_same_everywhere():
    assert sparrow_decider.__version__ == VERSION
    assert f'\nversion = "{VERSION}"\n' in read("pyproject.toml")
    assert f'version: "{VERSION}"' in read("CITATION.cff") and 'date-released: "2026-12-24"' in read("CITATION.cff")
    first = re.search(r"^## (.+)$", read("CHANGELOG.md"), re.M)[1]
    assert first == f"{VERSION} (2026-12-24)", "the changelog's first entry is the released version, with its date"
    assert "Unreleased" not in read("CHANGELOG.md")
    assert run("--version").stdout.strip() == f"sparrow-decider {VERSION}"
    for card in ("nano-general", "nano-robot", "micro-general", "tiny-general", "small-general", "pico-rover"):
        assert f"version = {{{VERSION}}}" in read("publishing", "hf", f"sparrow-{card}", "README.md")


def test_the_changelog_says_why_the_number_jumps():
    entry = read("CHANGELOG.md").split("## 0.3.0")[0]
    assert "0.4" in entry and "0.3.1" in entry and "**To migrate" not in entry.split("**Why 0.5.0")[0]


# ---- 2. tiny and small are experimental, in the docs and when loaded -------------------------------------

@pytest.mark.parametrize("name", ["sparrow-tiny-general-v1.0", "sparrow-small-general-v1.0"])
def test_experimental_models_warn_once(tmp_path, monkeypatch, name):
    monkeypatch.setattr(sparrow_decider, "_warned", set())
    path = renamed(tmp_path / f"{name}.sparrow", name)
    with pytest.warns(UserWarning, match="experimental") as caught:
        Decider.load(path)
    mine = [w for w in caught if "experimental" in str(w.message)]
    assert len(mine) == 1
    text = str(mine[0].message)
    assert text.startswith(name) and "34.5%" in text and "29.0%" in text and "200 questions" in text
    assert "order of the answers" in text and "docs/limits.md#the-order-of-the-answers" in text
    assert mine[0].filename == __file__, "the warning points at the caller's line, not inside the package"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        Decider.load(path)                      # the second load is quiet
        connect(path).choose("hi", "Which?", ["a", "b"])


def test_released_models_do_not_warn(recwarn):
    warnings.simplefilter("always")
    for name in ("sparrow-nano-general-v1.1", "sparrow-nano-robot-v1.2"):
        Decider.load(name)
    assert not [w for w in recwarn if "experimental" in str(w.message)]


def test_docs_mark_tiny_and_small_experimental():
    limits = read("docs", "limits.md")
    assert "\n## The order of the answers\n" in limits and "69 of 200 (34.5%)" in limits and "58 of 200 (29.0%)" in limits
    for path in (("README.md",), ("docs", "models.md"), ("docs", "quickstart", "python.md")):
        for line in read(*path).splitlines():
            if line.startswith("|") and re.search(r"`(sparrow-)?(tiny|small)-general", line):
                assert "xperimental" in line, f"{path[-1]}: a table row for tiny or small without 'Experimental': {line}"
    for card in ("tiny", "small"):
        text = read("publishing", "hf", f"sparrow-{card}-general", "README.md")
        assert "**Experimental.**" in text and "34.5%" in text and "29.0%" in text


# ---- 3. option names that are not text: the same through a server as in process ---------------------------

@pytest.fixture(scope="module")
def pair():
    local = Decider.load()
    srv = make_server(local, port=0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    remote = connect(f"http://127.0.0.1:{srv.server_port}")
    yield local, remote
    remote.close()
    srv.shutdown()
    srv.server_close()


@pytest.mark.parametrize("options", [
    {True: "it is about a refund", False: "it is about something else"},
    {None: "nothing fits", "refund": "money back"},
    {True: "yes", False: "no", None: "cannot tell"},
    {1: "refund", 2: "weather"},
    {1.5: "refund", 2.5: "weather"},
    {"true": "lower-case text stays as it is", "True": "and is not the same name as this one"},
    [True, False, None],
    [0, 1, 2],
], ids=repr)
def test_option_names_that_are_not_text_match_through_a_server(pair, options):
    local, remote = pair
    here = local.choose("I want my money back", "Which answer fits?", options)
    there = remote.choose("I want my money back", "Which answer fits?", options)
    assert here == there
    assert list(here.probabilities) == [str(k) for k in options], "names are what str() gives: True, False, None"


def test_ask_with_names_that_are_not_text_matches_through_a_server(pair):
    local, remote = pair
    q = {"a": {"type": "choice", "instructions": "Which?", "criteria": {True: "refund", False: "weather", None: "other"}},
         "b": {"instructions": "No type given: still a choice, not a yes/no question", "criteria": {True: "yes", False: "no"}},
         "c": {"type": "score", "instructions": "How urgent?", "criteria": [None, True, 3]}}
    here, there = local.ask("money back", q), remote.ask("money back", q)
    assert dict(here) == dict(there)
    assert set(here["a"]["probabilities"]) == {"True", "False", "None"} and here["b"]["type"] == "choice"
    assert isinstance(q["a"]["criteria"], dict) and True in q["a"]["criteria"], "the caller's question is not changed"


def test_two_names_that_become_the_same_text_are_refused_on_both_sides(pair):
    for d in pair:
        with pytest.raises(ValueError, match="same name"):
            d.choose("x", "Which?", {1: "one", "1": "also one"})


def test_a_state_that_is_not_json_is_a_value_error_on_both_sides(pair):
    for d in pair:
        with pytest.raises(ValueError, match="JSON"):
            d.choose({"when": {1, 2}}, "Which?", ["a", "b"])


# ---- 4. the server: IPv6, what 0.0.0.0 means, a wrong --allow-host ----------------------------------------

def ipv6():
    try:
        with socket.socket(socket.AF_INET6) as s:
            s.bind(("::1", 0))
        return True
    except OSError:
        return False


needs_ipv6 = pytest.mark.skipif(not ipv6(), reason="this machine has no IPv6 loopback")


@needs_ipv6
@pytest.mark.parametrize("host", ["::1", "[::1]"])
def test_server_on_ipv6_loopback(host):
    srv = make_server(Decider.load(), host, 0)
    try:
        assert srv.address_family == socket.AF_INET6
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        with connect(f"http://[::1]:{srv.server_port}") as d:
            assert d.health()["status"] == "ok"
            assert d.choose("I want my money back", "Which?", {"refund": "money back", "weather": "forecast"}).best == "refund"
        import http.client
        c = http.client.HTTPConnection("::1", srv.server_port, timeout=5)
        c.request("GET", "/health", headers={"host": "evil.example"})   # loopback: other names are still refused
        assert c.getresponse().status == 421
        c.close()
    finally:
        srv.shutdown()
        srv.server_close()


@needs_ipv6
def test_serve_host_ipv6_from_the_command_line():
    p = subprocess.Popen([*CLI, "serve", "--host", "::1", "--port", "0"], stderr=subprocess.PIPE, text=True, env=ENV)
    try:
        line = p.stderr.readline()
        url = re.search(r"http://\[::1\]:\d+", line)
        assert url, line
        with connect(url.group()) as d:
            assert d.health()["status"] == "ok"
    finally:
        p.terminate()
        rest = p.stderr.read()
        p.wait(10)
    assert "warning" not in rest and "Traceback" not in rest, "::1 is this computer only, so there is nothing to warn about"


def test_ipv4_stays_the_default():
    srv = make_server(Decider.load(), port=0)
    assert srv.address_family == socket.AF_INET and srv.server_address[0] == "127.0.0.1"
    srv.server_close()
    srv = make_server(Decider.load(), "localhost", 0)
    assert srv.address_family == socket.AF_INET, "a name that has an IPv4 address listens there, as before"
    srv.server_close()


def test_help_and_docs_say_what_host_0000_exposes():
    text = " ".join(run("serve", "--help").stdout.split())
    assert "0.0.0.0" in text and "::1" in text and "no sign-in" in text and "every network interface" in text
    assert "anyone who can reach this computer" in text
    doc = " ".join(read("docs", "quickstart", "python.md").split())
    assert "`--host 0.0.0.0`" in doc and "every network interface" in doc and "no sign-in" in doc and "`--host ::1`" in doc


@pytest.mark.parametrize("host,warns", [("0.0.0.0", True), ("::", True), ("192.168.1.20", True), ("127.0.0.1", False),
                                        ("::1", False), ("[::1]", False), ("localhost", False), ("127.0.0.2", False)])
def test_a_network_address_prints_a_warning(monkeypatch, capsys, host, warns):
    from sparrow_decider import cli, server

    class Fake:                       # nothing listens: this test is about what the command says
        server_port = 8000
        __enter__ = lambda self: self
        __exit__ = lambda self, *a: None
        serve_forever = lambda self: None

    monkeypatch.setattr(server, "make_server", lambda *a, **k: Fake())
    assert cli.main(["serve", "--host", host]) == 0
    err = capsys.readouterr().err
    assert ("no sign-in" in err) == warns, err
    assert f"http://{'[' + host.strip('[]') + ']' if ':' in host else host}:8000/v1/systemone" in err


BAD_HOSTS = ["", " ", "http://desk.example.com", "desk.example.com:8000", "desk.example.com/path", "two names", "[::1",
             "a,b", "*", "-x.example", "ex ample.com", "desk.example.com;", "x" * 300]


@pytest.mark.parametrize("value", BAD_HOSTS, ids=repr)
def test_a_wrong_allow_host_is_a_clear_error(value):
    with pytest.raises(ValueError, match="--allow-host takes one host name or IP address"):
        make_server(Decider.load(), port=0, allow_hosts=[value])


def test_a_wrong_allow_host_on_the_command_line_is_one_line():
    r = run("serve", "--port", "0", "--allow-host", "http://desk.example.com:8000/")
    assert r.returncode == 2 and "Traceback" not in r.stderr and len(r.stderr.strip().splitlines()) == 1
    assert "--allow-host takes one host name or IP address" in r.stderr and "'http://desk.example.com:8000/'" in r.stderr


@pytest.mark.parametrize("value,header,status", [
    ("Desk.Example.com", "desk.example.com:8000", 200), ("host.docker.internal", "host.docker.internal", 200),
    ("192.168.1.20", "192.168.1.20:8000", 200), ("[::1]", "[::1]:8000", 200), ("2001:db8::7", "[2001:DB8:0::7]", 200),
    ("my_box", "my_box", 200), ("desk.example.com.", "other.example.com", 421)])
def test_good_allow_host_values_work(value, header, status):
    import http.client
    srv = make_server(Decider.load(), port=0, allow_hosts=[value])
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
        c.request("GET", "/health", headers={"host": header})
        assert c.getresponse().status == status
        c.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_a_host_that_is_not_this_computer_is_a_clear_error():
    r = run("serve", "--host", "no-such-host.invalid", "--port", "0")
    assert r.returncode == 2 and "Traceback" not in r.stderr and "Check --host" in r.stderr


# ---- 5. model files: cut short, copied twice, damaged or hostile --------------------------------------------

@pytest.mark.parametrize("keep", [0, 1, 100, 4096, 0.25, 0.5, 0.9, 0.999, -1])
def test_a_model_file_that_was_cut_short_is_refused(tmp_path, keep):
    data = open(NANO, "rb").read()
    n = keep if isinstance(keep, int) and keep >= 0 else len(data) - 1 if keep == -1 else int(len(data) * keep)
    path = tmp_path / "sparrow-micro-general-v1.1.sparrow"
    path.write_bytes(data[:n])
    with pytest.raises(ValueError) as e:
        Decider.load(str(path))
    text = str(e.value)
    assert str(path) in text and "cannot be used as a model" in text and "delete it and fetch it again" in text


def test_a_cut_file_found_by_name_is_an_error_and_is_never_loaded(tmp_path, monkeypatch):
    monkeypatch.setenv("SPARROW_MODELS", str(tmp_path))
    (tmp_path / "sparrow-micro-general-v1.1.sparrow").write_bytes(open(NANO, "rb").read()[:1_000_000])
    with pytest.raises(ValueError, match="not a complete .sparrow file"):
        connect("micro-general")
    env = {**ENV, "SPARROW_MODELS": str(tmp_path)}
    r = run("ask", "hi", "--yes-no", "Is it?", "--model", "micro-general", env=env)
    assert r.returncode == 2 and "Traceback" not in r.stderr and len(r.stderr.strip().splitlines()) == 1
    d = run("doctor", env=env)
    assert d.returncode == 1 and "[FAIL] model file" in d.stdout and "Delete it and fetch it again" in d.stdout


def test_copies_and_unfinished_downloads_are_not_models(tmp_path, monkeypatch):
    monkeypatch.setenv("SPARROW_MODELS", str(tmp_path))
    for name in ("sparrow-nano-general-v1.1 (1).sparrow", "sparrow-nano-general-v1.1 copy.sparrow",
                 "sparrow-nano-general-v1.1.sparrow.part", "sparrow-nano-general-v1.1.sparrow.crdownload",
                 ".sparrow-nano-general-v9.9.123.part"):
        shutil.copy(NANO, tmp_path / name)
    (tmp_path / "sparrow-nano-general-v9.0.sparrow").mkdir()          # a folder with a model's name
    assert available_models() == ["sparrow-nano-general-v1.1", "sparrow-nano-robot-v1.2"]
    assert sparrow_decider._resolve("nano-general") == NANO
    with pytest.raises(FileNotFoundError):
        sparrow_decider._resolve("sparrow-nano-general-v1.1 (1)")
    out = run("doctor", env={**ENV, "SPARROW_MODELS": str(tmp_path)}).stdout
    assert out.count("not a model") >= 3 and "it is never loaded" in out


def test_the_newest_version_wins_by_number(tmp_path, monkeypatch):
    monkeypatch.setenv("SPARROW_MODELS", str(tmp_path))
    for v in ("v1.9", "v1.10", "v1.2"):
        renamed(tmp_path / f"sparrow-mine-general-{v}.sparrow", f"sparrow-mine-general-{v}")
    assert connect("mine-general").name == "sparrow-mine-general-v1.10"


def npy(shape, dtype="<f4", data=b""):
    header = repr({"descr": dtype, "fortran_order": False, "shape": shape}).encode()
    header += b" " * (64 - (10 + len(header) + 1) % 64) + b"\n"
    return b"\x93NUMPY\x01\x00" + len(header).to_bytes(2, "little") + header + data


def npz(arrays, compress=zipfile.ZIP_STORED):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compress) as z:
        for name, raw in arrays.items():
            z.writestr(name + ".npy", raw)
    return buf.getvalue()


def odd_files(tmp):
    p = parts()
    with zipfile.ZipFile(io.BytesIO(p["model.npz"])) as z:
        arrays = {n[:-4]: z.read(n) for n in z.namelist()}
    first = next(iter(arrays))
    yield "a text file", lambda path: open(path, "wb").write(b"hello\n")
    yield "an empty file", lambda path: open(path, "wb").close()
    yield "a zip of something else", lambda path: write_model(path, {"readme.txt": "hi"})
    yield "no weights", lambda path: write_model(path, {k: v for k, v in p.items() if k != "model.npz"})
    yield "no tokenizer", lambda path: write_model(path, {k: v for k, v in p.items() if k != "tokenizer.json"})
    yield "config is not JSON", lambda path: write_model(path, {**p, "config.json": b"{not json"})
    yield "config is a list", lambda path: write_model(path, {**p, "config.json": b"[1, 2]"})
    yield "tokenizer is a string", lambda path: write_model(path, {**p, "tokenizer.json": b'"x"'})
    yield "weights are not an archive", lambda path: write_model(path, {**p, "model.npz": b"\x00" * 5000})
    yield "an array that claims a trillion numbers", lambda path: write_model(
        path, {**p, "model.npz": npz({**arrays, first: npy((1 << 40,))})})
    yield "an array that claims more rows than it has", lambda path: write_model(
        path, {**p, "model.npz": npz({**arrays, first: npy((1 << 20, 1 << 12), data=b"\0" * 64)})})
    yield "an array of Python objects", lambda path: write_model(
        path, {**p, "model.npz": npz({**arrays, first: npy((2,), "|O", b"\x80\x04N.")})})
    yield "an array is missing", lambda path: write_model(
        path, {**p, "model.npz": npz({k: v for k, v in arrays.items() if k != first})})
    yield "an array has the wrong shape", lambda path: write_model(
        path, {**p, "model.npz": npz({**arrays, "mlp.0.bias": npy((3,), data=b"\0" * 12)})})
    yield "weights of another model", lambda path: write_model(path, {**p, "model.npz": parts(
        NANO.replace("nano-general-v1.1", "nano-robot-v1.2"))["model.npz"]})
    yield "a tokenizer for other weights", lambda path: write_model(
        path, {**p, "tokenizer.json": json.dumps({"vocab": {**json.loads(p["tokenizer.json"])["vocab"], "zzzz": 10 ** 9}})})
    yield "not-a-number weights", lambda path: write_model(
        path, {**p, "model.npz": npz({**arrays, "mlp.4.bias": npy((1,), data=np.float32("nan").tobytes())})})
    yield "config.json twice", lambda path: _twice(path, p)
    yield "a member that points far past the end", lambda path: _far_offset(path)
    yield "a config that claims a huge size", lambda path: _huge_claim(path)


def _twice(path, p):
    with zipfile.ZipFile(path, "w") as z, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for name in ("config.json", "tokenizer.json", "model.npz", "config.json"):
            z.writestr(name, p[name])


def _far_offset(path):
    """The central directory says model.npz starts 3 GB into a 2 MB file."""
    data = bytearray(open(NANO, "rb").read())
    at = data.rindex(b"PK\x01\x02", 0, data.rindex(b"model.npz"))
    data[at + 42:at + 46] = (3 << 30).to_bytes(4, "little")
    open(path, "wb").write(data)


def _huge_claim(path):
    """The central directory says config.json unpacks to 4 GB."""
    data = bytearray(open(NANO, "rb").read())
    at = data.index(b"PK\x01\x02")
    data[at + 24:at + 28] = (0xFFFFFFF0).to_bytes(4, "little")
    open(path, "wb").write(data)


ODD = [name for name, _ in odd_files(None)]


@pytest.mark.parametrize("what", ODD)
def test_an_odd_model_file_is_refused_with_its_reason(tmp_path, what):
    path = str(tmp_path / "sparrow-odd-general-v1.0.sparrow")
    dict(odd_files(tmp_path))[what](path)
    tracemalloc.start()
    try:
        with pytest.raises(ValueError) as e:
            Decider.load(path)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert path in str(e.value) and "cannot be used as a model" in str(e.value)
    assert not isinstance(e.value, zipfile.BadZipFile)
    assert peak < 200 << 20, f"{what}: refusing it took {peak >> 20} MB"


def test_an_odd_model_file_on_the_command_line_is_one_line(tmp_path):
    path = str(tmp_path / "sparrow-odd-general-v1.0.sparrow")
    dict(odd_files(tmp_path))["an array that claims a trillion numbers"](path)
    r = run("ask", "hi", "--yes-no", "Is it?", "--model", path)
    assert r.returncode == 2 and "Traceback" not in r.stderr and len(r.stderr.strip().splitlines()) == 1
    assert "says it holds" in r.stderr


def test_the_real_models_still_load_and_answer_the_same():
    d = Decider.load()
    r = d.choose("User: I was charged twice for order 1182, I want my money back", "Which tool fits this request?",
                 {"flights": "search and book flights", "refunds": "refund a payment", "weather": "forecasts for a city",
                  "calendar": "create or move meetings"})
    assert (r.value, r.probability) == ("refunds", 0.9795)
    assert Decider.load("nano-robot").name == "sparrow-nano-robot-v1.2"
    assert Decider.load(os.path.join(ROOT, "examples", "support-desk", "online-store.sparrow")).name


def test_add_model_copies_once_and_leaves_no_part(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    monkeypatch.setenv("SPARROW_MODELS", str(cache))
    src = renamed(tmp_path / "sparrow-mine-general-v1.0.sparrow", "sparrow-mine-general-v1.0")
    target = add_model(src)
    assert target == str(cache / "sparrow-mine-general-v1.0.sparrow") and open(target, "rb").read() == open(src, "rb").read()
    assert add_model(src) == target, "adding the same file again is fine"
    assert os.listdir(cache) == ["sparrow-mine-general-v1.0.sparrow"], "no second copy and no temporary file"
    assert connect("mine-general").name == "sparrow-mine-general-v1.0"
    other = tmp_path / "x" / "sparrow-mine-general-v1.0.sparrow"
    other.parent.mkdir()
    renamed(other, "sparrow-something-else-v1.0")
    with pytest.raises(ValueError, match="a different file is already at"):
        add_model(str(other))
    assert open(target, "rb").read() == open(src, "rb").read(), "the model that was there is untouched"


def test_an_interrupted_add_leaves_nothing_behind(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    monkeypatch.setenv("SPARROW_MODELS", str(cache))
    src = renamed(tmp_path / "sparrow-mine-general-v1.0.sparrow", "sparrow-mine-general-v1.0")

    def half_then_stop(a, b, length=0):
        b.write(a.read(100_000))
        raise KeyboardInterrupt

    monkeypatch.setattr(shutil, "copyfileobj", half_then_stop)
    with pytest.raises(KeyboardInterrupt):
        add_model(src)
    assert os.listdir(cache) == [] and "sparrow-mine-general-v1.0" not in available_models()
    monkeypatch.undo()
    monkeypatch.setenv("SPARROW_MODELS", str(cache))
    assert add_model(src).endswith("sparrow-mine-general-v1.0.sparrow"), "and the next try works"


def test_add_model_refuses_what_is_not_a_model(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    monkeypatch.setenv("SPARROW_MODELS", str(cache))
    cut = tmp_path / "sparrow-micro-general-v1.1.sparrow"
    cut.write_bytes(open(NANO, "rb").read()[:500_000])
    with pytest.raises(ValueError, match="cannot be used as a model"):
        add_model(str(cut))
    copy = tmp_path / "sparrow-nano-general-v1.1 (1).sparrow"
    shutil.copy(NANO, copy)
    with pytest.raises(ValueError, match="not a model file name"):
        add_model(str(copy))
    with pytest.raises(FileNotFoundError):
        add_model(str(tmp_path / "nothing.sparrow"))
    assert not cache.exists() or os.listdir(cache) == []


def test_models_add_on_the_command_line(tmp_path):
    env = {**ENV, "SPARROW_MODELS": str(tmp_path / "cache")}
    src = renamed(tmp_path / "sparrow-mine-general-v1.0.sparrow", "sparrow-mine-general-v1.0")
    r = run("models", "--add", src, "--json", env=env)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["added"] == "sparrow-mine-general-v1.0"
    assert "sparrow-mine-general-v1.0" in run("models", env=env).stdout.split()
    bad = run("models", "--add", str(tmp_path / "nothing.sparrow"), env=env)
    assert bad.returncode == 2 and "Traceback" not in bad.stderr


# ---- 6. types -------------------------------------------------------------------------------------------------

def test_the_package_ships_type_information():
    assert os.path.exists(os.path.join(os.path.dirname(sparrow_decider.__file__), "py.typed"))
    assert 'sparrow_decider = ["py.typed"]' in read("pyproject.toml") and '"Typing :: Typed"' in read("pyproject.toml")


TYPED = '''
import asyncio
from sparrow_decider import AsyncDecider, Choice, Decider, RemoteDecider, Score, YesNo, connect, connect_async

d = connect()
reveal_type(d)
r = d.choose("text", "Which?", {"a": "one", "b": "two"})
reveal_type(r)
value: str = r.or_else("fallback")
yn: YesNo = d.yes_no("text", "Is it?")
sc: Score = connect("nano-robot").score("text", "How much?", ["low", "high"])
with connect("http://127.0.0.1:8000", timeout=2.0, retries=0) as remote:
    reveal_type(remote)
    answers = remote.ask("text", {"q": {"type": "noul", "instructions": "Is it?"}})
    reveal_type(answers)
if isinstance(d, RemoteDecider):
    print(d.health())
kept = connect(Decider.load())
reveal_type(kept)
also = connect(RemoteDecider("http://127.0.0.1:8000"))
reveal_type(also)
print(also.health(), also.packs())

async def main() -> Choice:
    a = connect_async()
    reveal_type(a)
    async with connect_async("http://127.0.0.1:8000") as b:
        reveal_type(b)
        reveal_type(await b.yes_no("text", "Is it?"))
    return await a.choose("text", "Which?", ["a", "b"])

reveal_type(asyncio.run(main()))
'''
WRONG = '''
from sparrow_decider import connect
connect().health()                       # a local model has no health(): connect() may return one
n: int = connect().choose("text", "Which?", ["a", "b"])
'''


def test_connect_types_check_with_mypy(tmp_path):
    api = pytest.importorskip("mypy.api")
    good, bad = tmp_path / "typed.py", tmp_path / "wrong.py"
    good.write_text(TYPED)
    bad.write_text(WRONG)
    cfg = ["--strict", "--no-incremental", "--cache-dir", str(tmp_path / "cache")]
    out, err, code = api.run([*cfg, str(good)])
    assert "error:" not in out, out + err
    shown = re.findall(r'Revealed type is "(.*?)"', out)
    either = {"sparrow_decider.Decider", "sparrow_decider.client.RemoteDecider"}      # written A | B or Union[A, B]
    assert [set(re.findall(r"[\w.]+", s)) - {"Union"} for s in (shown[0], shown[2])] == [either, either], out
    assert [shown[1]] + shown[3:] == [
        "sparrow_decider.results.Choice", "sparrow_decider.results.Answers", "sparrow_decider.Decider",
        "sparrow_decider.client.RemoteDecider", "sparrow_decider.client.AsyncDecider", "sparrow_decider.client.AsyncDecider",
        "sparrow_decider.results.YesNo", "sparrow_decider.results.Choice"], out
    out, err, code = api.run([*cfg, str(bad)])
    assert code == 1 and out.count("error:") == 2 and "health" in out and "Choice" in out, out


def test_connect_returns_what_the_types_say(pair):
    with connect(pair[1].url) as again:
        assert isinstance(connect(), Decider) and isinstance(again, sparrow_decider.RemoteDecider)
    assert connect(pair[0]) is pair[0] and connect(pair[1]) is pair[1]
    assert isinstance(sparrow_decider.connect_async(), sparrow_decider.AsyncDecider)


def test_async_health_on_a_local_model_is_a_type_error():
    import asyncio

    async def go():
        async with sparrow_decider.connect_async() as a:
            with pytest.raises(TypeError, match="local model"):
                await a.health()
    asyncio.run(go())


# ---- 8. notices, and 9. the timed message --------------------------------------------------------------------

def test_notice_covers_what_the_package_ships():
    notice = read("NOTICE")
    package = notice.split("In this repository only")[0]
    assert "_bench_massive.py" in package and "MASSIVE 1.1" in package and "CC BY 4.0" in package
    assert "creativecommons.org/licenses/by/4.0" in package and "Changes:" in package
    assert "potion-base-8M" in package and "MIT" in package
    assert 'license-files = ["LICENSE", "NOTICE", "LICENSES/*.txt"]' in read("pyproject.toml")
    shipped = os.listdir(os.path.join(ROOT, "python", "sparrow_decider", "models"))
    assert sorted(f for f in shipped if f.endswith(".sparrow")) == ["sparrow-nano-general-v1.1.sparrow",
                                                                    "sparrow-nano-robot-v1.2.sparrow"]


def test_the_timed_message_has_twelve_words_and_nothing_says_eleven():
    assert len(bench.MESSAGE.split()) == 12
    for path in ("README.md", "bench/README.md", "CHANGELOG.md", "docs/limits.md", "docs/models.md",
                 *(f"publishing/hf/sparrow-{m}/README.md" for m in ("nano-general", "micro-general", "tiny-general",
                                                                    "small-general"))):
        text = read(*path.split("/"))
        for hit in re.finditer(r"11[- ]word|eleven[- ]word", text):
            line = text[text.rfind("\n", 0, hit.start()) + 1:text.find("\n", hit.end())]
            assert "12" in line, f"{path} still says 11 words: {line}"
    assert "12-word message" in read("README.md") and "12-word message" in read("publishing", "hf", "sparrow-nano-general", "README.md")
