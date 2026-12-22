#!/usr/bin/env python3
"""Run the code samples and compare what they print.

    python3 run_snippets.py VENV [--models DIR] [--clone DIR]

VENV has sparrow-decider installed. DIR holds the micro, tiny and small .sparrow files; without it
those three are reported as NOT RUN.
"""
import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

from snippets import S

a = argparse.ArgumentParser()
a.add_argument("venv")
a.add_argument("--models")
a.add_argument("--clone", help="a clone of the public repository, for the C samples")
a = a.parse_args()
bin_dir = Path(a.venv).resolve() / "bin"
env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
with socket.socket() as sock:       # the samples say port 8000, which may be taken here
    sock.bind(("127.0.0.1", 0))
    PORT = str(sock.getsockname()[1])


def tidy(s):
    s = re.sub(r',\s*"latency_ms": [\d.]+', "", s.strip())
    try:
        return json.loads(s)
    except ValueError:
        return s


bad = 0
for name, s in S.items():
    if "out" not in s:
        continue
    if s.get("needs") and not a.models:
        print("NOT RUN", name, "(needs --models)")
        continue
    e = {**env, "SPARROW_MODELS": str(Path(a.models).resolve())} if s.get("needs") else env
    server = None
    if s.get("serve"):
        server = subprocess.Popen([bin_dir / "sparrow-decider", "serve", "--port", PORT], env=env, stdout=subprocess.DEVNULL)
        time.sleep(3)
    src = (s.get("pre", "") + s["code"] + s.get("post", "")).replace("127.0.0.1:8000", f"127.0.0.1:{PORT}")
    cmd = [bin_dir / "python", "-c", src] if s["lang"] == "python" else ["bash", "-c", src]
    r = subprocess.run(cmd, env=e, capture_output=True, text=True)
    if server:
        server.terminate()
        server.wait()
    ok = r.returncode == 0 and tidy(r.stdout) == tidy(s["out"])
    bad += not ok
    print("ok     " if ok else "FAILED ", name, "" if ok else r.stdout + r.stderr)
# The samples in the guide, exactly as printed. [langchain] samples need that extra in VENV.
guide = (Path(__file__).resolve().parents[2] / "content/guide.md").read_text()
ran = 0
for m in re.finditer(r"^```(python|bash)\n(.*?)^```\n(?:\n```text\n(.*?)^```)?", guide, re.S | re.M):
    lang, src, want = m[1], m[2].replace("127.0.0.1:8000", f"127.0.0.1:{PORT}"), m[3]
    first = next(x for x in src.splitlines() if x.strip())
    if want is None:
        print("no output", "guide:", first)
        continue
    if "c/tools/" in src or "c/examples/" in src:
        if not a.clone:
            print("NOT RUN", "guide:", src.splitlines()[-1][:60], "(needs --clone)")
            continue
    server = None
    if f"127.0.0.1:{PORT}" in src:
        server = subprocess.Popen([bin_dir / "sparrow-decider", "serve", "--port", PORT], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
    r = subprocess.run([bin_dir / "python", "-c", src] if lang == "python" else ["bash", "-c", src], env=env, capture_output=True, text=True, cwd=a.clone)
    if server:
        server.terminate()
        server.wait()
    ok = r.returncode == 0 and tidy(r.stdout) == tidy(want)
    bad += not ok
    ran += 1
    print("ok     " if ok else "FAILED ", f"guide line {guide[:m.start()].count(chr(10)) + 1}", "" if ok else r.stdout + r.stderr)
print(ran, "guide samples run")
sys.exit(bool(bad))
