# Contributing

Thank you for helping. The most useful contributions are real cases where the model was wrong, and clearer docs.

- **A question:** use [Discussions](https://github.com/sparrow-decider/sparrow-decider/discussions).
- **A bug or a wrong answer:** open an [issue](https://github.com/sparrow-decider/sparrow-decider/issues/new/choose).
- **A security problem:** follow [SECURITY.md](SECURITY.md). Do not put details in a public issue.
- **A larger change:** open an issue first, so that you do not build something we cannot accept.

By taking part you agree to the [code of conduct](CODE_OF_CONDUCT.md). Contributions are accepted under the
repository's [Apache-2.0 licence](LICENSE).

## Set up and test

```bash
git clone https://github.com/sparrow-decider/sparrow-decider && cd sparrow-decider
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"                  # add ,integrations for those tests, and scikit-learn for one support desk test
pytest                                   # the C tests need a compiler called cc
tests/clean_install.sh                   # builds the wheel and tries it in an empty environment
```

## What we check

- **Runtime changes** (`python/`, `c/`): `pytest` checks that C and Python agree, and that the pico header compiles.
- **The public API:** old code must keep working. See [versions and support](docs/versioning.md).
- **Dependencies:** numpy stays the only required one.
- **Errors:** say what happened, why, and what to do next. No traceback for a user mistake.
- **Docs:** `tests/test_docs.py` runs the Python in the README and the Python guides, checks the links between
  files, and stops a few claims we cannot support from coming back.
- **Numbers:** every number in the docs needs a results file, with its conditions beside it.
- **New models:** add the JSON files from `bench/evaluate_model.sh` to `bench/results/` and run
  `python bench/aggregate.py`. Name models as in [NAMING.md](NAMING.md).

## Where things are

| Folder | What is in it |
|---|---|
| `python/sparrow_decider` | the package: models, client, server, command line, integrations |
| `examples/` | small programs that the tests run |
| `docs/` | the guides |
| `tests/` | the tests |
| `bench/` | test sets, scripts and every result file |
| `c/` | the C99 library, its tools and the ESP32-S3 examples |
| `training/` | scripts that trained and compiled the models |
| `research/` | the report on methods and findings |
| `publishing/` | release steps and the Hugging Face model pages |
| `site/` | the website and logos |

## Releases

A maintainer publishes a GitHub release with a tag that matches the version in `pyproject.toml`. The
[publish workflow](.github/workflows/publish-pypi.yml) then tests, builds and uploads to PyPI without a stored
token.

Independent project. Not affiliated with Google, AWS or the Strands team.
