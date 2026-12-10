"""Tests for engine/loaders.py: the data the whole project stands on."""
import numpy as np
import pytest

from engine.loaders import load_cmapss, load_rul_truth, load_bearing_windows
from config import CMAPSS_COLUMNS


def test_fd002_train_shape_matches_nasa():
    df = load_cmapss("FD002", "train")
    assert list(df.columns) == CMAPSS_COLUMNS
    assert len(df) == 53_759
    assert df["unit_number"].nunique() == 260


def test_rul_truth_has_one_value_per_test_engine():
    test = load_cmapss("FD002", "test")
    truth = load_rul_truth("FD002")
    assert len(truth) == test["unit_number"].nunique() == 259


def test_unknown_dataset_is_a_clear_error():
    with pytest.raises(FileNotFoundError, match="download_data.py"):
        load_cmapss("FD999", "train")


def test_bearing_windows_cover_four_healthy_load_states():
    X, meta = load_bearing_windows()
    assert X.shape[1] == 4096 and len(X) == len(meta)
    assert sorted(meta.loc[meta.label == "normal", "load"].unique()) == [0, 1, 2, 3]
    assert set(meta.label) == {"normal", "ball", "inner_race"}


def test_normal_load2_is_not_a_copy_of_load1():
    # CWRU Normal_2.mat holds two recordings; the wrong one is identical to Normal_1.
    X, meta = load_bearing_windows()
    w1 = X[(meta.label == "normal").values & (meta.load == 1).values][0]
    w2 = X[(meta.label == "normal").values & (meta.load == 2).values][0]
    assert not np.allclose(w1, w2)
