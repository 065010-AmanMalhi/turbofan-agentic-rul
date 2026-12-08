"""
decision/rules.py
-----------------
Plain rules used in two ways:
1. Fallback: when the decision model is not available, rule_action() decides instead
   (and the agent's md file says so).
2. Guard: guard_action() checks every decision the model makes before it is acted on.

Thresholds live in config.py (RUL_GROUND 15, RUL_SCHEDULE 40, RUL_MONITOR 80,
HEALTH_FLAG_Z 3.0, CONFIDENCE_MIN 0.70).

Functions
- rule_action(rul, hi)                      -> action
- guard_action(action, confidence, rul, hi) -> (final_action, note)
  `confidence` = the decision model's probability for the action it chose.
"""

from config import CONFIDENCE_MIN, HEALTH_FLAG_Z, RUL_GROUND, RUL_MONITOR, RUL_SCHEDULE

SEVERITY = {"log_only": 0, "monitor": 1, "schedule_maintenance": 2, "ground_engine": 3}


def rule_action(rul: float, hi: float) -> str:
    """Action from predicted remaining life (cycles) and health index (mean |z|)."""
    if rul <= RUL_GROUND:
        return "ground_engine"
    if rul <= RUL_SCHEDULE:
        return "schedule_maintenance"
    if rul <= RUL_MONITOR or hi > HEALTH_FLAG_Z:
        return "monitor"
    return "log_only"


def guard_action(action: str, confidence: float, rul: float, hi: float) -> tuple:
    """Accept, override or escalate a model decision. Returns (final action, reason)."""
    if rul <= RUL_GROUND and action != "ground_engine":
        return "ground_engine", (f"safety override: predicted RUL {rul:.0f} <= {RUL_GROUND} cycles, "
                                 f"model said {action}")
    if confidence < CONFIDENCE_MIN:
        return "human_review", f"probability {confidence:.2f} < {CONFIDENCE_MIN}: a person decides"
    expected = rule_action(rul, hi)
    if abs(SEVERITY[action] - SEVERITY[expected]) >= 2:
        return "human_review", (f"model chose {action} but the evidence points to {expected}; "
                                f"two levels apart, so a person decides")
    return action, "accepted"
