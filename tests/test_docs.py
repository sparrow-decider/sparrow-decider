"""The Python in the README and the guides runs as written, against a real local server. Links between
files open, and a few claims we cannot support stay out."""
import glob
import os
import re
import shutil
import subprocess
import sys
import threading

import pytest

from sparrow_decider import Decider
from sparrow_decider.server import make_server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def url():
    srv = make_server(Decider.load(), port=0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
    srv.server_close()


@pytest.mark.parametrize("path,want", [
    ("README.md", ["refunds 0.9782", "unsure, top answer: feature_request 0.5305", "billing | right now | None"]),
    ("docs/quickstart/python.md", ["refunds 0.9795", "unsure, top answer: feature_request 0.5305", "right now 1.7702", "True 0.3803", "escalated", "dock"]),
    ("docs/versioning.md", []),
    ("docs/quickstart/agents.md", ["weather ask_the_llm", "billing\n", "small-model"])])
def test_python_blocks(path, want, url, capsys, monkeypatch):
    monkeypatch.delenv("SPARROW_URL", raising=False)
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        blocks = re.findall(r"^```python\n(.*?)^```", f.read(), re.S | re.M)
    assert blocks
    ns = {}
    for code in blocks:
        for module in re.findall(r"^from (langchain_core|llama_index)\b", code, re.M):
            pytest.importorskip(module)
        if "integrations.strands" in code:
            pytest.importorskip("strands.decisions")
        exec(compile(code.replace("http://127.0.0.1:8000", url), path, "exec"), ns)
    out = capsys.readouterr().out
    for text in want:
        assert text in out, out
    if path == "README.md":
        assert ns["r"].value == "refunds" and ns["r"].probability == 0.9782


def _tracked(*patterns):
    return sorted(p for pattern in patterns for p in glob.glob(os.path.join(ROOT, pattern), recursive=True))


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


@pytest.mark.parametrize("path", _tracked("README.md", "NOTICE", "docs/quickstart/*.md"), ids=os.path.basename)
def test_no_claims_we_cannot_support(path):
    """No calibration error is published, no price source is on file, and Edge models must not gate actions."""
    text = _read(path)
    for claim in (r"\bcalibrated\b", r"\$\s?10\b", r"\bgating\b", r"\bfastest\b", r"unofficial community project"):
        found = re.search(claim, text, re.I)
        assert not found, f"{os.path.basename(path)} says {found.group()!r}"


def test_the_safety_line_and_the_independence_line_stay():
    for path in ("README.md", "docs/limits.md", "docs/quickstart/agents.md", "docs/quickstart/python.md"):
        assert re.search(r"commands,\s+payments\s+or\s+deletions", _read(os.path.join(ROOT, path)), re.I), path
    for path in ("README.md", "NOTICE"):
        assert "Independent project. Not affiliated with Google, AWS or the Strands team." in _read(os.path.join(ROOT, path))


HERE = "https://github.com/sparrow-decider/sparrow-decider/"


def _anchors(path):
    heads = re.findall(r"^#+ (.+)$", re.sub(r"^```.*?^```", "", _read(path), flags=re.S | re.M), re.M)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in heads}


@pytest.mark.parametrize("path", _tracked("*.md", "docs/**/*.md", "bench/README.md"), ids=lambda p: os.path.relpath(p, ROOT))
def test_links_between_files_open(path):
    text = re.sub(r"^```.*?^```", "", _read(path), flags=re.S | re.M)
    for link in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'href="([^"]+)"', text):
        for prefix in ("blob/main/", "tree/main/"):
            if link.startswith(HERE + prefix):
                link = os.path.relpath(ROOT, os.path.dirname(path)) + "/" + link[len(HERE + prefix):]
        if re.match(r"[a-z]+:", link):
            continue
        name, _, anchor = link.partition("#")
        target = os.path.normpath(os.path.join(os.path.dirname(path), name)) if name else path
        assert os.path.exists(target), f"{link} does not exist"
        if anchor and target.endswith(".md"):
            assert anchor in _anchors(target), f"{link}: no such heading"


@pytest.mark.skipif(not shutil.which("cc"), reason="needs a C compiler")
def test_the_c_guide_compiles_and_prints_what_it_shows(tmp_path):
    text = _read(os.path.join(ROOT, "docs/quickstart/c.md"))
    shell = re.findall(r"^```bash\n(.*?)^```", text, re.S | re.M)
    (tmp_path / "main.c").write_text(re.search(r"^```c\n(.*?)^```", text, re.S | re.M)[1])
    for d in ("bench", "c", "python"):
        os.symlink(os.path.join(ROOT, d), tmp_path / d)
    pack = shell[0].splitlines()[0].replace("python ", f"{sys.executable} ", 1)
    out = subprocess.run(["sh", "-ec", pack + "\n" + shell[1]], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.endswith(re.search(r"^```text\n(.*?)^```", text, re.S | re.M)[1]), out.stdout
    for line in re.findall(r"`python (c/tools/pack.py [^`]+)`", text):
        line = line.replace("MODEL", "python/sparrow_decider/models/sparrow-nano-general-v1.1.sparrow")
        subprocess.run([sys.executable, *line.split()], cwd=tmp_path, check=True, capture_output=True)


def test_licence_texts_travel_with_the_weights():
    a, b = "LICENSES/LICENSE-potion-base-8M.txt", "publishing/hf/third_party/LICENSE-potion-base-8M.txt"
    assert "Permission is hereby granted" in _read(os.path.join(ROOT, a)) and _read(os.path.join(ROOT, a)) == _read(os.path.join(ROOT, b))
    assert 'LICENSES/*.txt' in _read(os.path.join(ROOT, "pyproject.toml")) and "ABCD" in _read(os.path.join(ROOT, "NOTICE"))
