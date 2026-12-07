from unittest.mock import MagicMock, patch
import pytest
from jev.jev_client import JevClientError, classify_thread_state


def test_jev_client_parses_typed_probabilities():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "message": {
            "content": (
                '{"predicted_state":"degraded","confidence":0.82,'
                '"probabilities":{"normal":0.10,"degraded":0.82,"condition_shift":0.08}}'
            )
        }
    }
    with patch("jev.jev_client.requests.post", return_value=mock_resp):
        res = classify_thread_state({"thread_id": "FD001_u1", "max_abs_z": 3.4})
    assert res.predicted_state == "degraded"
    assert abs(sum(res.probabilities.values()) - 1.0) < 1e-3


def test_jev_client_rejects_prose_or_bad_probabilities():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"message": {"content": "The engine looks fine."}}
    with patch("jev.jev_client.requests.post", return_value=mock_resp):
        with pytest.raises(JevClientError):
            classify_thread_state({"thread_id": "FD001_u1"})


def test_jev_client_rejects_mismatched_argmax_and_missing_keys():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "message": {
            "content": (
                '{"predicted_state":"normal","confidence":0.90,'
                '"probabilities":{"normal":0.10,"degraded":0.85,"condition_shift":0.05}}'
            )
        }
    }
    with patch("jev.jev_client.requests.post", return_value=mock_resp):
        with pytest.raises(JevClientError):
            classify_thread_state({"thread_id": "FD001_u1"})


def test_jev_client_rejects_unreachable_and_bad_sum():
    import requests
    with patch("jev.jev_client.requests.post", side_effect=requests.ConnectionError("down")):
        with pytest.raises(JevClientError):
            classify_thread_state({"thread_id": "FD001_u1"})

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "message": {
            "content": (
                '{"predicted_state":"normal","confidence":0.50,'
                '"probabilities":{"normal":0.50,"degraded":0.10,"condition_shift":0.10}}'
            )
        }
    }
    with patch("jev.jev_client.requests.post", return_value=mock_resp):
        with pytest.raises(JevClientError):
            classify_thread_state({"thread_id": "FD001_u1"})
