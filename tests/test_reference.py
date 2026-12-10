"""Tests for the Python reference model and the KNIME parity check."""
import shutil

import pandas as pd
import pytest

from reference_python.turbofan_reference import run
from tools.compare_knime import compare


@pytest.fixture(scope="module")
def ref_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("ref")
    scores = run("FD002", out)
    return out, scores


def test_rul_model_beats_old_pipeline_by_far(ref_dir):
    _, scores = ref_dir
    assert scores["engines"] == 259
    assert scores["rmse_capped"] < 25            # previous version: 46.7; predict-the-training-mean: 44.9


def test_outputs_have_the_columns_knime_writes(ref_dir):
    out, _ = ref_dir
    assert list(pd.read_csv(out / "fd002_baseline.csv").columns) == ["state", "sensor", "mean", "std"]
    pred = pd.read_csv(out / "fd002_test_predictions.csv")
    assert {"unit_number", "predicted_rul", "true_rul", "health_index", "state"} <= set(pred.columns)
    assert sorted(pd.read_csv(out / "fd002_baseline.csv")["state"].unique()) == [0, 10, 20, 25, 35, 42]


def test_parity_passes_on_identical_outputs(ref_dir, tmp_path):
    out, _ = ref_dir
    knime = tmp_path / "knime"
    shutil.copytree(out, knime)
    assert compare(knime, out).passed


def test_parity_catches_a_wrong_health_index(ref_dir, tmp_path):
    out, _ = ref_dir
    knime = tmp_path / "knime"
    shutil.copytree(out, knime)
    h = pd.read_csv(knime / "fd002_test_health.csv")
    h.loc[0, "health_index"] += 0.5
    h.to_csv(knime / "fd002_test_health.csv", index=False)
    assert not compare(knime, out).passed
