from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from gold_trader.core.models import Order, OrderStatus, OrderType, Side
from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker


class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0
    TRADE_ACTION_DEAL = 1
    ORDER_TYPE_BUY = 0
    ORDER_TYPE_SELL = 1
    ORDER_TIME_GTC = 0
    ORDER_FILLING_FOK = 0
    ORDER_FILLING_IOC = 1
    ORDER_FILLING_RETURN = 2
    TRADE_RETCODE_DONE = 10009
    TRADE_RETCODE_DONE_PARTIAL = 10010
    TRADE_RETCODE_REJECT = 10006

    def __init__(self, *, login=123456, server="Exness-MT5Trial9",
                 check_retcode=0, send_result="default", send_error=None):
        self.account = SimpleNamespace(
            login=login, server=server, trade_mode=self.ACCOUNT_TRADE_MODE_DEMO
        )
        self.check_retcode = check_retcode
        self.send_result = (SimpleNamespace(
            retcode=self.TRADE_RETCODE_DONE, price=2501.2, volume=0.01,
            order=777, deal=888, position=999
        ) if send_result == "default" else send_result)
        self.send_error = send_error
        self.sent = []
        self.checked = []

    def account_info(self):
        return self.account

    def symbol_info_tick(self, symbol):
        return SimpleNamespace(bid=2501.0, ask=2501.2)

    def order_check(self, request):
        self.checked.append(request)
        return SimpleNamespace(retcode=self.check_retcode)

    def order_send(self, request):
        self.sent.append(request)
        if self.send_error:
            raise self.send_error
        return self.send_result

    def symbol_info(self, symbol):
        return SimpleNamespace(volume_min=0.01, volume_max=100.0,
                               volume_step=0.01, filling_mode=1)


def make_broker(monkeypatch, mt5):
    broker = ExnessMT5Broker.__new__(ExnessMT5Broker)
    broker.config = ExnessConfig(
        login=123456, password="test-only", server="Exness-MT5Trial9",
        symbol="XAUUSDm", enable_demo_trading=True
    )
    broker._mt5 = mt5
    monkeypatch.setattr(broker, "_prepare_symbol", lambda symbol: None)
    monkeypatch.setattr(broker, "_lots_for", lambda symbol, lots: lots)
    monkeypatch.setattr(broker, "_filling", lambda symbol: mt5.ORDER_FILLING_FOK)
    return broker


def make_order():
    return Order(
        id="unit-test-order", symbol="XAUUSDm", side=Side.BUY,
        quantity=0.01, order_type=OrderType.MARKET,
        stop_price=2490.0, limit_price=2530.0,
        created_at=datetime.now(timezone.utc)
    )


def test_demo_order_is_submitted_after_account_and_order_check(monkeypatch):
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.FILLED
    assert order.id == "777"
    assert order.filled_price == pytest.approx(2501.2)
    assert order.quantity == pytest.approx(0.01)
    assert order.deal_id == "888"
    assert order.position_id == "999"
    assert len(mt5.checked) == 1
    assert len(mt5.sent) == 1
    assert mt5.sent[0]["sl"] == 2490.0
    assert mt5.sent[0]["tp"] == 2530.0


def test_wrong_configured_login_rejects_without_order_send(monkeypatch):
    mt5 = FakeMT5(login=999999)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.REJECTED
    assert mt5.checked == []
    assert mt5.sent == []


def test_order_check_failure_rejects_without_order_send(monkeypatch):
    mt5 = FakeMT5(check_retcode=10030)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.REJECTED
    assert len(mt5.checked) == 1
    assert mt5.sent == []


def test_partial_fill_records_actual_volume(monkeypatch):
    partial = SimpleNamespace(
        retcode=FakeMT5.TRADE_RETCODE_DONE_PARTIAL,
        price=2501.1, volume=0.005, order=779, deal=889
    )
    mt5 = FakeMT5(send_result=partial)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.PARTIALLY_FILLED
    assert order.quantity == pytest.approx(0.005)
    assert order.filled_price == pytest.approx(2501.1)


@pytest.mark.parametrize(
    "price,volume",
    [(0.0, 0.01), (2501.2, 0.0), (2501.2, 0.02)],
)
def test_invalid_mt5_fill_details_are_not_recorded(monkeypatch, price, volume):
    result = SimpleNamespace(
        retcode=FakeMT5.TRADE_RETCODE_DONE,
        price=price, volume=volume, order=780, deal=890
    )
    mt5 = FakeMT5(send_result=result)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.UNKNOWN



def test_order_send_none_is_unknown_not_rejected(monkeypatch):
    mt5 = FakeMT5(send_result=None)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())
    assert order.status is OrderStatus.UNKNOWN
    assert len(mt5.sent) == 1


def test_order_send_exception_is_unknown_not_rejected(monkeypatch):
    mt5 = FakeMT5(send_error=TimeoutError("terminal response timed out"))
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())
    assert order.status is OrderStatus.UNKNOWN
    assert len(mt5.sent) == 1


def test_explicit_broker_rejection_is_rejected(monkeypatch):
    result = SimpleNamespace(retcode=FakeMT5.TRADE_RETCODE_REJECT, price=0.0, volume=0.0)
    mt5 = FakeMT5(send_result=result)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())
    assert order.status is OrderStatus.REJECTED


def test_success_retcode_without_broker_ids_remains_unknown(monkeypatch):
    result = SimpleNamespace(
        retcode=FakeMT5.TRADE_RETCODE_DONE,
        price=2501.2, volume=0.01, order=0, deal=0
    )
    mt5 = FakeMT5(send_result=result)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())
    assert order.status is OrderStatus.UNKNOWN


def test_positions_none_is_query_failure_not_empty_positions(monkeypatch):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: None
    mt5.last_error = lambda: (-1, "connection lost")
    broker = make_broker(monkeypatch, mt5)
    with pytest.raises(RuntimeError, match="positions query unavailable"):
        broker.get_positions()


def test_submission_snapshot_requires_all_mt5_history_sources(monkeypatch):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: []
    mt5.history_deals_get = lambda since, until: []
    mt5.history_orders_get = lambda since, until: None
    mt5.last_error = lambda: (-1, "history unavailable")
    broker = make_broker(monkeypatch, mt5)
    with pytest.raises(RuntimeError, match="order history unavailable"):
        broker.get_submission_snapshot(datetime.now(timezone.utc))
