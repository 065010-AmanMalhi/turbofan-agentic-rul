"""
engine/strategy.py
------------------
The hard rule that decides z-score or FFT. The Method Selector agent asks the decision
model first; this rule is the code guard that the final decision must agree with.

Function
- select_method(periodicity, window) -> MethodDecision(method, reason, periodicity, window)

The rule (values in config.py)
- FFT    if periodicity >= 0.25 AND at least 256 samples per window
- z-score otherwise
Measured on the real data (stream medians): turbofan engines 0.10 to 0.15, bearing vibration 0.70.
Single engine sensor series can reach 0.35, which is why the Profiler passes the stream
median, not one series, into this rule.
"""

from dataclasses import dataclass

from config import FFT_MIN_WINDOW, PERIODICITY_FFT_MIN


@dataclass
class MethodDecision:
    method: str          # "fft" or "zscore"
    reason: str          # one sentence, written into the agent's md file
    periodicity: float
    window: int


def select_method(periodicity: float, window: int) -> MethodDecision:
    """Apply the z-score vs FFT rule and explain the outcome in one sentence."""
    periodic = periodicity >= PERIODICITY_FFT_MIN
    long_enough = window >= FFT_MIN_WINDOW
    if periodic and long_enough:
        reason = (f"periodicity {periodicity:.2f} >= {PERIODICITY_FFT_MIN} and {window} samples "
                  f">= {FFT_MIN_WINDOW}: the signal repeats, so its frequencies carry the information (FFT).")
        return MethodDecision("fft", reason, periodicity, window)
    if not periodic:
        reason = (f"periodicity {periodicity:.2f} < {PERIODICITY_FFT_MIN}: the signal does not repeat; "
                  f"it drifts, so deviation from its normal level is the information (z-score).")
    else:
        reason = (f"only {window} samples < {FFT_MIN_WINDOW}: too few for a usable frequency "
                  f"breakdown, so z-score is used.")
    return MethodDecision("zscore", reason, periodicity, window)
