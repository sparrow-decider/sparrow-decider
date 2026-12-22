#!/usr/bin/env bash
# Build the wheel, install it into an empty environment and do what a new user does, outside the repo.
#   tests/clean_install.sh [python]        needs pip access for numpy and setuptools
set -euo pipefail
PY=${1:-python3}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d)
trap 'kill "${SRV:-}" 2>/dev/null || true; rm -rf "$TMP"' EXIT
unset SPARROW_URL SPARROW_MODELS SPARROW_API_KEY PYTHONPATH || true

"$PY" -m venv "$TMP/build" && "$TMP/build/bin/pip" -q --disable-pip-version-check install build
"$TMP/build/bin/python" -m build -q --outdir "$TMP/dist" "$ROOT"          # sdist, then the wheel from the sdist
"$PY" -m venv "$TMP/env" && "$TMP/env/bin/pip" -q --disable-pip-version-check install "$TMP"/dist/*.whl
BIN="$TMP/env/bin"
cd "$TMP"

echo "== installed"
"$BIN/pip" --disable-pip-version-check list | tail -n +3
"$BIN/pip" --disable-pip-version-check list --format=freeze | grep -viE '^(numpy|sparrow-decider|pip|setuptools)=' && { echo "unexpected dependency"; exit 1; }
"$BIN/python" - <<'PY'
import os, sparrow_decider
root = os.path.dirname(sparrow_decider.__file__)
assert "site-packages" in root and os.path.exists(os.path.join(root, "py.typed"))
size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(root) for f in fs if not f.endswith(".pyc"))
print(f"package size {size / 1e6:.1f} MB, version {sparrow_decider.__version__}")
PY

"$BIN/python" - <<'PY'
from importlib.metadata import files
text = "".join(f.read_text() for f in files("sparrow-decider") if "licenses/" in str(f))
assert "Permission is hereby granted" in text and "Apache License" in text and "ABCD" in text, "a licence text is missing"
PY

echo "== command line"
"$BIN/sparrow-decider" --version
"$BIN/sparrow-decider" doctor
"$BIN/sparrow-decider" demo
"$BIN/python" -m sparrow_decider models
for cmd in models demo doctor --help; do
    "$BIN/sparrow-decider" $cmd 2>"$TMP/err" | head -1 >/dev/null || true
    [ ! -s "$TMP/err" ] || { echo "$cmd | head wrote to stderr:"; cat "$TMP/err"; exit 1; }
done
{ "$BIN/sparrow-decider" mcp 2>&1 </dev/null || true; } | grep "sparrow-decider\[mcp\]"     # a hint, not a traceback

echo "== examples, local and remote"
cp "$ROOT"/examples/{quickstart,remote,openai_router}.py .
"$BIN/python" quickstart.py
"$BIN/python" openai_router.py
"$BIN/sparrow-decider" serve --port 0 2>serve.log &
SRV=$!
for _ in $(seq 100); do grep -q http serve.log && break; sleep 0.1; done
"$BIN/python" remote.py "$(grep -oE 'http://[0-9.:]+' serve.log | head -1)"
echo "clean install: OK"
