# Versions and support

Sparrow Decider is in beta. The version number is `0.MINOR.PATCH`.

## What stays stable

| Part | Promise |
|---|---|
| Names in `sparrow_decider.__all__`, their arguments and result fields | A minor release may change them, after a `DeprecationWarning` in at least one earlier minor release, with a note in the changelog. A patch release will not break them |
| Commands, their flags, `ask` JSON output and exit codes | Same |
| `POST /v1/systemone` request and answer shapes | Fields may be added. Existing ones follow the rule above |
| Integrations (`sparrow_decider.integrations`) | Same intent, but a framework can force a quicker change |
| `choose(..., method="lookup", examples=...)`, `--method lookup`, `--examples`, the lookup rows of `eval`, and `sparrow_decider.lookup` | **Experimental** (new in 0.5.1). They can change or go in any release, a patch release included. Without them nothing changes |
| Anything else, including `engine`, `static`, `tokenizer` and `_names` | Internal. It can change at any time |

A security fix may break this rule. The changelog will say so.

## Models

A released model file never changes. A retrained model gets a new ID, such as `sparrow-nano-general-v1.2`
([naming](../NAMING.md)). A package release can change which model is the default, and the changelog says
so. Your cut-offs depend on the model, so pin it when that matters:

```python
from sparrow_decider import connect

d = connect("sparrow-nano-general-v1.1")
```

## Platforms

- **Python:** 3.10 or newer. We drop a version in a minor release, after the Python project stops supporting it.
- **Systems:** Linux and macOS are tested on every change. A Windows job was added with 0.3.0. Windows is
  not a supported platform until that job has a passing record.
- **Dependency:** numpy 1.22 or newer. The integrations are optional.

## Support

- Fixes go into the latest release. Older versions do not get them.
- This is a small project. Issues are read and answered as time allows, with no guaranteed response time.
- An installation failure or a security report comes first.

**Next:** [Roadmap](../ROADMAP.md)
