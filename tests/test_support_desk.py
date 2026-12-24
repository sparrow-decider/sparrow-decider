"""examples/support-desk: routing, the cut-off rule, tuning, the desk, file reading, the web page's safety and the evaluation helpers."""
import csv
import http.client
import io
import json
import os
import signal
import socket
import subprocess
import sys
import threading

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "examples", "support-desk")
sys.path[:0] = [EX, os.path.join(EX, "evaluation")]
import app  # noqa: E402
import desk as D  # noqa: E402
import prepare_data  # noqa: E402
import tune  # noqa: E402
from sparrow_decider import Decider  # noqa: E402

SMALL = {"question": "Which team should handle this message?", "teams": {"Billing": "charges and refunds", "Sign-in": "passwords and login", "Shipping": "parcels and delivery"}, "cutoff": 0.5}
WORDS = {"Billing": ["refund", "charged", "invoice", "card"], "Sign-in": ["password", "login", "locked", "code"], "Shipping": ["parcel", "courier", "delivery", "tracking"]}


def labelled(n=60, seed=0):
    rng, teams = np.random.default_rng(seed), list(WORDS)
    out = [(f"{rng.choice(['hi', 'please help', 'hello'])} my {rng.choice(WORDS[teams[i % 3]])} number {i} is wrong", teams[i % 3]) for i in range(n)]
    return [m for m, _ in out], [t for _, t in out]


@pytest.fixture
def small(tmp_path):
    d = D.Desk(str(tmp_path / "data"), SMALL)
    yield d
    d.close()


def test_cutoff_rule():
    top = np.linspace(0.99, 0.5, 100)
    right = np.arange(100) < 60
    c = D.pick_cutoff(top, right)
    kept = top >= c
    assert 20 <= kept.sum() and (~right[kept]).mean() < 0.10
    assert D.pick_cutoff(top[:19], np.ones(19, bool)) is None          # too few to judge
    assert D.pick_cutoff(top, np.zeros(100, bool)) is None
    assert D.pick_cutoff([], []) is None
    assert D.pick_cutoff([0.9] * 30, [True] * 29 + [False]) == 0.9
    assert D.pick_cutoff([0.9] * 30, [True] * 20 + [False] * 10) is None  # ties are kept or dropped together
    assert D.summary([[0.9, 0.1]], [0], None)["alone"] == 0


def test_gradients_match_finite_differences():
    m, y = labelled(6)
    tr = tune.Trainer(Decider.load(), SMALL["question"], SMALL["teams"], m)
    y = np.array([tr.names.index(t) for t in y])
    p = {k: v.astype(np.float64) for k, v in tr.start.items()}

    def loss():
        z, _ = tr.forward(p, tr.X)
        return -np.log(tune.softmax(z)[np.arange(6), y]).sum()
    z, cache = tr.forward(p, tr.X)
    dz = tune.softmax(z)
    dz[np.arange(6), y] -= 1
    g = tr.backward(p, cache, dz)
    for k in ("E", "mlp.0.weight", "mlp.2.bias", "mlp.4.weight"):
        i = np.unravel_index(np.abs(g[k]).argmax(), g[k].shape)
        old = p[k][i]
        p[k][i] = old + 1e-4
        up = loss()
        p[k][i] = old - 1e-4
        down = loss()
        p[k][i] = old
        assert g[k][i] == pytest.approx((up - down) / 2e-4, rel=1e-3), k


def test_trainer_agrees_with_the_runtime():
    d = Decider.load()
    m = ["where is my parcel", "I was charged twice"]
    tr = tune.Trainer(d, SMALL["question"], SMALL["teams"], m)
    q = {"type": "choice", "instructions": SMALL["question"], "criteria": SMALL["teams"]}
    want = np.array([d.probs(x, q)[3] for x in m])
    assert np.allclose(tune.softmax(tr.logits(tr.start, tr.X) / d.temps["choice"]), want, atol=2e-3)
    with pytest.raises(ValueError, match="cannot be tuned"):
        tune.Trainer(Decider.load("nano-robot"), SMALL["question"], SMALL["teams"], m)


def test_tuning_from_the_desk(small):
    m, t = labelled(60)
    small.add([{"message": x, "ref": "", "team": ""} for x in m])
    with pytest.raises(D.DeskError, match="at least 50"):
        small.start_tuning()
    for i, x in enumerate(t):
        small.answer(i + 1, x)
    info = D.tune_desk(small.router, *small.labels(), small.folder)
    assert small.state()["tuned"] is None and small.state()["candidate"]["labels"] == 60      # not in use until a person says so
    assert info["held_out"]["right"] > 0.9
    small.use_tuned()
    assert small.router.model.name == "support-desk-tuned" and small.router.cutoff == info["cutoff"]
    m2, t2 = labelled(30, seed=5)
    assert np.mean([small.router.decide(a)["team"] == b for a, b in zip(m2, t2)]) > 0.9
    path = os.path.join(small.folder, info["file"])
    assert Decider.load(path).choose(m2[0], SMALL["question"], SMALL["teams"], min_probability=0).best == t2[0]     # an ordinary model file
    other = D.Router({**SMALL, "teams": {**SMALL["teams"], "Other": "anything else"}}, small.folder)
    assert other.tuned is None                                                                # changed teams: the tuned model is not used
    small.back_to_shipped()
    assert small.router.tuned is None


def test_desk_flow(small):
    assert small.add([{"message": "my parcel is late", "ref": "A1", "team": ""}, {"message": "zzz", "ref": "A2", "team": ""}]) == (2, 0)
    assert small.add([{"message": "my parcel is late", "ref": "A1", "team": ""}]) == (0, 1)
    small.router.cutoff = None
    small.add([{"message": "refund my card", "ref": "", "team": ""}])
    n, rows = small.rows("review")
    assert n and rows[-1]["reason"] == "unsure" and all(r["team"] is None for r in rows)
    small.answer(rows[0]["id"], "Billing")
    with pytest.raises(D.DeskError):
        small.answer(rows[0]["id"], "Nobody")
    with pytest.raises(D.DeskError):
        small.answer(999, "Billing")
    out = list(csv.DictReader(io.StringIO(small.export())))
    assert len(out) == 3 and {r["status"] for r in out} <= {"sent", "needs review", "answered"}
    assert next(r for r in out if r["status"] == "answered")["decided_by"] == "person"
    small.reopen(rows[0]["id"])
    assert small.state()["counts"]["done"] == 0
    assert small.rows(search="PARCEL")[0] == 1


def test_one_in_ten_sure_messages_is_checked(small):
    small.router.cutoff = 0.0
    small.add([{"message": f"parcel {i}", "ref": "", "team": ""} for i in range(40)])
    assert small.state()["counts"] == {"sent": 36, "review": 4, "done": 0}


@pytest.mark.parametrize("text,name,want", [
    ("one\nstill one\n\ntwo", "", ["one\nstill one", "two"]),
    ("id,message\n1,hello there\n2,\n", "a.csv", ["hello there"]),
    ("\ufeffid;message\n1;hello, there\n", "a.csv", ["hello, there"]),
    ('[{"text": "a"}, {"text": "b"}]', "a.json", ["a", "b"]), ('["a", "b"]', "", ["a", "b"]),
    ('{"body": "a", "subject": "S"}\n{"body": "b"}', "a.jsonl", ["S\na", "b"]),
    ("Hello, my text is broken", "", ["Hello, my text is broken"])])
def test_reading(text, name, want):
    assert [r["message"] for r in D.read_messages(text, name)] == want


@pytest.mark.parametrize("text,name,say", [("", "", "no messages"), ("a,b\n1,2\n", "x.csv", "Found: a, b"), ("{bad", "x.json", "not valid JSON"), ("message\n\n", "x.csv", "No messages|empty")])
def test_reading_errors_say_what_to_do(text, name, say):
    with pytest.raises(D.DeskError, match=say):
        D.read_messages(text, name)


def test_export_cannot_carry_a_formula():
    assert D.to_csv([{"id": 1, "message": "=HYPERLINK(1)"}], ("id", "message")).splitlines()[1] == "1,'=HYPERLINK(1)"


def cli(*args, **kw):
    env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "python")}
    return subprocess.run([sys.executable, os.path.join(EX, "desk.py"), *args], capture_output=True, text=True, env=env, **kw)


def test_busy_port_says_what_to_do():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        port = s.getsockname()[1]
        r = cli("--sample", "--no-browser", "--port", str(port), timeout=60)
    assert r.returncode == 2 and r.stderr.strip() == f"desk: Port {port} is in use. Try --port {port + 1}"


def test_command_line(tmp_path):
    r = cli("route", os.path.join(EX, "samples.csv"), "--data", str(tmp_path / "none"))
    rows = list(csv.DictReader(io.StringIO(r.stdout)))
    assert r.returncode == 0 and len(rows) == 26 and {x["person"] for x in rows} == {"True", "False"}
    r = cli("route", "-", "--json", input="where is my parcel?")
    assert json.loads(r.stdout)[0]["team"] == "Shipping"
    r = cli("route", "missing.csv")
    assert r.returncode == 2 and "Cannot open missing.csv" in r.stderr and "Traceback" not in r.stderr
    m, t = labelled(60)
    (tmp_path / "s.json").write_text(json.dumps(SMALL))
    (tmp_path / "l.csv").write_text("message,team\n" + "\n".join(f"{a},{b}" for a, b in zip(m, t)))
    args = (str(tmp_path / "l.csv"), "--data", str(tmp_path / "d"), "--settings", str(tmp_path / "s.json"))
    r = cli("tune", *args)
    assert r.returncode == 0 and "after tuning" in r.stdout, r.stderr
    assert json.loads(cli("check", *args, "--json").stdout)["model"] == "support-desk-tuned"


@pytest.fixture
def web(small):
    small.add([{"message": "<b>hi</b> where is my parcel", "ref": "", "team": ""}])
    s = app.make_server(small, 0)
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def call(method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=10)
        c.request(method, path, None if body is None else json.dumps(body), {k.replace("_", "-"): v for k, v in headers.items()})
        r = c.getresponse()
        return r.status, r.read().decode()
    yield call
    s.shutdown()
    s.server_close()


def test_web(web):
    js = {"content_type": "application/json"}
    assert web("GET", "/")[0] == 200 and "innerHTML" not in web("GET", "/")[1]
    assert json.loads(web("GET", "/api/state")[1])["counts"]["sent"] + json.loads(web("GET", "/api/state")[1])["counts"]["review"] == 1
    assert web("POST", "/api/add", {"text": "a\n\nb"}, **js) == (200, '{"added": 2, "skipped": 0}')
    assert web("POST", "/api/answer", {"id": 1, "team": "Shipping"}, **js)[0] == 200
    status, text = web("POST", "/api/answer", {"id": 1, "team": "X"}, **js)
    assert status == 400 and "Unknown team" in text
    assert web("GET", "/export.csv")[1].startswith("\ufeffid,message,team")
    # another web site open in the same browser cannot read or change the desk
    assert web("GET", "/api/state", host="evil.example")[0] == 403
    assert web("POST", "/api/clear", {}, content_type="text/plain")[0] == 403
    assert web("POST", "/api/clear", {}, origin="https://evil.example", **js)[0] == 403
    assert web("GET", "/../desk.py")[0] == 404


def test_shipped_settings_and_opening_rule():
    s = D.load_settings(os.path.join(EX, "desk.json"))
    assert len(s["teams"]) == 10 and set(s["teams"]) == set(prepare_data.TEAM.values()) and s["urgency"]["enabled"] is False
    ready = D.Router(s)
    assert ready.ready and ready.cutoff == ready.model.cfg["tuned"]["cutoff"] == 0.9 and ready.model.name == "sparrow-support-desk-online-store"
    assert ready.decide("I forgot my password and the reset email never arrives")["team"] == "Sign-in"
    other = D.Router({**s, "teams": {**s["teams"], "Other": "anything else"}})
    assert not other.ready and other.cutoff == 0.95                      # changed teams: back to the untuned model
    turns = [["agent", "Hello"], ["customer", "hi there"], ["agent", "yes?"], ["customer", "my parcel has not arrived in two weeks"], ["agent", "name?"], ["customer", "Ann"]]
    assert prepare_data.opening(turns) == "hi there my parcel has not arrived in two weeks"
    assert prepare_data.opening([["customer", "hi"]]) is None


def test_guides_match_the_results(capsys, monkeypatch):
    import re
    monkeypatch.chdir(ROOT)
    guide, jev = (open(os.path.join("docs", "guides", f), encoding="utf-8").read() for f in ("support-desk.md", "compare-jev.md"))
    blocks = re.findall(r"^```python\n(.*?)^```", guide, re.S | re.M)
    exec(compile(blocks[1], "support-desk.md", "exec"), {})
    assert "Sign-in 0.961" in capsys.readouterr().out
    for text in (guide, open("README.md", encoding="utf-8").read(), open(os.path.join(EX, "page.html"), encoding="utf-8").read()):
        assert "777" not in text                        # that cut-off was not in the test plan
    with open(os.path.join(EX, "evaluation", "results.json")) as f:
        res = json.load(f)
    page = open(os.path.join(EX, "evaluation", "RESULTS.md"), encoding="utf-8").read()
    for arm in res["arms"].values():
        assert f"{arm['accuracy']}%" in page
    a = res["arms"]
    assert f"from {a['nano shipped']['accuracy']}% to {a['nano 1000']['accuracy']}% right" in jev
    assert f"{a['nano 200']['wrong_alone']}% wrong" in guide
    for text in (guide, jev, page):
        assert text.isascii()
        for link in re.findall(r"\]\((?!http)([^)#]+)", text):
            folder = os.path.join(EX, "evaluation") if text is page else os.path.join("docs", "guides")
            assert os.path.exists(os.path.join(folder, link)), link


def test_ready_model_is_not_sure_and_wrong_on_reported_messages():
    r = D.Router(D.load_settings(os.path.join(EX, "desk.json")))
    for m in ("I was charged twice for order 1182, I want my money back", "I was charged twice for my order", "I want my money back",
              "There is a double charge on my credit card"):
        d = r.decide(m)
        assert d["person"] or d["team"] == "Billing disputes", (m, d)
    for m in ("Thank you so much", "hello", "I want to speak to a person", "Are you hiring?"):
        assert r.decide(m)["person"], m


def test_ready_model_numbers_match_the_results():
    with open(os.path.join(EX, "evaluation", "ready-results.json")) as f:
        a = json.load(f)["after"]
    assert a["pass"] and a["cutoff"] == 0.9
    right, (n, sent, wrong) = round(a["abcd_test"]["right"] * 1002), a["topics_messages_sent_wrong"]["ALL"]
    assert (right, n, sent, wrong) == (861, 220, 50, 4)
    for path in (os.path.join(ROOT, "docs", "guides", "support-desk.md"), os.path.join(EX, "page.html"), os.path.join(EX, "evaluation", "RESULTS.md")):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        assert all(x in text for x in ("861", "220", "535")) and "875 of the" not in text, path
    r = D.Router(D.load_settings(os.path.join(EX, "desk.json")))
    with open(os.path.join(EX, "evaluation", "new-topics-test.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    s = D.summary(r.probs([x["message"] for x in rows]), r.numbers([x["team"] for x in rows]), r.cutoff)      # the shipped file still gives these
    assert s == a["new_set"]


def test_no_team_teaches_doubt(small):
    z = np.zeros((2, 3), np.float32)
    assert np.allclose(tune.targets([1, -1], 3), [[0, 1, 0], [1 / 3] * 3]) and tune.best_temperature(z, np.array([1, -1])) > 0
    s = D.summary([[0.9, 0.1], [0.8, 0.2], [0.5, 0.5]], [0, -1, -1], 0.7)
    assert s["right"] == 1 and s["wrong_alone"] == 0.5 and (s["no_team"], s["no_team_sent"]) == (2, 1)
    m, t = labelled(60)
    chat = [f"{a} {b}" for a in ("thanks", "lovely weather", "happy birthday", "good morning", "nice shop") for b in ("today", "friend", "everyone", "again")]
    small.add([{"message": x, "ref": "", "team": ""} for x in m + chat])
    for i, x in enumerate(t + [D.NO_TEAM] * len(chat)):
        small.answer(i + 1, x)
    assert small.state()["per_team"][D.NO_TEAM] == 20 and small.rows(team=D.NO_TEAM)[0] == 20
    info = D.tune_desk(small.router, *small.labels(), small.folder)
    assert info["held_out"]["no_team"] == 20 and info["held_out"]["right"] > 0.9
    small.use_tuned()
    assert small.router.probs(["thanks everyone"]).max() < small.router.probs(["my parcel"]).max()


def test_advice_names_the_better_method():
    n = 200
    good, bad = np.arange(n) < 180, np.arange(n) < 140
    verdict, text = D.advice(bad, good, "word counts")
    assert verdict == "word counts" and "180 of 200" in text and "docs/guides/support-desk.md" in text
    assert D.advice(good, bad, "word counts")[0] == "sparrow"
    assert D.advice(good, np.arange(n) < 183, "word counts")[0] == "similar"        # 3 more could be chance
    assert D.advice(good, good, "word counts")[0] == "similar"


def test_comparison_works_without_scikit_learn(monkeypatch, small, tmp_path, capsys):
    monkeypatch.setitem(sys.modules, "sklearn", None)
    monkeypatch.setitem(sys.modules, "sklearn.feature_extraction.text", None)
    m, t = labelled(60)
    c = D.tune_desk(small.router, m, t, small.folder)["comparison"]
    assert c["made_with"] == "numpy (wordcount.py)" and set(c["methods"]) == {"tuned Sparrow", "word counts", "letter groups"}
    assert c["methods"]["word counts"]["right"] >= 0.9, "the made-up messages differ by one word, which word counts can learn"
    assert c["verdict"] in ("similar", "sparrow", "word counts")
    path = tmp_path / "labelled.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([("message", "team"), *zip(m, t)])
    settings = tmp_path / "desk.json"
    settings.write_text(json.dumps(SMALL))
    assert D.main(["compare", str(path), "--settings", str(settings), "--data", str(tmp_path / "none")]) == 0
    out = capsys.readouterr().out
    assert "word counts" in out and "letter groups" in out and "made with numpy (wordcount.py)" in out


def test_word_counts_in_numpy_learn_and_give_probabilities():
    from wordcount import WordCounts, letter_features, word_features
    assert word_features("My parcel is LATE, a") == ["my", "parcel", "is", "late", "my parcel", "parcel is", "is late"]
    assert letter_features("ab") == [" a", "ab", "b ", " ab", "ab ", " ab "]
    m, t = labelled(90)
    y = np.array([list(WORDS).index(x) for x in t])
    for letters in (False, True):
        model = WordCounts(letters=letters).fit(m[:60], y[:60], teams=3)
        p = model.predict_proba(m[60:] + ["", "zzzz qqqq"])
        assert p.shape == (32, 3) and np.allclose(p.sum(1), 1) and (p >= 0).all()
        assert (p[:30].argmax(1) == y[60:]).mean() >= 0.9
        assert np.allclose(p[30], p[31]), "a message with no known word gets the same answer as an empty one"
        assert (model.predict(m[60:]) == p[:30].argmax(1)).all()
    with pytest.raises(ValueError):
        WordCounts().fit(["a b"], [-1])
    one = WordCounts().fit(["refund please", "refund now"], [1, 1], teams=3).predict_proba(["refund"])
    assert one.argmax() == 1 and one.shape == (1, 3), "a team with no example is still a column"


def test_word_counts_in_numpy_agree_with_scikit_learn():
    pytest.importorskip("sklearn")
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from wordcount import WordCounts
    with open(os.path.join(EX, "extra-messages.csv"), encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["team"] and r["team"] != D.NO_TEAM]
    names = sorted({r["team"] for r in rows})
    m, y = [r["message"] for r in rows], np.array([names.index(r["team"]) for r in rows])
    test = np.arange(len(y)) % 4 == 0
    tr, te = [x for x, k in zip(m, test) if not k], [x for x, k in zip(m, test) if k]
    mine = WordCounts().fit(tr, y[~test], len(names)).predict(te)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        sk = make_pipeline(TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 2)), LogisticRegression(C=100, max_iter=2000))
        theirs = sk.fit(tr, y[~test]).predict(te)
    assert (mine == theirs).mean() >= 0.93, "same recipe, another solver: nearly every pick is the same"
    assert abs(int((mine == y[test]).sum()) - int((theirs == y[test]).sum())) <= 4


def test_word_count_recipe_and_comparison(small, monkeypatch, capsys):
    pytest.importorskip("sklearn")
    import re
    m, t = labelled(60)
    small.add([{"message": x, "ref": "", "team": ""} for x in m])
    for i, x in enumerate(t):
        small.answer(i + 1, x)
    c = D.tune_desk(small.router, *small.labels(), small.folder)["comparison"]
    assert set(c["methods"]) == {"tuned Sparrow", "word counts", "letter groups"} and c["verdict"] in ("similar", "sparrow", "word counts")
    with open(os.path.join(small.folder, "support-desk.csv"), "w", encoding="utf-8-sig") as f:
        f.write(small.export())
    monkeypatch.chdir(small.folder)
    with open(os.path.join(ROOT, "docs", "guides", "support-desk.md"), encoding="utf-8") as f:
        code = re.findall(r"^```python\n(.*?)^```", f.read(), re.S | re.M)[0]
    exec(compile(code, "recipe", "exec"), {})
    assert "Shipping" in capsys.readouterr().out


def test_removed_messages_leave_no_text_in_the_file(small):
    secret = "zebra-4417 is my door code"
    small.add([{"message": f"{secret} {i} " + "x" * 300, "ref": "", "team": ""} for i in range(80)])
    path = os.path.join(small.folder, "desk.db")
    assert secret.encode() in open(path, "rb").read()
    small.clear()
    assert small.db.execute("select count(*) from messages").fetchone()[0] == 0
    for f in os.listdir(small.folder):
        if os.path.isfile(os.path.join(small.folder, f)):
            assert secret.encode() not in open(os.path.join(small.folder, f), "rb").read(), f


@pytest.mark.skipif(os.name == "nt", reason="needs POSIX signals")
@pytest.mark.parametrize("name", ["SIGHUP", "SIGTERM"])
def test_sample_desk_is_removed_when_the_terminal_closes(tmp_path, name):
    env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "python"), "TMPDIR": str(tmp_path)}
    p = subprocess.Popen([sys.executable, os.path.join(EX, "desk.py"), "--sample", "--no-browser", "--port", "0"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    try:
        assert "ready" in p.stdout.readline()
        assert list(tmp_path.glob("support-desk-*/desk.db"))
        p.send_signal(getattr(signal, name))
        p.communicate(timeout=20)
    finally:
        p.kill()
    assert not list(tmp_path.glob("support-desk-*"))


def test_unreadable_csv_says_what_to_do():
    with pytest.raises(D.DeskError, match="not a readable CSV"):
        D.read_messages("message,team\rhello,Shipping\rbye,Orders\r", "x.csv")


def test_errors_cross_between_desk_and_page_when_run_as_a_script(tmp_path):
    """`python desk.py` is `__main__`; app.py must still catch its errors, and it app.py's."""
    env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "python"), "PYTHONUNBUFFERED": "1"}
    start = [sys.executable, os.path.join(EX, "desk.py"), "--no-browser", "--sample", "--port"]
    p = subprocess.Popen([*start, "0"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    try:
        port = int(p.stdout.readline().rsplit(":", 1)[1])

        def post(path, body):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            c.request("POST", path, json.dumps(body), {"content-type": "application/json"})
            r = c.getresponse()
            return r.status, r.read().decode()
        status, text = post("/api/tune", {})
        assert status == 400 and "at least 50 answered messages" in text
        status, text = post("/api/answer", {"id": 1, "team": "Nope"})
        assert status == 400 and "Unknown team" in text
        r = subprocess.run([*start, str(port)], capture_output=True, text=True, env=env, timeout=60)
        assert r.returncode == 2 and f"Port {port} is in use. Try --port {port + 1}" in r.stderr and "Traceback" not in r.stderr
    finally:
        p.terminate()
        p.communicate(timeout=20)
