"""Support desk: send each customer message to the right team, and leave the unsure ones to a person.

  python desk.py --sample                    open the web page with sample messages
  python desk.py                             open the web page with your own desk (kept in ./desk-data)
  python desk.py route messages.csv          decide a file, print CSV
  python desk.py check labelled.csv          how often is it right on messages you have labelled?
  python desk.py tune labelled.csv           tune the model on them, on this computer
  python desk.py compare labelled.csv        would a plain word-count classifier do better?

Runs on this computer. No account, key or network.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import warnings

import numpy as np

from messages import DeskError, read_messages
from sparrow_decider import Decider

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "samples.csv")
BATCH = 50                                 # messages saved at a time, so the page still answers during a large import
MAX_WRONG, LEAST, MARGIN = 0.10, 20, 1.0   # at most 1 in 10 wrong, on at least 20 messages, one standard error of care
SPOT_CHECK = 10                            # 1 in 10 confident messages is also shown to a person
MIN_LABELS = 50
NO_TEAM = "No team"                          # a person's answer for a message that no team should get


# ---- decisions -------------------------------------------------------------------------------------

def pick_cutoff(top, right, max_wrong=MAX_WRONG, least=LEAST, margin=MARGIN):
    """Lowest probability at or above which the share of wrong answers stays under max_wrong, with a margin for
    chance. top and right come from messages the model was not tuned on. None if no cut-off is safe."""
    top, right = np.asarray(top, float), np.asarray(right, bool)
    if not len(top):
        return None
    order = np.argsort(-top, kind="stable")
    t, n = top[order], np.arange(1, len(top) + 1)
    wrong, z = np.cumsum(~right[order]) / n, margin
    upper = (wrong + z * z / 2 / n + z * np.sqrt(wrong * (1 - wrong) / n + z * z / 4 / n / n)) / (1 + z * z / n)
    ok = (upper <= max_wrong) & (n >= least) & np.append(t[1:] < t[:-1], True)
    return float(t[np.where(ok)[0][-1]]) if ok.any() else None


def summary(probs, y, cutoff):
    """Accuracy, share handled alone and share wrong among those. y is -1 for a message that no team should get: it does not
    count towards accuracy, and it is wrong if it is handled alone."""
    probs, y = np.asarray(probs), np.asarray(y)
    right, alone, none = probs.argmax(1) == y, probs.max(1) >= (2.0 if cutoff is None else cutoff), y < 0
    return {"messages": len(y), "right": round(float(right[~none].mean()), 4) if (~none).any() else None, "alone": round(float(alone.mean()), 4),
            "wrong_alone": round(float((~right[alone]).mean()), 4) if alone.any() else None,
            "no_team": int(none.sum()), "no_team_sent": int((none & alone).sum())}


def load_settings(path):
    try:
        with open(path, encoding="utf-8") as f:
            s = json.load(f)
    except (OSError, ValueError) as e:
        raise DeskError(f"Cannot read the settings file {path}: {e}") from None
    teams = s.get("teams")
    if not isinstance(teams, dict) or not 2 <= len(teams) <= 50 or not all(isinstance(v, str) for v in teams.values()):
        raise DeskError(f'{path}: "teams" must list 2 to 50 teams as {{"Name": "what it handles"}}.')
    if not s.get("question"):
        raise DeskError(f'{path}: "question" is missing, for example "Which team should handle this customer message?"')
    return s


class Router:
    """The question, the teams, a model and a cut-off."""

    def __init__(self, settings, folder=None, model=None):
        self.s, self.teams = settings, list(settings["teams"])
        self.q = {"type": "choice", "instructions": settings["question"], "criteria": settings["teams"]}
        self.base_path = model or settings.get("model") or "sparrow-nano-general-v1.1"
        self.folder, self.tuned = folder, None
        self.base = self._load(self.base_path)
        self.start, self.cutoff, self.ready = self.base, settings.get("cutoff"), False
        ready = settings.get("ready_model")
        if ready and not model:                 # a tuned model that comes with the settings, for exactly these teams
            m = self._load(os.path.join(HERE, ready["file"]))
            if m.cfg.get("tuned", {}).get("question") == self.q:
                self.start, self.cutoff, self.ready = m, ready["cutoff"], True
        self.model, self.start_cutoff = self.start, self.cutoff
        if folder and os.path.exists(os.path.join(folder, "tuned.json")):
            with open(os.path.join(folder, "tuned.json"), encoding="utf-8") as f:
                info = json.load(f)
            if info["question"] != self.q:
                print("note: the teams or the question changed since tuning, so the tuned model is not used. Tune again.", file=sys.stderr)
            else:
                self.tuned, self.cutoff = info, info["cutoff"]
                self.model = self._load(os.path.join(folder, info["file"]))

    @staticmethod
    def _load(path):
        try:
            return Decider.load(path)
        except (OSError, KeyError, ValueError) as e:
            raise DeskError(f"Cannot load the model {path!r}: {e}") from None

    def numbers(self, labels):
        """Team names to numbers, -1 for "No team"."""
        bad = sorted(set(labels) - set(self.teams) - {NO_TEAM})
        if bad:
            raise DeskError(f"Unknown team {bad[0]!r}. The teams in the settings are: {', '.join(self.teams)}. Use {NO_TEAM!r} if none fits.")
        return np.array([self.teams.index(t) if t in self.teams else -1 for t in labels])

    def probs(self, messages):
        return np.array([self.model.probs(m, self.q)[3] for m in messages]).reshape(-1, len(self.teams))

    def decide(self, message, urgency=False):
        p = self.probs([message])[0]
        i = int(p.argmax())
        out = {"team": self.teams[i], "probability": round(float(p[i]), 4),
               "person": bool(self.cutoff is None or p[i] < self.cutoff),
               "probabilities": {t: round(float(x), 4) for t, x in zip(self.teams, p)}, "urgency": None}
        u = self.s.get("urgency") or {}
        if urgency and u.get("levels"):         # preview: not tested, and always the untuned model
            a = self.base.score(message, u["question"], u["levels"], min_probability=0)
            out["urgency"] = a.label.split(":")[0]
        return out


def source_path(name):
    from sparrow_decider import _resolve
    return _resolve(name)


def advice(tuned_right, other_right, name):
    """What the comparison means for this desk. A difference counts when chance alone would rarely give it (McNemar, 95%)."""
    a, b = np.asarray(tuned_right, bool), np.asarray(other_right, bool)
    won, lost = int((b & ~a).sum()), int((a & ~b).sum())
    clear = won + lost > 0 and abs(won - lost) / (won + lost) ** 0.5 > 1.96
    if clear and won > lost:
        return "word counts", (f"Use a word-count classifier for this. On your messages, {name} picked the right team for {int(b.sum())} of {len(b)}, and the "
                               f"tuned Sparrow model for {int(a.sum())}. This desk cannot route with that classifier yet. Export your answers and follow "
                               "'If a word-count classifier wins' in docs/guides/support-desk.md. You can keep using this desk to review and label.")
    if clear:
        return "sparrow", f"The tuned Sparrow model did better on your messages: {int(a.sum())} of {len(a)} right, against {int(b.sum())} for {name}."
    return "similar", (f"No clear winner on your messages: {int(a.sum())} of {len(a)} right for the tuned Sparrow model, {int(b.sum())} for {name}. Either will do. "
                       "Compare again when you have more answers.")


def compare_with_word_counts(router, messages, y, held_out):
    """Two word-count classifiers on the same folds as the held-out scores. Messages marked "No team" are left out.

    They are made with scikit-learn when it is installed, as the published results were, and otherwise with the numpy
    classifier in wordcount.py, which needs nothing more. "made_with" in the result says which."""
    import tune
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        made_with = "scikit-learn"
    except ImportError:
        from wordcount import WordCounts
        made_with = "numpy (wordcount.py)"
    f, keep = tune.folds(y), np.where(y >= 0)[0]
    messages, y, f, held_out = [messages[i] for i in keep], y[keep], f[keep], held_out[keep]
    probs = {"tuned Sparrow": held_out}
    for name, how in (("word counts", {"ngram_range": (1, 2)}), ("letter groups", {"analyzer": "char_wb", "ngram_range": (2, 5)})):
        z = np.full((len(y), len(router.teams)), 1e-9)
        for k in range(tune.FOLDS):
            a, b = np.where(f != k)[0], np.where(f == k)[0]
            if not len(a) or not len(b):
                continue
            if made_with != "scikit-learn":
                m = WordCounts(letters=name == "letter groups").fit([messages[i] for i in a], y[a], len(router.teams))
                z[b] = np.maximum(m.predict_proba([messages[i] for i in b]), 1e-9)
                continue
            m = make_pipeline(TfidfVectorizer(sublinear_tf=True, **how), LogisticRegression(C=100, max_iter=2000))
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", FutureWarning)      # scikit-learn 1.10 renames C; older versions need it
                m.fit([messages[i] for i in a], y[a])
            z[np.ix_(b, m[-1].classes_)] = m.predict_proba([messages[i] for i in b])
        z = np.log(z)
        probs[name] = tune.softmax(z / tune.best_temperature(z, y))
    methods, right = {}, {}
    for name, p in probs.items():
        cut = pick_cutoff(p.max(1), p.argmax(1) == y)
        methods[name], right[name] = summary(p, y, cut), p.argmax(1) == y
    best = max(("word counts", "letter groups"), key=lambda n: right[n].sum())
    verdict, text = advice(right["tuned Sparrow"], right[best], best)
    return {"methods": methods, "verdict": verdict, "advice": text, "made_with": made_with}


def tune_desk(router, messages, labels, folder, seed=0, progress=None):
    """Tune on labelled messages and save the result in the folder, not yet in use. Returns what it measured."""
    import tune
    fits = router.numbers(labels) >= 0
    if not fits.any():
        raise DeskError("None of the labelled messages has a team.")
    if len(messages) < MIN_LABELS:
        raise DeskError(f"Tuning needs at least {MIN_LABELS} labelled messages; there are {len(messages)}. 200 or more is better.")
    try:
        tr, w, temp, held_out, y = tune.tune(router.base, router.q["instructions"], router.q["criteria"], messages,
                                              [t if ok else None for t, ok in zip(labels, fits)], seed, progress)
    except ValueError as e:
        raise DeskError(str(e)) from None
    cutoff = pick_cutoff(held_out.max(1), held_out.argmax(1) == y)
    before = np.array([router.start.probs(m, router.q)[3] for m in messages])
    counts = {t: labels.count(t) for t in router.teams}
    info = {"file": f"tuned-{time.strftime('%Y%m%d-%H%M%S')}-{len(messages)}.sparrow", "question": router.q, "cutoff": cutoff,
            "labels": len(messages), "teams_with_under_5": [t for t, n in counts.items() if n < 5],
            "held_out": summary(held_out, y, cutoff), "untuned": summary(before, y, router.start_cutoff),
            "common_team": round(max(counts.values()) / int(fits.sum()), 4), "base": router.base.name,
            "comparison": compare_with_word_counts(router, messages, y, held_out)}
    os.makedirs(folder, exist_ok=True)
    tune.save(tr, w, temp, source_path(router.base_path), os.path.join(folder, info["file"]), "support-desk-tuned",
              {"labels": len(messages), "teams": len(router.teams)})
    write_json(os.path.join(folder, "candidate.json"), info)
    return info


def use_candidate(folder):
    path = os.path.join(folder, "candidate.json")
    if not os.path.exists(path):
        raise DeskError("There is no newly tuned model to use. Tune first.")
    os.replace(path, os.path.join(folder, "tuned.json"))


def write_json(path, obj):
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(path + ".part", path)


# ---- reading and writing files ---------------------------------------------------------------------

def safe(cell):
    """Stop a spreadsheet from running a customer's text as a formula."""
    s = "" if cell is None else str(cell)
    return "'" + s if s[:1] in "=+-@\t\r" else s


EXPORT = ("id", "message", "team", "status", "suggested_team", "probability", "decided_by", "model", "received")


def to_csv(rows, columns=EXPORT):
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(columns)
    w.writerows([safe(r.get(c)) for c in columns] for r in rows)
    return f.getvalue()


# ---- the desk: messages, queue and corrections -----------------------------------------------------

class Desk:
    """Messages and answers in one SQLite file. Status: sent (no person needed), review, done (a person decided)."""

    def __init__(self, folder, settings, model=None):
        os.makedirs(folder, exist_ok=True)
        self.folder, self.settings, self.model_arg = folder, settings, model
        self.lock = threading.RLock()
        self.db = sqlite3.connect(os.path.join(folder, "desk.db"), check_same_thread=False)
        self.db.execute("pragma secure_delete=on")   # overwrite removed text, do not only unlink it
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            create table if not exists messages(id integer primary key, ref text, message text not null, suggested text,
              probability real, probabilities text, status text, reason text, team text, urgency text, model text,
              received text, answered text);
            create table if not exists options(name text primary key, value text);""")
        self.router = Router(settings, folder, model)
        self.job = {"state": "idle"}

    def close(self):
        with self.lock:   # wait for a batch that is being saved
            self.db.close()

    def option(self, name, value=None):
        with self.lock, self.db:
            if value is not None:
                self.db.execute("insert or replace into options values(?,?)", (name, json.dumps(value)))
            r = self.db.execute("select value from options where name=?", (name,)).fetchone()
            return json.loads(r[0]) if r else None

    @property
    def urgency_on(self):
        v = self.option("urgency")
        return bool((self.settings.get("urgency") or {}).get("enabled")) if v is None else v

    def _decided(self, rid, message):
        d = self.router.decide(message, self.urgency_on)
        why = "unsure" if d["person"] else "spot check" if rid % SPOT_CHECK == 0 else None
        return (d["team"], d["probability"], json.dumps(d["probabilities"]), "review" if why else "sent", why,
                None if why else d["team"], d["urgency"], self.router.model.name)

    def add(self, rows):
        """-> (added, skipped because the id is already here)."""
        added = skipped = 0
        now = time.strftime("%Y-%m-%d %H:%M")
        for i in range(0, len(rows), BATCH):   # small batches, so the page still answers during a large import
            with self.lock, self.db:
                for r in rows[i:i + BATCH]:
                    if r["ref"] and self.db.execute("select 1 from messages where ref=?", (r["ref"],)).fetchone():
                        skipped += 1
                        continue
                    rid = self.db.execute("insert into messages(ref,message,received) values(?,?,?)", (r["ref"], r["message"], now)).lastrowid
                    self.db.execute("update messages set suggested=?,probability=?,probabilities=?,status=?,reason=?,team=?,urgency=?,model=? where id=?",
                                    (*self._decided(rid, r["message"]), rid))
                    added += 1
            time.sleep(0.001)   # let a waiting page request in
        return added, skipped

    def answer(self, rid, team):
        self.router.numbers([str(team)])
        with self.lock, self.db:
            n = self.db.execute("update messages set team=?,status='done',answered=? where id=?",
                                (team, time.strftime("%Y-%m-%d %H:%M"), rid)).rowcount
        if not n:
            raise DeskError("That message is no longer here. Reload the page.")

    def reopen(self, rid):
        with self.lock, self.db:
            self.db.execute("update messages set team=null,status='review',answered=null,reason='sent back' where id=?", (rid,))

    def redecide(self):
        """Decide the waiting messages again, after a new model or setting. Sent and answered ones stay."""
        with self.lock, self.db:
            for r in self.db.execute("select id,message from messages where status='review'").fetchall():
                self.db.execute("update messages set suggested=?,probability=?,probabilities=?,status=?,reason=?,team=?,urgency=?,model=? where id=?",
                                (*self._decided(r["id"], r["message"]), r["id"]))

    def rows(self, status=None, team=None, search="", limit=100, offset=0):
        where, args = ["1=1"], []
        if status:
            where.append("status=?")
            args.append(status)
        if team:
            where.append("coalesce(team,suggested)=?")
            args.append(team)
        if search:
            where.append("(instr(lower(message),lower(?))>0 or ref=?)")
            args += [search, search]
        order = "probability asc, id" if status == "review" else "id desc"
        with self.lock:
            n = self.db.execute(f"select count(*) from messages where {' and '.join(where)}", args).fetchone()[0]
            got = self.db.execute(f"select * from messages where {' and '.join(where)} order by {order} limit ? offset ?", (*args, limit, offset)).fetchall()
        return n, [{**dict(r), "probabilities": json.loads(r["probabilities"])} for r in got]

    def labels(self):
        with self.lock:
            got = self.db.execute("select message,team from messages where status='done' order by id").fetchall()
        keep = [r for r in got if r["team"] in (*self.router.teams, NO_TEAM)]
        return [r["message"] for r in keep], [r["team"] for r in keep]

    def state(self):
        with self.lock:
            by = dict(self.db.execute("select status,count(*) from messages group by status").fetchall())
            changed = self.db.execute("select count(*) from messages where status='done' and team<>suggested").fetchone()[0]
            teams = dict(self.db.execute("select team,count(*) from messages where team is not null group by team").fetchall())
        r = self.router
        cand = os.path.join(self.folder, "candidate.json")
        candidate = None
        if os.path.exists(cand):
            with open(cand, encoding="utf-8") as f:
                candidate = json.load(f)
        return {"name": self.settings.get("name", "Support desk"), "teams": self.settings["teams"], "counts": {k: by.get(k, 0) for k in ("sent", "review", "done")},
                "changed": changed, "per_team": {t: teams.get(t, 0) for t in (*r.teams, NO_TEAM)}, "cutoff": r.cutoff, "tuned": r.tuned, "candidate": candidate,
                "ready": r.ready, "model": r.model.name, "urgency": self.urgency_on, "has_urgency": bool((self.settings.get("urgency") or {}).get("levels")),
                "job": self.job, "min_labels": MIN_LABELS, "max_wrong": MAX_WRONG, "spot_check": SPOT_CHECK, "no_team": NO_TEAM}

    def export(self):
        with self.lock:
            got = self.db.execute("select * from messages order by id").fetchall()
        return to_csv([{"id": r["ref"] or r["id"], "message": r["message"], "team": r["team"], "status": {"sent": "sent", "review": "needs review", "done": "answered"}[r["status"]],
                        "suggested_team": r["suggested"], "probability": r["probability"], "decided_by": {"sent": "model", "done": "person"}.get(r["status"]),
                        "model": r["model"], "received": r["received"]} for r in got])

    def start_tuning(self):
        messages, labels = self.labels()
        with self.lock:
            if self.job["state"] == "running":
                raise DeskError("Tuning is already running.")
            if len(messages) < MIN_LABELS:
                raise DeskError(f"Tuning needs at least {MIN_LABELS} answered messages; there are {len(messages)}. 200 or more is better.")
            self.job = {"state": "running", "step": 0, "steps": 6}

        def work():
            try:
                tune_desk(self.router, messages, labels, self.folder, progress=lambda a, b: self.job.update(step=a, steps=b))
                self.job = {"state": "idle"}
            except Exception as e:  # noqa: BLE001 - shown on the page
                self.job = {"state": "failed", "error": str(e)}
        threading.Thread(target=work, daemon=True).start()

    def use_tuned(self):
        with self.lock:
            use_candidate(self.folder)
            self.router = Router(self.settings, self.folder, self.model_arg)
            self.redecide()

    def drop_candidate(self):
        path = os.path.join(self.folder, "candidate.json")
        if os.path.exists(path):
            os.remove(path)

    def back_to_shipped(self):
        with self.lock:
            path = os.path.join(self.folder, "tuned.json")
            if os.path.exists(path):
                os.replace(path, os.path.join(self.folder, "previous.json"))
            self.router = Router(self.settings, self.folder, self.model_arg)
            self.redecide()

    def clear(self):
        with self.lock:
            with self.db:
                self.db.execute("delete from messages")
            self.db.execute("vacuum")   # also drops text left in the file by versions without secure_delete


# ---- command line ----------------------------------------------------------------------------------

def read_file(path, **kw):
    try:
        if path == "-":
            return read_messages(sys.stdin.read(), **kw)
        with open(path, encoding="utf-8-sig") as f:
            return read_messages(f.read(), path if os.path.splitext(path)[1] else "", **kw)
    except OSError as e:
        raise DeskError(f"Cannot open {path}: {e.strerror}.") from None
    except UnicodeDecodeError:
        raise DeskError(f"{path} is not UTF-8 text. In a spreadsheet, save it as 'CSV UTF-8'.") from None


def percent(x):
    return "none" if x is None else f"{100 * x:.0f}%"


def show_tuning(info):
    b, a = info["untuned"], info["held_out"]
    print(f"\nTuned on {info['labels']} messages. Scores are for messages each trial model had not seen:")
    print(f"{'':22}{'right team':>12}{'handled alone':>16}{'wrong of those':>16}")
    print(f"{'starting model':22}{percent(b['right']):>12}{percent(b['alone']):>16}{percent(b['wrong_alone']):>16}")
    print(f"{'after tuning':22}{percent(a['right']):>12}{percent(a['alone']):>16}{percent(a['wrong_alone']):>16}")
    print(f"{'always the top team':22}{percent(info['common_team']):>12}")
    print(f"cut-off: {info['cutoff']:.2f}" if info["cutoff"] is not None else "cut-off: none is safe yet, so every message goes to a person. Label more messages.")
    if info["comparison"] and info["comparison"]["verdict"] == "word counts":
        print("\n" + info["comparison"]["advice"])
    if info["teams_with_under_5"]:
        print("under 5 examples, so expect mistakes: " + ", ".join(info["teams_with_under_5"]))


def show_comparison(c):
    print(f"{'':22}{'right team':>12}{'handled alone':>16}{'wrong of those':>16}")
    for name, v in c["methods"].items():
        print(f"{name:22}{percent(v['right']):>12}{percent(v['alone']):>16}{percent(v['wrong_alone']):>16}")
    print("\n" + c["advice"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", choices=["serve", "route", "check", "tune", "compare"], default="serve")
    ap.add_argument("file", nargs="?", help="CSV, JSON or text file; - reads standard input")
    ap.add_argument("--sample", action="store_true", help="a throwaway desk with sample messages")
    ap.add_argument("--data", default="desk-data", help="folder for this desk (default: ./desk-data)")
    ap.add_argument("--settings", help="teams and question (default: desk.json in the data folder, else the one beside this file)")
    ap.add_argument("--model", help="a model name or .sparrow file to start from")
    ap.add_argument("--use-anyway", action="store_true", help="tune: use the result even if the starting model did better")
    ap.add_argument("--column", help="name of the column with the message")
    ap.add_argument("--json", action="store_true", help="print JSON instead of CSV or a table")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    try:
        own = os.path.join(a.data, "desk.json")
        settings = load_settings(a.settings or (own if os.path.exists(own) and not a.sample else os.path.join(HERE, "desk.json")))
        if a.command == "serve":
            import app
            app.stop_on_signals()   # before any message is saved, so the sample desk is removed however it is closed
            folder = tempfile.mkdtemp(prefix="support-desk-") if a.sample else a.data
            try:
                desk = Desk(folder, settings, a.model)
                if a.sample:
                    desk.add(read_file(SAMPLES))
                return app.serve(desk, a.port, not a.no_browser, a.sample)
            finally:
                if a.sample:
                    shutil.rmtree(folder, ignore_errors=True)
        if not a.file:
            raise DeskError(f"Name a file, for example: python desk.py {a.command} messages.csv")
        rows = read_file(a.file, column=a.column, labelled=a.command != "route")
        router = Router(settings, a.data if os.path.isdir(a.data) else None, a.model)
        if a.command == "route":
            on = bool((settings.get("urgency") or {}).get("enabled"))
            out = [{"id": r["ref"] or i + 1, "message": r["message"], **router.decide(r["message"], on)} for i, r in enumerate(rows)]
            if a.json:
                print(json.dumps(out, indent=1, ensure_ascii=False))
            else:
                cols = ("id", "message", "team", "probability", "person") + (("urgency",) if on else ())
                sys.stdout.write(to_csv(out, cols))
            return 0
        messages, labels = [r["message"] for r in rows], [r["team"] for r in rows]
        y = router.numbers(labels)
        if a.command == "compare":
            import tune
            if len(messages) < MIN_LABELS:
                raise DeskError(f"compare needs at least {MIN_LABELS} labelled messages; there are {len(messages)}.")
            try:
                held, y = tune.tune(router.base, router.q["instructions"], router.q["criteria"], messages,
                                    [None if i < 0 else t for t, i in zip(labels, y)])[3:]
            except ValueError as e:
                raise DeskError(str(e)) from None
            res = compare_with_word_counts(router, messages, y, held)
            if a.json:
                print(json.dumps(res, indent=1))
            else:
                show_comparison(res)
                print(f"\nScored on {len(messages)} messages, each by a model that had not seen it. "
                      f"The word-count classifiers were made with {res['made_with']}.")
            return 0
        if a.command == "check":
            res = summary(router.probs(messages), y, router.cutoff)
            res.update(cutoff=router.cutoff, model=router.model.name)
            print(json.dumps(res, indent=1) if a.json else
                  f"{res['messages']} messages, model {res['model']}\nright team: {percent(res['right'])}\nhandled alone: {percent(res['alone'])}\n"
                  f"wrong among those: {percent(res['wrong_alone'])}\n"
                  + (f"no team fits: {res['no_team']}, of which {res['no_team_sent']} were sent to a team\n" if res["no_team"] else "") + "\nDo not check on messages the model was tuned on: the result would look too good.")
            return 0
        bar = None if a.json else lambda k, n: print(f"\rtuning: step {k} of {n}", end="", file=sys.stderr, flush=True)
        info = tune_desk(router, messages, labels, a.data, progress=bar)
        better = a.use_anyway or info["held_out"]["right"] > info["untuned"]["right"]
        if better:
            use_candidate(a.data)
        if a.json:
            print(json.dumps(info, indent=1, ensure_ascii=False))
        else:
            show_tuning(info)
            print(f"saved in {a.data}. `python desk.py` and `python desk.py route` now use it." if better else
                  "NOT in use: the starting model did as well or better on these messages. Add labels, or repeat with --use-anyway.")
        return 0
    except DeskError as e:
        print(f"desk: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
