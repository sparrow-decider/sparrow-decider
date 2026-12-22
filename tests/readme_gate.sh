#!/usr/bin/env bash
# Does the README's first example work with the package a reader gets? Release gate: run it before the README is public.
#   tests/readme_gate.sh                       sparrow-decider from PyPI, as the README installs it
#   tests/readme_gate.sh dist/*.whl            a wheel before it is uploaded
#   tests/readme_gate.sh sparrow-decider==X    one version from PyPI
#   PYTHON=python3.12 tests/readme_gate.sh     with another Python
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
WHAT=${1:-sparrow-decider}
[ ! -e "$WHAT" ] || WHAT=$(cd "$(dirname "$WHAT")" && pwd)/$(basename "$WHAT")
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
unset SPARROW_URL SPARROW_MODELS SPARROW_API_KEY PYTHONPATH || true
cd "$TMP"
"${PYTHON:-python3}" -m venv env
env/bin/pip -q --disable-pip-version-check install --no-cache-dir "$WHAT"
env/bin/sparrow-decider --version
# The first Python block, and the output its last comment promises.
env/bin/python - "$ROOT/README.md" <<'PY'
import re, sys
block = re.search(r"^```python\n(.*?)^```", open(sys.argv[1], encoding="utf-8").read(), re.S | re.M)[1]
open("first.py", "w", encoding="utf-8").write(block)
open("want.txt", "w", encoding="utf-8").write(re.findall(r"print\(.*#\s*(.+)$", block, re.M)[-1].strip())
PY
if ! got=$(env/bin/python first.py 2>&1) || [ "$got" != "$(cat want.txt)" ]; then
  echo "README GATE FAILED: the first example does not work with $WHAT. Do not publish this README yet." >&2
  echo "expected: $(cat want.txt)" >&2; echo "got: $got" >&2; exit 1
fi
env/bin/sparrow-decider doctor > doctor.txt 2>&1 || { echo "README GATE FAILED: sparrow-decider doctor:" >&2; cat doctor.txt >&2; exit 1; }
echo "README gate: OK ($got)"
