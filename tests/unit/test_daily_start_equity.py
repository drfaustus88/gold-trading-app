import json
from datetime import date
import pytest
from scripts.exness_auto import load_daily_start_equity
def test_loads_valid_baseline_for_today(tmp_path):
    path = tmp_path / "daily_equity.json"
    path.write_text(json.dumps({"date": date.today().isoformat(), "equity": 500.0}))
    assert load_daily_start_equity(path) == 500.0
def test_rejects_missing_baseline(tmp_path):
    with pytest.raises(RuntimeError, match="missing or unreadable"):
        load_daily_start_equity(tmp_path / "missing.json")
def test_rejects_malformed_json(tmp_path):
    path = tmp_path / "daily_equity.json"
    path.write_text("{invalid json")
    with pytest.raises(RuntimeError, match="missing or unreadable"):
        load_daily_start_equity(path)
def test_rejects_stale_baseline_date(tmp_path):
    path = tmp_path / "daily_equity.json"
    path.write_text(json.dumps({"date": "2000-01-01", "equity": 500.0}))
    with pytest.raises(RuntimeError, match="not dated for today"):
        load_daily_start_equity(path)
@pytest.mark.parametrize("payload", [[], None, "invalid", 500])
def test_rejects_non_dictionary_baseline(tmp_path, payload):
    path = tmp_path / "daily_equity.json"
    path.write_text(json.dumps(payload))
    with pytest.raises(RuntimeError, match="not dated for today"):
        load_daily_start_equity(path)
def test_rejects_missing_equity(tmp_path):
    path = tmp_path / "daily_equity.json"
    path.write_text(json.dumps({"date": date.today().isoformat()}))
    with pytest.raises(RuntimeError, match="must be a number"):
        load_daily_start_equity(path)
@pytest.mark.parametrize(
    "equity",
    [True, False, "500", 0, -1, float("nan"), float("inf"), -float("inf")],
)
def test_rejects_invalid_equity(tmp_path, equity):
    path = tmp_path / "daily_equity.json"
    path.write_text(
        json.dumps({"date": date.today().isoformat(), "equity": equity})
    )
    with pytest.raises(RuntimeError):
        load_daily_start_equity(path)
