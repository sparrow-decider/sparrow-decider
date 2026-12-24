One command now checks the published numbers on your own machine, two more measure and tune the model on your own labelled rows, and this release corrects faults found in 0.3.0. The models are the same.

```bash
pip install -U sparrow-decider
sparrow-decider bench
sparrow-decider eval your-rows.csv          # a CSV file with the columns text and label
```

**New**
- `sparrow-decider bench` times one decision on your CPU and scores 600 test requests that ship in the package. One thread, no network, a few seconds. Expect 300 of 600 right for the default model. The published 0.53 ms came from one core of an Intel Xeon 8488C, so your time will differ, and the command prints yours as measured.
- `sparrow-decider eval FILE.csv` scores a model on your own labelled rows, with nothing to write and nothing more to install. It prints the right answers when the model always answers; for several cut-offs, how many rows it answers and how many of those are right; the wrong answers at a probability of 0.70 or more; and, from 40 labelled rows on, a word-count classifier's count on held-apart rows beside the model's.
- `sparrow-decider tune FILE.csv --out NAME` tunes the default model on your rows from the package alone, in numpy. Before, tuning needed a clone and the support desk example. It reports the held-apart rows before and after tuning beside a word-count classifier that learned from the same rows, and says so when that classifier is ahead. The tuned model loads with `--model NAME` or `choose(..., model="NAME")`.
- A [guide to both](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/your-own-data.md), with a section on writing good answers. Wording changes the score a great deal, and rewording against your own test rows overstates the gain.
- `sparrow-decider serve --host ::1` works. It used to fail on the IPv6 loopback address.
- `sparrow-decider models --add FILE` and `add_model(path)` check a model file and copy it into place. An interrupted copy leaves no model behind.
- The [support desk](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/support-desk.md) can compare itself with a word-count (TF-IDF) classifier with nothing more to install: `python desk.py compare your-labels.csv`.

**Please read if you are upgrading**
- Code written for 0.3.0 runs unchanged. There is no 0.3.1 and no 0.4.0.
- **`choose()` has a default cut-off, and the guides now say so.** With no `min_probability` passed, an answer below 0.70 (two answers), 0.60 (three) or 0.55 (four) comes back with `value` set to `None` and the top answer in `best`. This is unchanged from 0.3.0; it was not written where a first reader looks. Use `.best`, `.or_else(...)` or `min_probability=0`.
- **`tiny-general` and `small-general` are experimental.** When only the order of the answers changed, tiny changed its pick on 34.5% of 200 questions and small on 29.0%. nano and micro changed none. Loading tiny or small now gives a warning. [Details](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/limits.md#the-order-of-the-answers)
- A model file that was cut short or damaged is refused when it is loaded, with a `ValueError` that names the file and the reason. Before, this was `zipfile.BadZipFile` or another error. Copies such as `name (1).sparrow` are no longer found by name.
- Option names that are not text (`True`, `False`, `None`, numbers) now give the same answer through `connect(url)` as in your own process. Before, the call to a server failed. Two names that become the same text, such as `1` and `"1"`, are refused.
- `serve --allow-host` refuses a value that is not a host name or an IP address. `serve --help` now says what `--host 0.0.0.0` opens: every network interface, with no sign-in.
- `connect()` has a declared return type, `Decider | RemoteDecider`, for type checkers.
- The message behind the published 0.53 ms has 12 words. Earlier pages said 11. The time is unchanged.

**Known limits:** near chance on general yes/no judgement, no general knowledge, English only. With no labelled examples, a plain embedding lookup does better on subjects the model never trained on (414 to 428 of 600, against 300). With plenty of labelled examples, a simple text classifier does much better.

**Model files:** the two nano models and the pico example are attached. micro, tiny and small are on the [v0.1.0 release](https://github.com/sparrow-decider/sparrow-decider/releases/tag/v0.1.0) and on [Hugging Face](https://huggingface.co/sparrow-decider).

The full list is in the [changelog](https://github.com/sparrow-decider/sparrow-decider/blob/main/CHANGELOG.md).

Independent project. Not affiliated with Google, AWS or the Strands team.
