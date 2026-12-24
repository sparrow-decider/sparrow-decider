# Support desk

Send each customer message to the right team, and leave the unsure ones to a person. A web page and a command line tool that run on your own
computer. No account, key or network.

```bash
python desk.py --sample
```

- **Guide:** [docs/guides/support-desk.md](../../docs/guides/support-desk.md)
- **Tested:** [evaluation/RESULTS.md](evaluation/RESULTS.md), with its limits and a simpler method that did better with 200 or more labels
- **Team routing:** tested. **Urgency:** preview, not tested, off by default

| File | |
|---|---|
| `desk.py` | routing, cut-off, queue, export, command line |
| `tune.py` | tuning in numpy; the code is in the package (`sparrow_decider.tuning`), and `sparrow-decider tune` runs it without this folder |
| `wordcount.py` | a word-count (TF-IDF) classifier in numpy, the baseline that `python desk.py compare` sets beside the Sparrow model; the code is in the package |
| `messages.py` | reading message files, and the errors it reports |
| `app.py`, `page.html` | the web page |
| `desk.json` | your teams and what each handles |
| `online-store.sparrow` | the ready-made model for the ten sample teams, tuned on 1,000 messages from [ABCD](https://github.com/asappresearch/abcd) ([MIT licence](evaluation/ABCD-LICENSE.txt), ASAPP Research) and on `extra-messages.csv` |
| `extra-messages.csv` | 535 messages we wrote for topics ABCD misses, 212 of them for no team ([origin and licence](extra-messages-LICENSE.txt)) |
| `samples.csv` | 26 made-up messages |
