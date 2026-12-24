"""Copy the 600 domain questions into the package, so `sparrow-decider bench` can score without a
download or a checkout.

  python bench/massive/make_bench_data.py     # massive_domain.jsonl -> python/sparrow_decider/_bench_massive.py

tests/test_bench.py checks that the two hold the same questions.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "python", "sparrow_decider", "_bench_massive.py")
HEAD = '''"""The 600 topic-routing requests that `sparrow-decider bench` scores. Generated: do not edit.

Source: Amazon MASSIVE 1.1, en-US test split, https://github.com/alexa/massive, licensed CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Changes: 600 utterances were sampled and each was
turned into a pick-one question over the 18 assistant domains; the short descriptions of the
domains are ours. No Sparrow model trained on MASSIVE.

Made by bench/massive/make_bench_data.py from bench/massive/massive_domain.jsonl.
"""
'''


def main():
    with open(os.path.join(HERE, "massive_domain.jsonl"), encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    question = rows[0]["question"]
    assert all(r["question"] == question for r in rows)
    assert not any("|" in r["state"] or "\n" in r["state"] for r in rows)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(HEAD)
        f.write("QUESTION = " + json.dumps(question, indent=1, ensure_ascii=True) + "\n\n")
        f.write("# one request a line: the right domain, a bar, the state\n")
        f.write('CASES = [tuple(line.split("|", 1)) for line in """\\\n')
        for r in rows:
            line = f"{r['expected']}|{r['state']}"
            assert '"""' not in line and "\\" not in line and line.isascii(), line
            f.write(line + "\n")
        f.write('""".splitlines()]\n')
    print(f"{len(rows)} requests -> {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main()
