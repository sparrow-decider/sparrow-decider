# Changelog

What may change between versions is in [docs/versioning.md](docs/versioning.md).

## 0.5.1 (2026-12-28)

Fixes for faults that independent testers found in 0.5.0. Models are unchanged. Nothing is removed or renamed,
no default answer changes, and code written for 0.5.0 runs unchanged. A few fixes needed something new to switch
on: two flags on `eval` and `tune`, one flag and one route on `serve`. Each is listed under **Fixed** with the
fault it answers. A second group of testers asked for more than fixes, and that is under **Added**: one new
command, and one experimental method that is off unless you ask for it. A third group, and a check on public
rows, changed how that method is offered: labelled rows as examples in `sort`, and a cut-off of its own. Three
final testers found that a tuned model marks off-topic text as sure: that is now a printed warning, a count you
can run on your own rows, and plainer words in the docs.

**Added, after three final blind testers: off-topic text and tuned models**
- **A warning: a tuned model is MORE sure on text unlike its training rows, not less.** Every row it learned from
  had an answer, so it gives one to text that fits none, and its unsure mark is not a reliable "none of these".
  One tester saw 14 of 20 made-up off-topic messages come back sure from a tuned model (3 at 0.90 or more),
  against 4 of 20 for the model as shipped; another saw a tuned model wrong at 0.98 on a request that fitted no
  tool. Our own check, on one made-up set (5 answers, 60 rows to tune on, 20 off-topic messages, 3 tunings):
  18 to 20 of the 20 came back sure after tuning and 3 before; at a cut-off of 0.90, 4 to 8 still did, and at
  0.99, 0 to 2. The experimental lookup with the same rows as examples marked none of them as sure at its 0.90
  cut-off. `tune` prints the warning in every report (and as `warning` in `--json`), and `eval` prints it for a
  tuned model. No default answer and no default cut-off has changed: a higher cut-off for a tuned model, or the
  lookup in front of it, is advice with these numbers behind it. In an independent check on another made-up set
  the lookup marked 9 of 20 off-topic messages as sure, so check either on your own rows with `--off-topic`.
  [Limits](docs/limits.md#text-that-fits-no-answer-and-tuned-models).
- `tune` and `eval` take `--off-topic FILE.csv`: a CSV file with a `text` column whose rows fit no answer. The
  report then counts how many of them come back sure at each cut-off (the default, 0.5, 0.7, 0.9, 0.95 and
  0.99): before and after tuning in `tune`, and for the model, the lookup and the lookup with examples in
  `eval`. In Python, `tune_rows(..., off_topic=[texts])` and `evaluate(..., off_topic=[texts])`; the counts are
  under `off_topic`. Without the option, the reports hold what they held before, apart from the warning.
- `eval` and `tune` explain what to do with a label that is not one of the answers. A tester's `handover` label
  was refused with nowhere to go. The message now says that rows which should get no answer go in a file of
  their own, passed with `--off-topic`.
- The docs no longer say that unsure "is your none of these". They say that it is the nearest thing to one, that
  it is not reliable, and what was measured: in the README, the guide, the limits, `sort --help` and the note
  that `eval` and `sort` print for a catch-all answer.
- The README and the home page told a reader of `sort` to "expect many rows marked unsure". A tester got the
  opposite: 49 of 60 rows marked sure, 9 of them wrong. They now say that the share marked unsure varies widely
  with the task, that a row marked sure can be wrong, and to run `eval` on a few labelled rows first.
- The agents quickstart and the LangGraph guide say that the model's default cut-off is too low for picking a
  tool: about 0.49 for 7 tools, where a tester's made-up requests gave 11 wrong tool calls in 55. A cut-off of
  0.70 gave 2 wrong in 41, and the lookup with examples at 0.90 gave none in 35; both handed more requests on.

**Added, after six more blind testers used the release candidate**
- `sparrow-decider sort FILE.csv --options answers.txt --out sorted.csv` sorts rows that have no label. It writes
  the same file, rows in the same order and every column kept, with three columns added: `answer`, `probability`
  and `unsure` (`yes` when the probability is below the cut-off, so that a person looks at the row). It prints
  how many rows it answered and how many it left for a person. It takes the answers and the column flags as
  `eval` does, `--cutoff`, and `--model NAME` for a model saved by `tune`, which carries its question and
  answers. An `--out` file that is there already is kept unless `--overwrite` is given. A tester had to write
  Python to get from "tuned model saved" to a sorted file; `tune` now prints the `sort` command to run next.
- `ask` takes the flag names of `eval` and `tune`: `--question` is the same flag as `--choice`, and
  `--options FILE` reads the answers from a file. `eval`, `tune` and `sort` take `--choice` as another name for
  `--question`. Two testers lost a command to the difference.
- A flag that a command does not have is answered with the nearest flag it does have, and with the command the
  flag belongs to when there is one: `eval rows.csv --chioce x` says "Did you mean --choice?", and
  `tune ... --cutoff 0.5` says that `--cutoff` is a flag of `eval` and `sort`.
- **Experimental: a lookup in the model file's own embedding table.** `sparrow-decider eval` prints it beside the
  model: the answer whose description is nearest to the message in the table that the nano and micro files
  already hold, with no training, no download and no new dependency. From 40 labelled rows on, `eval` also prints
  the same lookup with the other rows as examples (no training step), and one table with every arm on the
  held-apart rows: right answers, labels used and size. `choose(..., method="lookup")`, with optional
  `examples={answer: [texts]}`, `ask --method lookup` and `sort --method lookup --examples labelled.csv` use it.
  It gives a `UserWarning` once and may change in any release. Measured on the 600 benchmark requests with
  `nano-general`: 365 right where the model as shipped is right on 300, and 115 of 118 right at 0.90 or more;
  with 2, 5 and 10 examples for each answer, a mean of 64.9%, 68.1% and 71.2% over ten draws. On the 80 made-up
  rows of the package's tests it is behind the model, 64 to 74. It does not read the question, and it can be
  wrong with a high probability. [Limits](docs/limits.md#the-experimental-lookup).
  **Without `method`, nothing changes:** `choose()` gives the same answers as in 0.5.0, and `bench` is untouched.
- `eval` ends by naming the arm with the most right answers on the held-apart rows and the smallest arm within 2
  points of it, and says how far to trust that: it is a prompt to look, not a guarantee. In the experiment
  behind it, picking the arm with the best held-apart score did not beat simply tuning the default model on 13
  of 14 small sets.
- If you have installed `model2vec` yourself and its `minishlab/potion-base-8M` table (about 30 MB) is already on
  the computer, `eval` adds a lookup in that table as two more rows, labelled as someone else's embeddings.
  `eval` fetches nothing and installs nothing; with the package there and the table missing it prints the command
  that fetches it.
- Smaller points the testers raised: the Python guide and the site guide no longer call `serve` "for development"
  while `serve --help` points to the service guide, and the Python guide says why the route is called
  `/v1/systemone`; `serve --help` and `tune --help` name `$SPARROW_MODELS` and say whose `~/.cache` holds the
  models; `tune` says that the saved model learned from the rows that were not held apart; `ask --help` says
  which number the cut-off reads (`probabilities`, not `confidence`); `doctor` says what the `fast` extra is; the
  guide says that a new answer means tuning again.

**Added, after three more blind testers and a check of the examples path on public rows**
- `sparrow-decider sort FILE.csv --examples LABELLED.csv --out sorted.csv`: labelled rows used as examples, with
  no training step and no model file. `--examples` selects the experimental lookup by itself, and with no `-o`
  and no `--options` the answers are the labels of that file. The summary says how many examples each answer
  got, which cut-off was applied and how it was set, and whether your row count is on the side where tuning was
  ahead.
- **The lookup has its own cut-off: 0.90.** With `method="lookup"`, `ask --method lookup`, `sort --method lookup`
  and `sort --examples`, an answer counts as sure at 0.90 or above unless you pass a cut-off. The release
  candidate used the model's default cut-off there, and a tester found 10 of 35 "sure" rows wrong. Measured on
  two tasks from one public set (Amazon MASSIVE, 60 and 18 answers, 2 to 25 examples for each answer, 40 runs):
  with the model's default cut-off the rows the lookup answered were right 75 to 83% of the time; at 0.90 they
  were right 92 to 98% of the time in every run, and on average that was 15 to 24% of rows with 60 answers and
  32 to 42% with 18. In an independent check on the 600 benchmark requests one draw of 20 gave 89.4%. 0.90 does
  not mean 90% on your rows. `sort` prints a warning for a lower cut-off. The model's own
  default cut-off is unchanged.
- `sort --cutoff from-examples` sets the cut-off from the examples by leaving each one out, and prints how it was
  set. It is an opt-in helper: it needs 10 or more examples for every answer and otherwise says why and uses
  0.90. In our runs the share right on new rows was 0 to 2 points under its 95% target on average and as low as
  91.6% in one run of ten. When the cut-off it sets is under 0.90, `sort` prints the same warning as for a low
  cut-off typed by hand: in an independent check on the 600 benchmark requests it was under 0.90 in 20 of 20
  draws and the share right on new rows was under 90% in 5 of them (lowest 85.7%).
- What the same check found about accuracy, now in the docs with the losses: with 2 to 5 example rows per answer
  the lookup in the bundled file was level with tuning the bundled model (within 1 point); from 10 rows per
  answer tuning was ahead by 1.5 points, and by 2.5 to 3.5 at 25. `eval` and `sort` say which side your rows
  are on. [Limits](docs/limits.md#the-experimental-lookup).
- `eval` with fewer than 40 labelled rows gives a reduced report and says what is left out and why: the
  word-count classifier and the table of arms need rows held apart, and a quarter of so few rows is too few. In
  their place each row is scored by the lookup with the other rows as examples (leave-one-out), and the report
  prints the `sort --examples` command for the file.
- `eval EXAMPLES.csv --test TEST.csv` and `tune EXAMPLES.csv --test TEST.csv --out NAME` take your own split: the
  methods learn from every row of the first file and are scored on the rows of the second, and nothing is held
  apart. A tester had to write about 90 lines of Python to compare methods on a split of their own, and two
  asked for a way to tune on every row. Both commands say how many test rows are also among the rows learned from.
- `eval` and `sort` print a note when an answer reads like a catch-all ("other", "escalate", "none of these").
  A tester added a described "escalate" answer and results got worse. The docs now say what to do instead: leave
  it out and use the cut-off. Unsure is the nearest thing to a "none of these", and not a reliable one (above).

**Fixed, from the third QA pass**
- The HTTP server ignored `"method": "lookup"` in a request and returned the model's answer with no note. It now
  refuses it with status 422 and code `unsupported_method`, and says where the lookup does work. A request with
  no `method` is answered as before.
- `sort`: a row with more cells than the header row put the three new cells after the extra ones, so they did
  not line up with the new header. The header now gets columns with no name for the extra cells, every row has
  the new columns in the same place, and the summary counts such rows and names the first.
- `sort` printed nothing until it ended; past 5,000 rows it now prints a progress line on stderr. The sorted
  file keeps the line endings and the byte-order mark of the file it read. A file with a header row and no rows
  is still written, and the summary says there was nothing to sort.
- `ask --choice A --question B` took both and used the last; it is refused. `ask --yes-no ... --options FILE` is
  refused with a sentence about `--options`, not about `-o`. A bad `--examples` file is refused before the
  experimental note is printed.
- The package summary said "A 3.4 MB text decision model"; 3.4 MB is the download with two models inside, and
  the default model file is 2.2 MB. It now says both.

**Fixed**
- `sparrow-decider serve` reset about half of 50 connections that arrived at once. It kept the standard library's
  queue of 5 waiting connections; it now keeps 128. In the testers' rerun with only that changed, none of 50 and
  none of 1,000 failed. Our own rerun in a container: 0.5.0 lost 15 to 30 of 50 in three bursts, 0.5.1 none.
- `serve` said nothing after its start line. `--access-log` prints one line on stderr for each request: time,
  client address, method, path, status, bytes sent and milliseconds, and never the text or the answer. `GET /metrics`
  gives the requests by status and the seconds spent since the start, in the Prometheus text format. `GET /health`
  was there and was not documented: it is now in `serve --help`, the README and the Python guide. `PUT`, `DELETE`,
  `PATCH`, `OPTIONS`, `HEAD` and `TRACE` get a JSON 405 error with `Allow: GET, POST` in place of an HTML page.
- `serve` as process 1 of a container did not stop on SIGTERM: `docker stop` waited 10 seconds and killed it
  (0.5.0 did the same). `serve` now handles SIGTERM itself and stops at once, with exit code 143 as process 1
  and as a program stopped by the signal anywhere else, which systemd counts as a clean stop.
- `sparrow-decider tune` printed nothing for minutes unless it ran in a terminal. It now prints a first line and a
  line after each of its six passes on stderr, with the seconds so far; `--quiet` turns them off. `tune --help`
  and the guide say how long to expect.
- `tune`, `eval` and `serve` were several times slower than they should be on a machine with many cores, because
  the maths library behind numpy started a thread for each core. They now limit it to one thread, as `bench`
  already did, by starting themselves again with the limit set; a limit you set yourself (`OPENBLAS_NUM_THREADS`,
  `OMP_NUM_THREADS` and the like) is kept. The restart repeats the command as it was given, so the process keeps
  its id, its name (`sparrow-decider serve ...` in `ps`, `pgrep -f` and `systemctl status`) and its interpreter
  flags. Only the installed command and `python -m sparrow_decider` restart: a program that calls
  `sparrow_decider.cli.main()` runs in its own process and gets control back, as in 0.5.0. In a container with 14 cores on a laptop, `tune` on 535 rows took 3
  minutes 20 seconds before and 13 seconds after, and one `tiny-general` answer 485 ms against 47 ms.
  A Python program is not changed: [docs/models.md](docs/models.md#maths-threads) says what to set there, the
  warning that `tiny-general` and `small-general` give when loaded says it on a machine with more than four
  cores, and `doctor` has a "maths threads" line.
- A first script that used `r.value` on an unsure result failed with a `TypeError` about `NoneType` and no hint.
  The default cut-off is unchanged. `print(r)` on an unsure result now adds a line that gives the probability, the
  cut-off that was applied and what to use (`.best`, `.or_else(x)`, `min_probability=0`); `repr(r)` and a sure
  result print as before. The result has a new field, `min_probability`, with the cut-off that was applied; it
  is not part of `repr` or of `==`. The README's first example, the first example of the Python guide,
  `sparrow-decider --help` and `help()` on the three result types now state the default cut-off.
- `sparrow-decider eval` and `tune` refused a file whose columns were not called `text` and `label`.
  `--text-column NAME` and `--label-column NAME` name them, and the refusal lists the columns the file has and
  names the flags. Lines that start with `#` above the header row are skipped. A file that is not there is
  reported in plain words, not as `[Errno 2]`.
- A tuned model answered other questions with no warning. It now gives a `UserWarning`, once for each loaded
  model, when it is asked another question, other answers, a yes/no or a score, and names the model to use.
  `eval --model TUNED`, which takes the stored question, stays quiet. Tuning a tuned model again is still
  allowed, and the report says that it was tuned before.
- An MCP tool that refused a request told the caller only "Error executing tool sparrow_choose". The reason
  (for example "a choice question needs criteria ... at least 2") is now in the error the caller reads.
- `bench --help` and `tune --help` listed `--url`, which both refuse. It is gone from their help; given anyway,
  it is refused with the same sentence as before.
- The yes/no example in `ask --help` and in the Python guide's command list gave a confident wrong answer. Both
  now show a `--choice` example, and the help says these models are weak at yes/no.
- Error messages that named the wrong fault: `ask --yes-no ""` reported a `--score` fault; two options with one
  name reported "needs at least two options"; `--url notaurl` reported "no model 'notaurl'"; `connect("ftp://...")`
  raised `FileNotFoundError`; `min_probability="x"` and `options=None` raised a raw `TypeError`; and `choose`,
  `yes_no` and `score` named a question `'q'` that the caller never wrote. Each now says what is wrong.
  `connect("ftp://...")` raises `ValueError`.
- An option with an empty name was accepted and could come back as the value `''`. It is refused with a
  `ValueError`, in Python, on the command line and by the server (422).

**New pages**
- [docs/guides/run-as-a-service.md](docs/guides/run-as-a-service.md): the limits (no sign-in, no TLS, put it behind
  a proxy), the routes, the log and the counts, a systemd unit, and a container file with a health check.
- [docs/guides/offline-install.md](docs/guides/offline-install.md): `pip download`, then
  `pip install --no-index --require-hashes`; no model download happens.
- [docs/guides/langgraph.md](docs/guides/langgraph.md) and `examples/langgraph_routing.py`: a decision as a
  LangGraph conditional edge, in 15 lines.
- [docs/models.md](docs/models.md): maths threads, and what `pip uninstall` leaves (`~/.cache/sparrow-decider`,
  which holds only the models you tuned or added). [docs/limits.md](docs/limits.md): a number at the start of a
  message can change the pick, and very long text costs time though most of it is not read.

**Not fixed in this release**
- Text beyond the 512 tokens that are read is still split into words first, so a 5 MB text takes seconds.
- `sparrow-decider models` still lists a damaged `.sparrow` file; `doctor` flags it.
- There is no command to remove a model: delete its file.
- `demo --url` still shows the robot example answered by the server's model.

## 0.5.0 (2026-12-24)

Models are unchanged. This release adds three commands (`bench`, `eval`, `tune`) and corrects faults found in
0.3.0.

**Why 0.5.0 and not 0.3.1:** it adds commands, a function (`add_model`) and a warning, which is more
than a patch release may carry under [docs/versioning.md](docs/versioning.md). There is no 0.3.1 and no 0.4.0.
Code written for 0.3.0 runs unchanged. The few cases that behave differently were faults before, and each is
listed under **Changed**.

**New**
- `sparrow-decider bench`: one command that times a decision on your own CPU and scores 600 test requests. It uses
  one thread and no network, needs nothing beyond the package, and runs on macOS and Linux in a few seconds. It
  times the workload behind the published 0.53 ms (one question, four answers, one 12-word message, every message
  different) and prints the median and 95th percentile with the CPU's name, the core count and the package and
  model versions. The published figure came from one core of an Intel Xeon 8488C, so the time on another machine
  will differ, and the command prints it as measured. `--json` gives the same report for a script.
- `sparrow-decider eval FILE.csv`: score a model on your own labelled rows (a CSV file with the columns `text` and
  `label`), with nothing to write and nothing more to install. It prints how many rows are right when the model
  always answers; for the default cut-off and 0.5, 0.7 and 0.9, how many rows it answers and how many of those are
  right, so accuracy always stands beside coverage; and the wrong answers at a probability of 0.70 or more, with
  their row numbers. From 40 labelled rows on, it holds one row in four apart and prints a word-count classifier's
  count on those rows beside the model's, and says which is ahead. The answers come from the labels, from
  `-o "name=description"` or from `--options FILE`. `--json` gives the same report for a script.
- `sparrow-decider tune FILE.csv --out NAME`: tune `nano-general` or `micro-general` on your own labelled rows,
  from the package alone. Before, tuning needed a clone of the repository and the support desk example. It holds
  one row in four apart, tunes on the others in numpy, and reports the right answers on the held-apart rows
  before and after tuning, beside a word-count classifier that learned from the same rows. It says so plainly
  when that classifier is ahead and when tuning did not help. It needs at least 40 labelled rows. The tuned model
  is saved where models are found by name, so `--model NAME`, `connect("NAME")` and `choose(..., model="NAME")`
  load it. It answers one question, the one it was tuned on, and stores that question and its answers.
- `choose`, `yes_no` and `score` imported from the package take `model=`: a name, a path, a URL or a decider.
- A word-count classifier (TF-IDF and logistic regression) in numpy is in the package, as the private module
  `sparrow_decider._wordcount`. `eval` and `tune` use it, so the comparison needs no other library.
- [docs/guides/your-own-data.md](docs/guides/your-own-data.md): how to use `eval` and `tune`, and a section on
  writing good answers with a before and after. It says that rewording the answers against your own test rows
  overstates the gain.
- The 600 MASSIVE topic-routing requests now ship inside the package (about 30 KB, Amazon MASSIVE 1.1, CC BY 4.0),
  so the score needs no checkout or download. Expect 300 of 600 for the default model. `NOTICE` names them.
- `sparrow-decider serve --host ::1` listens on the IPv6 loopback address. It used to fail with "nodename nor
  servname provided". An IPv6 address is printed as `http://[::1]:8000`.
- `sparrow-decider models --add FILE` and `add_model(path)` check a `.sparrow` file and copy it to where models are
  found by name. The copy is made under a temporary name, so an interrupted copy leaves no model behind, and
  adding the same file twice makes no second copy.
- `python desk.py compare` and the support desk's **Accuracy** page now set a word-count classifier beside the
  Sparrow model with nothing more to install: the numpy one from the package. With scikit-learn installed the desk
  uses that, as the published results did, and the output says which one made the numbers.
  `examples/support-desk/tune.py` and `wordcount.py` now pass through to the package's code.
- [docs/limits.md](docs/limits.md): the order test for all four text models, and a plain embedding lookup with no
  training, which is right on 414 to 428 of the same 600 requests where `nano-general` is right on 300. Result
  files for the lookup are in `bench/results/embedding-lookup-massive*.json`.

**Changed**
- The default cut-off is now written down where a first reader looks. With no `min_probability` passed, an answer
  below the default (0.70 for two answers, 0.60 for three, 0.55 for four, towards 0.40 for many) comes back with
  `value` set to `None` and the top answer in `best`. That was already so in 0.3.0, and the behaviour is unchanged.
  The README, the Python guide, the docstrings of `choose`, `yes_no` and `score`, `ask --help` and `demo` now say
  it, with an example that handles the unsure case.
- A model name is looked up exactly before it is looked up as the start of a released name, so a model saved by
  `tune --out desk` is the one `--model desk` loads. A full released name such as `sparrow-nano-general-v1.1` now
  means that file even when a later `v1.10` is present.
- `tiny-general` and `small-general` are marked **experimental** in the README, the docs and their model pages:
  when only the order of the answers changed, tiny changed its pick on 34.5% of 200 questions and small on 29.0%.
  nano and micro changed none. Loading either one now gives a `UserWarning`, once for each model in a process.
- A damaged model file is refused when it is loaded, with a `ValueError` that names the file and the reason. This
  covers a file that was cut short, an empty file, a folder, an archive that is not a model, parts that do not fit
  together, and sizes or offsets the file has no data for. Before, these raised `zipfile.BadZipFile`, `KeyError`
  or `IsADirectoryError`, or could ask for a very large amount of memory. `sparrow-decider doctor` now fails when a
  model folder holds such a file.
- Lookup by name skips files that are not models: copies such as `name (1).sparrow`, unfinished downloads and
  folders. A path to such a file still loads. The newest version is now chosen by number, so v1.10 is after v1.9.
- Option names that are not text give the same answer through `connect(url)` as in this process. `True`, `False`
  and `None` are written as `"True"`, `"False"` and `"None"`. Before, the request to a server carried JSON's
  `"true"`, `"false"` and `"null"`, and the call failed with `SparrowAPIError`. Two names that become the same
  text, such as `1` and `"1"`, are now refused with `ValueError`; before, one silently replaced the other.
- A state that cannot be written as JSON, such as one that holds a set, raises `ValueError` for a local model too.
  It was `TypeError` there and `ValueError` for a server.
- `serve --allow-host` refuses a value that is not a host name or an IP address, such as one with `http://`, a
  port or a path. Before, it was accepted and never matched. `serve --help` and the Python guide say what
  `--host 0.0.0.0` opens: every network interface, with no sign-in.
- Types: `connect()` is declared as returning `Decider | RemoteDecider`, and a decider passed in keeps its own
  type. Before, a type checker saw an untyped result. `AsyncDecider.health()` on a local model raises `TypeError`;
  it was `AttributeError`.
- README: the first screen is now the one-command check, the published numbers with what each was compared with,
  and the first example. A new section says what else exists and that it cannot be installed.
- The message behind the published 0.53 ms has 12 words. Earlier pages said 11, a miscount. The times and the
  result file are unchanged; its key is still named `short_11_words`.
- `bench/README.md` says that the `p50_ms` printed by `bench/robot/run_robot.py` is a different workload from the
  README's time.

**Fixed**
- `NOTICE` lists the MASSIVE requests that ship in the package, with their licence and what was changed.

## 0.3.0 (2026-12-23)

Models are unchanged. This release is about getting to a useful answer quickly.

**New**
- `connect()`: the same calls on a model in this process or a server at a URL. `connect_async()` is the
  awaitable form. Total timeout, retries with backoff, connection reuse, typed errors. Standard library
  only: numpy is still the one required dependency. A server's answer is checked against the question: an option you
  did not offer, or a probability outside 0 to 1, raises `SparrowAPIError` and is never returned.
- `choose`, `yes_no` and `score` return a typed result with a value, a probability and `unsure`. The value
  is `None` when unsure; `or_else()` supplies a fallback. `bench/unsure.py` measures the default rule.
- Optional integrations, each with a tested example in `examples/`: LangChain, LlamaIndex, Strands
  Agents, an OpenAI-style `ModelRouter`, and an MCP server (`sparrow-decider mcp`).
- Commands `demo` and `doctor`. `ask` takes `--url`, `--yes-no` and `-` for stdin, and its output has an
  `unsure` field.
- `examples/support-desk`: a web page and command that send customer messages to a team, leave unsure ones to a
  person, and tune the model on your corrections. On 1,002 role-played messages it was right on 54.3% as
  shipped and 87.7% after tuning on 1,000 labelled ones. A word-count classifier with the same labels was right on
  90.2%. A ready-made model for ten sample teams comes with it. On 220 new messages written by an AI agent it sent
  50 to a team, 4 of them wrongly. An earlier version sent 52, 35 of them wrongly. In return, about two in three
  messages that have a team now wait for a person. The desk is in the repository, not in the package. [Guide](docs/guides/support-desk.md),
  [results](examples/support-desk/evaluation/RESULTS.md), and [where it fits beside Jev](docs/guides/compare-jev.md).
- `examples/drone`: a drone decision compiled from written rules, with a C-against-Python test. It runs on a
  computer and controls nothing.
- `models --json` and `doctor --json`, examples in every `--help`, and the closest name after a typo in a command or a
  model name.
- `serve --allow-host NAME`, for a server that is reached under another name.
- `python -m sparrow_decider` works, and the package ships type information.
- Docs: one page for [limits](docs/limits.md), one for [versions and support](docs/versioning.md), an index, a
  [roadmap](ROADMAP.md), and a [security policy](SECURITY.md).

**Changed**
- `ask()` returns `Answers`, a dict with the same content plus `.model`, `.latency_ms` and `.decision(name)`.
- `ask()` now refuses what it used to accept quietly: no questions, a question with no instructions, a
  state that is not text, a dict or a list (such as `None` or a number), more than 255 options, and unknown
  yes/no criteria. A missing `type` is read from the
  criteria, as the server does.
- A state longer than the model reads (512 tokens for the bundled models) now gives a warning.
- `serve` errors are `{"error": {"code", "message"}}` (was `{"error": "text"}`). It refuses images, audio
  and packs, limits the body to 1 MB, returns 404 for unknown routes and 400 for a body that is not JSON (was 422), answers `GET /v1/packs`, and keeps
  connections open.
- `serve` needs `Content-Type: application/json` and refuses requests from web pages of other sites. On 127.0.0.1 it
  answers only to that address and `localhost`. **To migrate:** add the header to your HTTP calls (with curl:
  `-H 'Content-Type: application/json'`).
- The ESP32-S3 example sizes its working memory for the nano models: 73 KB, was 149 KB. For micro, see the ESP32 guide.

**Fixed**
- The wheel carries the MIT licence text of potion-base-8M.
- `BrokenPipeError` when output is piped to `head`.
- `--model` after the subcommand, as the docs showed it, was rejected.
- Bad input, an unknown model, a used port and Ctrl-C printed tracebacks.
- False numpy `RuntimeWarning`s (divide by zero in matmul) with numpy 2.2 on Apple silicon. The result
  itself is now checked for non-finite values.
- The documented `ask "battery: 6%\nfront..."` passed a literal `\n`; the docs are fixed and the command
  prints a note.
- `docs/quickstart/pico.md` quoted the v1.0 rover results next to v1.1 sizes. It now matches the README.
- Docs called the probabilities "calibrated". They are temperature-fitted, and no calibration error is
  published.
- The agents guide suggested these models for gating. They can say "allow" to something dangerous. The docs, the
  agent tools and the MCP server now say not to use them to approve commands, payments or deletions.
- Docs gave a board price with no source, and times from a laptop. The README and model pages now use a named
  server CPU. MASSIVE intent has 544 questions, not 600.

**Known limits:** yes/no judgement is near chance on JevBench, there is no general knowledge, and
RobotBench has only 55 items. English only.

## 0.2.0 (2026-10-23)

- **New models:**
  - `sparrow-nano-general-v1.1` (128 hidden): 3.8 ms per decision on an ESP32-S3.
  - `sparrow-nano-robot-v1.1` (7.6 ms) and `sparrow-nano-robot-v1.2` (64 hidden, 3.5 ms).
  - `sparrow-pico-rover-v1.1` (16 hidden): 9.3 µs on an ESP32-S3.
- **The pip package** bundles `sparrow-nano-general-v1.1` and `sparrow-nano-robot-v1.2`.
- **C runtime:**
  - options are scored in batches
  - ESP32-S3 int8 SIMD port (ESP-NN dot kernel)
  - `sparrow_mlp_bytes` / `sparrow_move_mlp`
  - block-balanced packing (`pack.py --balance`)
  - optional per-stage profiling (`SPARROW_PROFILE`)
- **pico headers** add `<q>_logits` and `<q>_argmax`, and a faster dense kernel.
- **On-device benchmarks:** `bench/esp32/run.py`, `bench/esp32/pico_run.py` and results from a real
  ESP32-S3.

## 0.1.0

First public release.

- **Models:** `sparrow-nano-general-v1.0`, `sparrow-nano-robot-v1.0`, `sparrow-micro-general-v1.1`,
  `sparrow-tiny-general-v1.0`, `sparrow-small-general-v1.0` and the example `sparrow-pico-rover-v1.0`.
- **Python runtime:** numpy only, with load by name, a CLI and a `/v1/systemone` HTTP server.
- **C99 runtime:** an ESP-IDF component, with an ESP32-S3 example that also runs in QEMU.
- **sparrow-pico compiler:** turns a device spec plus a Strands Decider teacher into a C header.
- **Benchmarks:** RobotBench v0, MASSIVE routing, JevBench public, C parity.
