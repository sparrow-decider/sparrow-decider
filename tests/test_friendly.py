"""yes_no, choose, score, the unsure rule, typed results and the request checks."""
import copy
import json
import pickle
import warnings

import pytest

import sparrow_decider as sd
from sparrow_decider import Answers, decide, connect
from sparrow_decider.results import check_answers, default_min_probability

TOOLS = {"flights": "search and book flights", "refunds": "refund a payment", "weather": "forecasts for a city"}
CHARGED = "User: I was charged twice for order 1182, I want my money back"


@pytest.fixture(scope="module")
def d():
    return connect("nano-general")


def test_choose_matches_ask(d):
    r = d.choose(CHARGED, "Which tool fits this request?", TOOLS)
    raw = d.ask(CHARGED, {"q": {"type": "choice", "instructions": "Which tool fits this request?", "criteria": TOOLS}})
    assert r.value == r.best == raw["q"]["choice"] == "refunds"
    assert r.probability == raw["q"]["probabilities"]["refunds"] and not r.unsure
    assert raw.decision("q") == r


def test_choose_takes_a_list_and_any_iterable(d):
    a = d.choose(CHARGED, "Which?", ["refund", "weather"])
    b = d.choose(CHARGED, "Which?", (x for x in ["refund", "weather"]))
    assert a == b and set(a.probabilities) == {"refund", "weather"}


def test_score_fields(d):
    r = d.score(CHARGED, "How urgent is this?", ["can wait", "today", "right now"], min_probability=0)
    assert r.value == r.best and 0 <= r.value <= 2
    assert r.label == ["can wait", "today", "right now"][r.level]
    assert r.probability == max(r.probabilities) and len(r.probabilities) == 3


@pytest.mark.parametrize("p,value,best,unsure", [
    (0.95, True, True, False), (0.7, True, True, False), (0.69, None, True, True), (0.5, None, True, True),
    (0.31, None, False, True), (0.3, False, False, False), (0.0, False, False, False)])
def test_yes_no_rule(p, value, best, unsure):
    r = decide({"type": "noul", "noul": p})
    assert (r.value, r.best, r.unsure, r.p_yes) == (value, best, unsure, p)
    assert r.probability == pytest.approx(max(p, 1 - p))


def test_unsure_rule_scales_with_options():
    assert [default_min_probability(n) for n in (2, 3, 4)] == [0.7, 0.6, 0.55]
    near_tie = {"type": "choice", "choice": "a", "probabilities": {"a": 0.51, "b": 0.49}, "confidence": 0.02}
    assert decide(near_tie).unsure and decide(near_tie).value is None and decide(near_tie).best == "a"
    assert decide(near_tie, min_probability=0.5).value == "a"
    with pytest.raises(ValueError, match="min_probability"):
        decide(near_tie, min_probability=55)


def test_nan_is_unsure():
    assert decide({"type": "noul", "noul": float("nan")}).unsure


def test_or_else():
    sure, unsure = decide({"type": "noul", "noul": 0.1}), decide({"type": "noul", "noul": 0.6})
    assert sure.or_else(True) is False  # a sure "no" is not replaced
    assert unsure.or_else(True) is True
    assert unsure.or_else(lambda r: r.best) is True


def test_yes_no_refuses_truthiness():
    with pytest.raises(TypeError, match="unsure"):
        if decide({"type": "noul", "noul": 0.9}):
            pass


def test_yes_no_descriptions_change_the_question(d):
    plain = d.yes_no("battery: 5%", "Should it charge?")
    described = d.yes_no("battery: 5%", "Should it charge?", yes="the battery is low", no="the battery is full")
    assert plain.p_yes != described.p_yes


def test_module_level_calls(monkeypatch):
    monkeypatch.delenv("SPARROW_URL", raising=False)
    sd._default.cache_clear()
    assert sd.choose(CHARGED, "Which tool fits this request?", TOOLS).value == "refunds"
    assert isinstance(sd.yes_no("hi", "Is this a greeting?"), sd.YesNo)
    assert isinstance(sd.score("hi", "How long?", ["short", "long"]), sd.Score)


def test_answers_is_a_plain_dict_with_extras(d):
    a = d.ask("hello", {"q": {"type": "noul", "instructions": "Is this a greeting?"}})
    assert isinstance(a, dict) and json.loads(json.dumps(a)) == a
    assert a.model == "sparrow-nano-general-v1.1" and a.latency_ms >= 0
    for b in (pickle.loads(pickle.dumps(a)), copy.deepcopy(a)):
        assert isinstance(b, Answers) and b == a and b.model == a.model


@pytest.mark.parametrize("questions,match", [
    ({}, "non-empty"), ("Is it?", "non-empty"), ({"q": "Is it?"}, "must be a dict"),
    ({"q": {"type": "noul"}}, "needs instructions"), ({"q": {"type": "maybe", "instructions": "?"}}, "unknown question type"),
    ({"q": {"type": "noul", "instructions": "?", "criteria": {"yes": "x"}}}, "'false' and 'true'"),
    ({"q": {"type": "score", "instructions": "?", "criteria": ["one"]}}, "2-10 levels")])
def test_malformed_questions(d, questions, match):
    with pytest.raises(ValueError, match=match):
        d.ask("x", questions)


def test_other_bad_input(d):
    with pytest.raises(ValueError, match="state must be"):
        d.ask(None, {"q": {"type": "noul", "instructions": "?"}})
    with pytest.raises(ValueError, match="text only"):
        d.ask("x", {"q": {"type": "noul", "instructions": "?"}}, images=["aGk="])
    with pytest.raises(ValueError, match="one string"):
        d.choose("x", "?", "abc")
    with pytest.raises(ValueError, match="repeat"):
        d.choose("x", "?", ["a", "a"])
    with pytest.raises(ValueError, match="list of"):
        d.score("x", "?", "abc")


def test_type_is_read_from_criteria(d):
    a = d.ask("x", {"n": {"instructions": "?"}, "c": {"instructions": "?", "criteria": {"a": "", "b": ""}},
                    "s": {"instructions": "?", "criteria": ["low", "high"]}})
    assert [a[k]["type"] for k in "ncs"] == ["noul", "choice", "score"]


def test_long_state_warns_and_short_does_not(d):
    with pytest.warns(UserWarning, match="first 512 tokens"):
        d.choose("word " * 3000, "?", ["a", "b"])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        d.choose("word " * 200, "?", ["a", "b"])


def test_check_answers():
    q = {"q": {}}
    check_answers({"q": {"type": "noul", "noul": 0.5}}, q)
    for bad in (None, {}, {"q": 1}, {"q": {"type": "noul"}}, {"q": {"type": "x"}},
                {"q": {"type": "choice", "choice": "z", "probabilities": {"a": 1.0}}}):
        with pytest.raises(ValueError):
            check_answers(bad, q)
