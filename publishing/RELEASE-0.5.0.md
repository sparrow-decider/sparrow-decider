# Release 0.5.0, step by step

Do the steps in order and stop at the first one that fails. Steps 4, 5 and 7 cannot be fully undone. Run everything
from a clean checkout of branch `release-0.5.0`. Set these first:

```bash
export GH=sparrow-decider/sparrow-decider
export SPARROW_LAB=...      # folder that holds release-assets/ and release-assets-v0.2.0/
export AWS_PROFILE=...  SITE_BACKUP=...   # for step 8
export W=$(mktemp -d)
export RC=v0.5.0-rc1          # a test branch name that is not on GitHub yet
```

If the release day is not 24 December 2026, change the date in `CHANGELOG.md`, `CITATION.cff` and
`tests/test_corrections.py` first, and commit.

## 1. Check the tree

```bash
git status --short && git fetch origin          # git status prints nothing
git log --oneline -1 origin/main                # 45672c2 Sparrow Decider 0.3.0
python3.12 -m venv $W/dev && $W/dev/bin/pip install -q -e ".[dev,integrations]" scikit-learn twine
$W/dev/bin/pip install -q mypy                  # for the type test
$W/dev/bin/python -m pytest -q                  # no failures, no skips
tests/clean_install.sh python3.12
$W/dev/bin/python -m build --outdir $W/dist && $W/dev/bin/twine check --strict $W/dist/*
```

If the support desk or its sample model changed since the last check, follow "Change the support desk text" in
`site/www/_build/README.md`.

## 2. Make one public commit

It carries the GitHub noreply address, so it adds no personal email. Only this commit is pushed. Push no other branch, and never use
`git push --all`.

```bash
export GIT_AUTHOR_EMAIL=25385071+Vivek0712@users.noreply.github.com GIT_COMMITTER_EMAIL=25385071+Vivek0712@users.noreply.github.com
export NEW=$(git commit-tree 'HEAD^{tree}' -p origin/main -m "Sparrow Decider 0.5.0" \
  -m "bench, eval and tune commands, tiny and small marked experimental, checked model files, IPv6 for serve, and corrections. See CHANGELOG.md." \
  -m "Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>")
git diff --stat HEAD $NEW                       # nothing printed: same files
git rev-list --count origin/main..$NEW          # 1
git show -s --format='%an <%ae> / %cn <%ce>' $NEW   # the noreply address, twice
unset GIT_AUTHOR_EMAIL GIT_COMMITTER_EMAIL
```

## 3. Push to a test branch and run CI

`main` keeps the old README until PyPI has 0.5.0, because the new README's `sparrow-decider bench` does not exist in 0.3.0.

```bash
git push origin ${NEW}:refs/heads/$RC
sleep 15; gh run watch -R $GH --exit-status $(gh run list -R $GH -w ci.yml -b $RC -L1 --json databaseId -q '.[0].databaseId')
```

The Windows job may fail without failing the run. Read its log and note the result.

## 4. TestPyPI

An upload of 0.5.0 to TestPyPI cannot be replaced.

```bash
gh workflow run publish-pypi.yml -R $GH --ref $RC -f target=testpypi
sleep 15; gh run watch -R $GH --exit-status $(gh run list -R $GH -w publish-pypi.yml -L1 --json databaseId -q '.[0].databaseId')
python3.12 -m venv $W/tp && $W/tp/bin/pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ sparrow-decider==0.5.0
(cd $W && tp/bin/sparrow-decider doctor && tp/bin/sparrow-decider demo)
```

Open https://test.pypi.org/project/sparrow-decider/0.5.0/ and read the page. It cannot be edited after step 5. Links to new
files on `main` open only after step 6.

## 5. Publish the package

The release puts the tag `v0.5.0` on the public commit, which is on the test branch and not yet on `main`. Publishing it
starts the upload. A reviewer has to approve the `pypi` environment. Look at the draft before the second block.

```bash
gh release download v0.3.0 -R $GH -D $W/assets && (cd $W/assets && shasum -a 256 -c SHA256SUMS)     # the model files do not change
gh release create v0.5.0 -R $GH --draft --target $NEW --title "Sparrow Decider 0.5.0" --notes-file publishing/notes-0.5.0.md $W/assets/*
```

```bash
gh release edit v0.5.0 -R $GH --draft=false --latest
git ls-remote origin refs/tags/v0.5.0; echo $NEW          # the same commit
sleep 15; gh run watch -R $GH --exit-status $(gh run list -R $GH -w publish-pypi.yml -L1 --json databaseId -q '.[0].databaseId')
```

The last job, `readme-gate`, installs 0.5.0 from PyPI and runs the README's first example. Go straight on to step 6: until
then, some links on the PyPI page and in the release notes point to files that are not on `main`.

## 6. Move main

```bash
PYTHON=python3.12 tests/readme_gate.sh                    # from PyPI. It must say OK before the next line
git push origin ${NEW}:refs/heads/main                    # a fast-forward; never force
python3.12 -m venv $W/live && $W/live/bin/pip install --no-cache-dir sparrow-decider==0.5.0
(cd $W && live/bin/sparrow-decider --version && live/bin/sparrow-decider demo && live/bin/sparrow-decider bench)
```

**Not part of the release:** private vulnerability reporting is off. `SECURITY.md` is correct
either way. To turn it on, at any time:

```bash
gh api -X PUT repos/$GH/private-vulnerability-reporting
```

## 7. Model pages on Hugging Face

The model files do not change. Only the pages do: tiny and small are marked experimental, the timed message is
12 words, and the citation says 0.5.0. Log in with `hf auth login` first.

```bash
$W/dev/bin/pip install -q "huggingface_hub>=1.0"
$W/dev/bin/python publishing/hf/upload.py --dry-run
$W/dev/bin/python publishing/hf/upload.py --no-tag --no-collection
```

The collection keeps its old description and notes. Edit them by hand from `COLLECTION_DESC` and `note` in `upload.py`.

## 8. Website

Do this only if `site/` in the release commit is the site you mean to publish, and its pages were built for 0.5.0
(`released_version` in `site/www/_build/sync_facts.py`). Do it after step 6, because the pages say the version is on PyPI
and link to files on `main`. If the site is released on its own, skip steps 8 and 9.

```bash
python3 site/www/_build/build.py --final && git status --short     # git status prints nothing
python3 site/www/_build/check.py --external                        # every GitHub link now opens
$W/live/bin/pip install -q "sparrow-decider[langchain]==0.5.0"
mkdir $W/models && cp $SPARROW_LAB/release-assets/sparrow-{micro,tiny,small}-*.sparrow $W/models/
git clone -q https://github.com/$GH $W/clone
python3 site/www/_build/run_snippets.py $W/live --models $W/models --clone $W/clone
res() { aws cloudformation describe-stack-resources --region us-east-1 --stack-name SparrowDeciderSite --query "StackResources[?ResourceType=='$1'].PhysicalResourceId | [0]" --output text; }
export BUCKET=$(res AWS::S3::Bucket) DIST=$(res AWS::CloudFront::Distribution); echo $BUCKET $DIST
aws s3 sync s3://$BUCKET $SITE_BACKUP            # keep the old site for a rollback
git archive $NEW site/www | tar x -C $W          # the committed files, nothing else
rm -rf $W/site/www/_build $W/site/www/assets/demo/_build
aws s3 cp $W/site/www s3://$BUCKET --recursive
aws s3 sync $W/site/www s3://$BUCKET --delete --size-only     # only removes files that are gone
aws cloudfront wait invalidation-completed --distribution-id $DIST --id $(aws cloudfront create-invalidation --distribution-id $DIST --paths "/*" --query Invalidation.Id --output text)
```

Only files change, so there is no `cdk deploy`.

## 9. Check what visitors see

```bash
export BASE=https://sparrowdecider.com           # every live file is the same, byte for byte, as in the commit
(cd $W/site/www && find . -type f | sed 's|^\./||' | while read -r f; do
  curl -sf "$BASE/${f%index.html}" | cmp -s - "$f" && echo same || echo "DIFFERENT $f"; done) | sort | uniq -c
curl -s https://pypi.org/pypi/sparrow-decider/json | python3 -c "import json,sys; print(json.load(sys.stdin)['info']['version'])"
(cd $W/clone/examples/support-desk && $W/live/bin/python desk.py route samples.csv | head -3)
git ls-remote --heads origin 'v0.5.0-rc*' | sed 's|.*refs/heads/||' | xargs git push origin --delete   # the test branches
```

The first command must print one line, `same`, and no `DIFFERENT`. Then by hand: the README on GitHub and PyPI, one Hugging Face page, and the demo on a phone.

## Roll back

| Problem | What to do |
|---|---|
| CI or TestPyPI fails in step 3 or 4 | `main` and PyPI are unchanged. Fix, commit, and start again at step 1 with a new `RC` name. If 0.5.0 is already on TestPyPI, a new upload of it is skipped, so test the wheel from the run instead |
| A fault in the draft release | `gh release delete v0.5.0 -R $GH --yes`. A draft has no tag and starts nothing |
| The upload fails, or nobody approves it | PyPI and `main` are unchanged. `gh release delete v0.5.0 -R $GH --yes --cleanup-tag`, fix, start again at step 1 |
| The gate fails after the upload, or the package is bad | Do not move `main`. If PyPI is only slow, run the failed job again. A version number cannot be used twice: yank 0.5.0 at https://pypi.org/manage/project/sparrow-decider/releases/ so that new installs get 0.3.0, mark the release as a pre-release, fix, and release 0.5.1 |
| A bad package, found after step 6 | Yank as above. `git revert --no-edit $NEW` on a checkout of `main` and push, because the README's `bench` line fails with 0.3.0. Release 0.5.1 |
| A bad model page | `git show v0.3.0:publishing/hf/NAME/README.md > $W/README.md`, then `hf upload sparrow-decider/NAME $W/README.md README.md` |
| A bad site | `aws s3 cp $SITE_BACKUP s3://$BUCKET --recursive`, `aws s3 sync $SITE_BACKUP s3://$BUCKET --delete --size-only`, then `aws cloudfront create-invalidation --distribution-id $DIST --paths "/*"` |
| Something private was pushed | Treat it as public. Replace any key at once. Deleting a commit does not remove copies |
