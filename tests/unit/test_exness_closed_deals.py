from datetime import datetime, timezone
from types import SimpleNamespace

from gold_trader.core.models import Side
from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker


class HistoryMT5:
    DEAL_ENTRY_OUT = 1
    DEAL_ENTRY_OUT_BY = 3
    DEAL_TYPE_BUY = 0
    DEAL_TYPE_SELL = 1

    def __init__(self, rows):
        self.rows = rows

    def history_deals_get(self, start, end):
        assert start.tzinfo is not None
        assert end.tzinfo is not None
        return self.rows

    def last_error(self):
        return "history error"


def make_row(**kwargs):
    values = dict(
        entry=HistoryMT5.DEAL_ENTRY_OUT,
        symbol="XAUUSDm",
        magic=88001,
        type=HistoryMT5.DEAL_TYPE_SELL,
        time=1796724000,
        ticket=1234,
        position_id=555,
        price=2510.5,
        volume=0.01,
        profit=4.0,
        commission=-0.2,
        swap=-0.1,
        fee=0.0,
    )
    values.update(kwargs)
    return SimpleNamespace(**values)


def make_broker(rows):
    broker = ExnessMT5Broker.__new__(ExnessMT5Broker)
    broker.config = ExnessConfig(
        login=123456, password="test-only", server="Exness-MT5Trial9",
        symbol="XAUUSDm", magic=88001
    )
    broker._mt5 = HistoryMT5(rows)
    return broker


def test_closed_deals_returns_net_pnl_and_original_position_id():
    broker = make_broker([make_row()])
    deals = broker.get_closed_deals(datetime(2026, 12, 1, tzinfo=timezone.utc))

    assert len(deals) == 1
    assert deals[0]["deal_id"] == "1234"
    assert deals[0]["position_id"] == "555"
    assert deals[0]["side"] == Side.BUY.value
    assert abs(deals[0]["realized_pnl"] - 3.7) < 1e-9


def test_closed_deals_ignores_other_magic_and_non_closing_deals():
    broker = make_broker([
        make_row(magic=99999),
        make_row(entry=0),
        make_row(symbol="EURUSD"),
    ])
    assert broker.get_closed_deals(datetime(2026, 12, 1, tzinfo=timezone.utc)) == []


def test_closed_deals_rejects_naive_datetime():
    broker = make_broker([])
    try:
        broker.get_closed_deals(datetime(2026, 12, 1))
    except ValueError as exc:
        assert "timezone-aware" in str(exc)
    else:
        raise AssertionError("naive datetime should be rejected")
