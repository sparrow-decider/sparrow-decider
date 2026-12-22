# Building the site

Python 3.10 or newer. The build itself uses only the standard library.

    python3 build.py            # draft: DRAFT bar and noindex
    python3 build.py --final    # for release, after approval
    python3 check.py            # links, anchors, old URLs, numbers, wording, page weight
    python3 check.py --external # also checks outside links
    python3.10 og.py LAUNCH_DIR # all og-*.png; add --final for no DRAFT stamp; needs playwright
    python3.10 shots.py         # screenshots in ../_shots; needs playwright
    python3 run_snippets.py VENV --models DIR   # runs the code samples

- Copy is in `pages.py`, `../../content/guide.md` and `../../content/faq.md`.
- Numbers are in `../../facts.json`. Pages take them from there.
- `sync_facts.py` copies approved results into facts.json.
- `run_snippets.py VENV --models DIR --clone DIR` runs every sample on the pages and in the guide. Use a new venv with the released version, and a clone of the public repository for the C samples. Run it before every release of the site.
- `assets/facts.json` holds only what a page prints. `check.py` also reads every other uploaded text file for banned words.
- The results strip on the home page is `../../strip.json`, one cell a line. Two or three cells fit.
- Code samples are in `snippets.py`. After a release, set `released_version` in facts.json, run the samples
  again and rebuild.
- Draw the og-*.png files with `--final` before a release.
- Do not edit the generated HTML. This folder is left out of the deployment.

## Change the support desk text

Everything the use-cases page says about the desk is in `site/content/support-desk.json`. Set `example` to `null` to
hide the example answer. `ready` is what we say about the ready-made model. When the desk or its sample model changes:

1. Run the example message through `python desk.py route - --json` in `examples/support-desk` and copy the answer.
2. If the measured results changed, update the `desk.*` facts in `site/facts.json` and the table. Always show the
   word-count figure beside the Sparrow figure.
3. The same figures are in `CHANGELOG.md`, `README.md`, `docs/guides/compare-jev.md`, `docs/guides/support-desk.md`
   and `publishing/notes-0.3.0.md`.
4. Run `build.py --final` and `check.py`.
