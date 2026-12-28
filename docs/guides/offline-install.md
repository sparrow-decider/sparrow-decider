# Offline install

For a machine with no network, or one that may only install from files you have checked. The package needs
numpy and nothing else, and its two default models are inside the wheel. There is no model download: nothing is
fetched when the package is installed, imported or first used, and the package never opens a network connection
unless you give it a server URL.

## 1. On a machine with network: fetch the files

```bash
mkdir wheels
pip download -d wheels sparrow-decider==0.5.1
```

This gives two files: the sparrow-decider wheel (about 3.4 MB, pure Python) and a numpy wheel for the machine
you ran it on. If the target machine differs (another Python version, CPU or operating system), ask for its
files instead:

```bash
pip download -d wheels sparrow-decider==0.5.1 --only-binary=:all: \
    --python-version 3.12 --platform manylinux2014_x86_64 --implementation cp
```

Use `manylinux2014_aarch64` for 64-bit ARM Linux. This form can fetch an older numpy than the newest one,
because the newest numpy wheels carry a newer platform tag than `manylinux2014`; the lock file in step 2 takes
whichever version is in the folder. Take the wheels, not the source archive: building from the
source archive needs setuptools, which an offline machine will not have.

## 2. Write the hashes

```bash
cd wheels
printf 'sparrow-decider==0.5.1 --hash=sha256:%s\n' "$(sha256sum sparrow_decider-0.5.1-py3-none-any.whl | cut -d' ' -f1)" > requirements.lock
printf 'numpy==%s --hash=sha256:%s\n' "$(ls numpy-*.whl | cut -d- -f2)" "$(sha256sum numpy-*.whl | cut -d' ' -f1)" >> requirements.lock
cat requirements.lock
```

On macOS use `shasum -a 256` in place of `sha256sum`. Compare the sparrow-decider hash with the one on
<https://pypi.org/project/sparrow-decider/#files> ("view details" beside the file) before you trust it.

## 3. On the offline machine: install from the folder only

Copy the `wheels` folder across, then:

```bash
pip install --no-index --find-links wheels --require-hashes -r wheels/requirements.lock
```

`--no-index` stops pip from asking PyPI at all. `--require-hashes` refuses any file whose hash is not in the
list, and refuses a requirement with no hash.

## 4. Check it, still offline

```bash
sparrow-decider doctor        # the install and the two models inside it
sparrow-decider demo          # three example decisions
sparrow-decider bench         # a time on this machine and 300 of 600 test requests right
```

All three run with no network.

## The larger models

`micro-general`, `tiny-general` and `small-general` are not in the wheel. They are single files on
<https://huggingface.co/sparrow-decider>. Fetch the `.sparrow` file on the machine with network (7.6 MB for
`micro-general`), copy it across, and add it:

```bash
# with network
curl -LO https://huggingface.co/sparrow-decider/sparrow-micro-general/resolve/main/sparrow-micro-general-v1.1.sparrow
# offline
sparrow-decider models --add sparrow-micro-general-v1.1.sparrow
```

`--add` checks the file and copies it to `~/.cache/sparrow-decider`, or to the first folder in `$SPARROW_MODELS`.
After that `--model micro-general` and `connect("micro-general")` find it. The package does not fetch a model
by itself, with or without a network.

## An internal mirror

Upload the same two wheels to your mirror and install with `--index-url` pointing at it. Keep
`--require-hashes -r requirements.lock`, so that a file changed on the mirror is refused.

## What was checked, and what was not

- Steps 1 to 4 were run with the 0.5.0 files from PyPI: fetched in one
  `python:3.12-slim` container, then installed in a second one started with `--network none`. The install
  succeeded, `doctor`, `demo` and `bench` ran, and a lock file with a wrong hash was refused.
- The `--platform` form of `pip download` was not run.
- The optional extras (`[mcp]`, `[langchain]` and the others) pull many more packages. `pip download` fetches them
  the same way, but the two-line lock file above does not cover them: use `pip-compile --generate-hashes` or
  `uv pip compile --generate-hashes` for those.
- There is no SBOM file in the release. The dependency list is one line: numpy.
- Windows was not tried.
