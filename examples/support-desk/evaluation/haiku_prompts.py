"""The two prompts for the Haiku comparison in PLAN.md. Fixed before the test set was opened. No call is made here."""

PLAIN = ("{question}\n\nTeams:\n{teams}\n\nMessage:\n{message}\n\nAnswer with the name of one team.")
EXAMPLES = ("{question}\n\nTeams:\n{teams}\n\nExamples of messages and the right team:\n\n{examples}\n\nMessage:\n{message}\n\n"
            "Answer with the name of one team.")
PROMPTS = {"p1": PLAIN, "p2": EXAMPLES}


def pick_examples(labelled, teams, per_team=2):
    """The first two messages of each team in the seed 0 sample of 1,000 labelled messages, in team order."""
    return [r for t in teams for r in [x for x in labelled if x["team"] == t][:per_team]]


def build(name, message, question, teams, examples):
    return PROMPTS[name].format(question=question, message=message, teams="\n".join(f"- {t}: {d}" for t, d in teams.items()),
                                examples="\n\n".join(f"Message: {r['message']}\nTeam: {r['team']}" for r in examples))
