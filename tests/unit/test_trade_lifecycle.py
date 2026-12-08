import json
from datetime import datetime, timezone

from scripts.exness_auto import record_account_snapshot, record_closed_deals


class FakeLifecycleBroker:
    def __init__(self):
        self.deals = [{
            "deal_id": "D-100",
            "position_id": "P-20",
            "timestamp": "2026-12-08T10:30:00+00:00",
            "symbol": "XAUUSDm",
            "side": "buy",
            "price": 2510.5,
            "lots": 0.01,
            "realized_pnl": 3.7,
            "profit": 4.0,
            "commission": -0.2,
            "swap": -0.1,
            "fee": 0.0,
        }]
        self.balance = 503.7
        self.equity = 503.7

    def get_closed_deals(self, since):
        assert since.tzinfo is not None
        return self.deals

    def get_balance(self):
        return self.balance

    def get_equity(self):
        return self.equity


def test_record_closed_deals_deduplicates_by_deal_ticket(tmp_path):
    broker = FakeLifecycleBroker()
    journal = tmp_path / "trade_events.jsonl"

    assert record_closed_deals(broker, journal) == 1
    assert record_closed_deals(broker, journal) == 0

    rows = [json.loads(line) for line in journal.read_text().splitlines()]
    assert len(rows) == 1
    assert rows[0]["event"] == "close"
    assert rows[0]["realized_pnl"] == 3.7


def test_account_snapshot_is_recorded_once_per_closed_bar(tmp_path, monkeypatch):
    broker = FakeLifecycleBroker()
    journal = tmp_path / "account_snapshots.jsonl"
    monkeypatch.setattr(
        "scripts.exness_auto.load_daily_start_equity",
        lambda: 500.0,
    )
    stamp = "2026-12-08T10:00:00+00:00"

    record_account_snapshot(broker, stamp, journal)
    broker.equity = 499.0
    record_account_snapshot(broker, stamp, journal)

    rows = [json.loads(line) for line in journal.read_text().splitlines()]
    assert len(rows) == 1
    assert rows[0]["balance"] == 503.7
    assert rows[0]["equity"] == 503.7
    assert rows[0]["daily_drawdown_pct"] == 0.0
