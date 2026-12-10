"""Tests for the report and dashboard tools (tools/make_report_figures.py, tools/build_dashboard.py)."""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build_dashboard  # noqa: E402
import make_report_figures as mrf  # noqa: E402


def test_true_life_bands_cover_every_value():
    assert mrf.band_of(0) == "0–15 (critical)"
    assert mrf.band_of(15) == "0–15 (critical)"
    assert mrf.band_of(16) == "16–40"
    assert mrf.band_of(80) == "41–80"
    assert mrf.band_of(500) == "over 80"


def test_lead_time_counts_cycles_before_failure_from_first_alarm():
    # one engine of 20 cycles whose health index jumps above 1.5 at cycle 11
    hi = [0.8] * 10 + [3.0] * 10
    train = pd.DataFrame({"unit_number": 1, "time_in_cycles": range(1, 21), "hi": hi, "hi_global": [0.8] * 20})
    train["cycles_to_failure"] = 20 - train["time_in_cycles"]
    lt = mrf.lead_times(train, 1.5)
    # the 5-cycle mean first exceeds 1.5 at cycle 12 (mean of 0.8,0.8,0.8,3,3 = 1.68), 8 cycles before failure
    assert lt.loc[0, "state_aware"] == 8
    assert lt.loc[0, "states_ignored"] is None or pd.isna(lt.loc[0, "states_ignored"])


def test_dashboard_embeds_every_decision(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    decisions = {"run_id": "test", "scores": {}, "n8n": {"payload_orders": 1},
                 "decisions": [{"stream": "s", "unit": "u1", "proposed": "monitor", "final_action": "monitor",
                                "guard": "accepted"}]}
    (run / "decisions.json").write_text(json.dumps(decisions))
    (run / "00_run_summary.md").write_text("# Run summary\n- ok\n")
    out = build_dashboard.build(run)
    html = out.read_text(encoding="utf-8")
    assert '"unit": "u1"' in html and "Run summary" in html
