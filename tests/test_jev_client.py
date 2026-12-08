"""Tests for decision/jev_client.py and decision/rules.py."""
import pytest

from decision.jev_client import DecisionClient, DecisionError, choice, noul
from decision.rules import guard_action, rule_action


def choice_reply(pick, probs):
    return lambda name, q: {"type": "choice", "choice": pick, "probabilities": probs,
                            "confidence": max(probs.values())}


def test_choice_answer_is_parsed(systemone):
    srv = systemone(choice_reply("monitor", {"log_only": 0.1, "monitor": 0.8, "ground_engine": 0.1}))
    client = DecisionClient(srv.url, "tev1")
    ans = client.ask({"rul": 70}, {"action": choice("What to do?", {"log_only": "a", "monitor": "b",
                                                                     "ground_engine": "c"})})
    assert ans["action"].value == "monitor" and ans["action"].probability == pytest.approx(0.8)
    assert srv.requests[0]["questions"]["action"]["type"] == "choice"


def test_noul_answer_is_parsed(systemone):
    srv = systemone(lambda n, q: {"type": "noul", "noul": 0.93})
    ans = DecisionClient(srv.url, "tev1").ask("signal facts", {"periodic": noul("Is it periodic?")})
    assert ans["periodic"].value == pytest.approx(0.93)


def test_option_not_offered_is_rejected(systemone):
    srv = systemone(choice_reply("fly_anyway", {"log_only": 0.5, "fly_anyway": 0.5}))
    with pytest.raises(DecisionError, match="not one of"):
        DecisionClient(srv.url, "tev1").ask("s", {"a": choice("x", {"log_only": "a", "monitor": "b"})})


def test_probability_outside_0_1_is_rejected(systemone):
    srv = systemone(lambda n, q: {"type": "noul", "noul": 1.7})
    with pytest.raises(DecisionError):
        DecisionClient(srv.url, "tev1").ask("s", {"p": noul("x")})


def test_unreachable_server_is_a_decision_error():
    with pytest.raises(DecisionError, match="unreachable"):
        DecisionClient("http://127.0.0.1:9", "tev1", timeout=2).ask("s", {"p": noul("x")})


def test_rules_follow_rul_thresholds():
    assert rule_action(10, 1.0) == "ground_engine"
    assert rule_action(30, 1.0) == "schedule_maintenance"
    assert rule_action(60, 1.0) == "monitor"
    assert rule_action(120, 0.5) == "log_only"
    assert rule_action(120, 4.0) == "monitor"     # far from normal even though RUL looks long


def test_guard_overrides_unsafe_or_unsure_choices():
    assert guard_action("log_only", 0.95, rul=8, hi=1.0)[0] == "ground_engine"    # safety override
    assert guard_action("monitor", 0.55, rul=70, hi=1.0)[0] == "human_review"     # low confidence
    assert guard_action("ground_engine", 0.9, rul=120, hi=0.5)[0] == "human_review"   # inconsistent
    assert guard_action("monitor", 0.9, rul=70, hi=1.0)[0] == "monitor"           # accepted


def test_guard_uses_probability_not_ollama_concentration(systemone):
    # 0.90 on one of 4 options: Ollama's entropy-based confidence is about 0.69, but the
    # chosen option's probability (0.90) is what must be compared with the 0.70 threshold.
    probs = {"log_only": 0.02, "monitor": 0.90, "schedule_maintenance": 0.05, "ground_engine": 0.03}
    srv = systemone(lambda n, q: {"type": "choice", "choice": "monitor", "probabilities": probs, "confidence": 0.69})
    opts = {k: k for k in probs}
    ans = DecisionClient(srv.url, "tev1").ask("s", {"a": choice("x", opts)})["a"]
    assert ans.probability == pytest.approx(0.90) and ans.concentration == pytest.approx(0.69)
    assert guard_action(ans.value, ans.probability, rul=70, hi=1.0)[0] == "monitor"


def test_choice_without_probability_for_the_pick_is_rejected(systemone):
    srv = systemone(lambda n, q: {"type": "choice", "choice": "monitor", "probabilities": {"log_only": 1.0}})
    with pytest.raises(DecisionError):
        DecisionClient(srv.url, "tev1").ask("s", {"a": choice("x", {"log_only": "a", "monitor": "b"})})
