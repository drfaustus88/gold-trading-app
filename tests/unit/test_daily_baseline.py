from datetime import date
import json

import pytest

from scripts.set_daily_baseline import create_baseline


def test_create_baseline_writes_equity_and_date_once(tmp_path):
    path = tmp_path / "data" / "daily_equity.json"
    create_baseline(500.0, path, date(2026, 12, 8))

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved == {"date": "2026-12-08", "equity": 500.0}


def test_create_baseline_refuses_to_overwrite_existing_file(tmp_path):
    path = tmp_path / "daily_equity.json"
    path.write_text('{"date":"2026-12-08","equity":500.0}', encoding="utf-8")

    with pytest.raises(FileExistsError):
        create_baseline(490.0, path, date(2026, 12, 8))

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["equity"] == 500.0


@pytest.mark.parametrize("equity", [0, -1, float("nan"), float("inf"), True])
def test_create_baseline_rejects_invalid_equity(tmp_path, equity):
    with pytest.raises((TypeError, ValueError)):
        create_baseline(equity, tmp_path / "daily_equity.json")
