from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from gold_trader.core.models import Order, OrderStatus, OrderType, Side
from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker


class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0
    POSITION_TYPE_BUY = 0
    POSITION_TYPE_SELL = 1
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
    broker._pre_submit_guard = lambda: False
    monkeypatch.setattr(broker, "_prepare_symbol", lambda symbol: None)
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


def test_final_guard_blocks_when_stop_appears_after_order_check(monkeypatch, tmp_path):
    stop_file = tmp_path / "STOP"
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)
    original_order_check = mt5.order_check

    def order_check_then_create_stop(request):
        result = original_order_check(request)
        stop_file.write_text("stop", encoding="utf-8")
        return result

    mt5.order_check = order_check_then_create_stop
    broker._pre_submit_guard = lambda: stop_file.exists()
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.REJECTED
    assert order.submission_attempted is False
    assert len(mt5.checked) == 1
    assert mt5.sent == []


def test_missing_final_guard_fails_closed(monkeypatch):
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)
    broker._pre_submit_guard = None
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.REJECTED
    assert order.submission_attempted is False
    assert mt5.sent == []


def test_final_guard_exception_fails_closed(monkeypatch):
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)

    def broken_guard():
        raise PermissionError("cannot inspect STOP")

    broker._pre_submit_guard = broken_guard
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.REJECTED
    assert order.submission_attempted is False
    assert mt5.sent == []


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
    assert order.submission_attempted is True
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
    assert order.submission_attempted is True


def test_order_send_none_is_unknown_not_rejected(monkeypatch):
    mt5 = FakeMT5(send_result=None)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())
    assert order.status is OrderStatus.UNKNOWN
    assert order.submission_attempted is True
    assert len(mt5.sent) == 1


def test_order_send_exception_is_unknown_not_rejected(monkeypatch):
    mt5 = FakeMT5(send_error=TimeoutError("terminal response timed out"))
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())
    assert order.status is OrderStatus.UNKNOWN
    assert order.submission_attempted is True
    assert len(mt5.sent) == 1


def test_explicit_broker_rejection_is_rejected(monkeypatch):
    result = SimpleNamespace(retcode=FakeMT5.TRADE_RETCODE_REJECT, price=0.0, volume=0.0)
    mt5 = FakeMT5(send_result=result)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())
    assert order.status is OrderStatus.REJECTED
    assert order.submission_attempted is True
    assert len(mt5.sent) == 1


def test_unknown_broker_retcode_remains_unknown(monkeypatch):
    result = SimpleNamespace(retcode=10999, price=0.0, volume=0.0)
    mt5 = FakeMT5(send_result=result)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())

    assert order.status is OrderStatus.UNKNOWN
    assert order.submission_attempted is True
    assert len(mt5.sent) == 1


def test_success_retcode_without_broker_ids_remains_unknown(monkeypatch):
    result = SimpleNamespace(
        retcode=FakeMT5.TRADE_RETCODE_DONE,
        price=2501.2, volume=0.01, order=0, deal=0
    )
    mt5 = FakeMT5(send_result=result)
    broker = make_broker(monkeypatch, mt5)
    order = broker.place_order(make_order())
    assert order.status is OrderStatus.UNKNOWN
    assert order.submission_attempted is True
    assert len(mt5.sent) == 1


def test_positions_none_is_query_failure_not_empty_positions(monkeypatch):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: None
    mt5.last_error = lambda: (-1, "connection lost")
    broker = make_broker(monkeypatch, mt5)
    with pytest.raises(RuntimeError, match="positions query unavailable"):
        broker.get_positions()



def _position_row(**overrides):
    values = {
        "symbol": "XAUUSDm",
        "type": FakeMT5.POSITION_TYPE_BUY,
        "volume": 0.02,
        "price_open": 2500.5,
        "time": 1760000000,
        "sl": 0.0,
        "tp": 0.0,
        "profit": -1.25,
        "ticket": 12345,
        "identifier": 67890,
        "magic": 88001,
    }
    values.update(overrides)
    return type("PositionRow", (), values)()


def test_get_positions_maps_buy_and_sell_records(monkeypatch):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: [
        _position_row(),
        _position_row(
            type=FakeMT5.POSITION_TYPE_SELL,
            ticket=12346,
            identifier=67891,
        ),
    ]
    broker = make_broker(monkeypatch, mt5)

    positions = broker.get_positions()

    assert len(positions) == 2
    assert positions[0].side == Side.BUY
    assert positions[1].side == Side.SELL
    assert positions[0].symbol == "XAUUSDm"
    assert positions[0].quantity == 0.02
    assert positions[0].entry_price == 2500.5
    assert positions[0].entry_time.tzinfo is not None
    assert positions[0].stop_loss is None
    assert positions[0].take_profit is None
    assert positions[0].unrealized_pnl == -1.25
    assert positions[0].ticket == "12345"
    assert positions[0].identifier == "67890"
    assert positions[0].magic == 88001


def test_get_positions_rejects_future_timestamp(monkeypatch):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: [
        _position_row(time=datetime.now(timezone.utc).timestamp() + 31)
    ]
    broker = make_broker(monkeypatch, mt5)

    with pytest.raises(RuntimeError, match="future-dated position timestamp"):
        broker.get_positions()


def test_get_positions_rejects_unknown_position_type(monkeypatch):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: [_position_row(type=99)]
    broker = make_broker(monkeypatch, mt5)

    with pytest.raises(RuntimeError, match="unknown position type"):
        broker.get_positions()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("symbol", ""),
        ("volume", 0),
        ("volume", float("nan")),
        ("price_open", -1),
        ("price_open", float("inf")),
        ("time", float("nan")),
        ("time", 1e100),
        ("sl", -1),
        ("tp", float("nan")),
        ("profit", float("inf")),
        ("ticket", "not-a-ticket"),
        ("identifier", -5),
        ("magic", -1),
        ("magic", "invalid"),
    ],
)
def test_get_positions_rejects_malformed_position_fields(
    monkeypatch, field, value
):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: [_position_row(**{field: value})]
    broker = make_broker(monkeypatch, mt5)

    with pytest.raises(RuntimeError, match="invalid position|malformed position|position record"):
        broker.get_positions()


def test_submission_snapshot_requires_all_mt5_history_sources(monkeypatch):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: []
    mt5.orders_get = lambda: []
    mt5.history_deals_get = lambda since, until: []
    mt5.history_orders_get = lambda since, until: None
    mt5.last_error = lambda: (-1, "history unavailable")
    broker = make_broker(monkeypatch, mt5)
    with pytest.raises(RuntimeError, match="order history unavailable"):
        broker.get_submission_snapshot(datetime.now(timezone.utc))


def test_submission_snapshot_success_filters_and_preserves_evidence(monkeypatch):
    mt5 = FakeMT5()
    mt5.DEAL_ENTRY_IN = 0
    mt5.DEAL_ENTRY_OUT = 1
    mt5.DEAL_ENTRY_INOUT = 2
    position = SimpleNamespace(
        ticket=999, identifier=999, symbol="XAUUSDm", type=0,
        volume=0.01, price_open=2501.2, sl=2490.0, tp=2530.0,
        time=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
        magic=88001, comment="gdr-test-position"
    )
    wrong_position = SimpleNamespace(**{
        **vars(position), "ticket": 1000, "magic": 99999
    })
    opening_deal = SimpleNamespace(
        ticket=888, order=777, position_id=999, entry=0, type=0,
        volume=0.01, price=2501.2, time=1765792800,
        magic=88001, comment="gdr-test-entry", symbol="XAUUSDm"
    )
    reversal_deal = SimpleNamespace(
        **{**vars(opening_deal), "ticket": 889, "entry": 2}
    )
    closing_deal = SimpleNamespace(
        **{**vars(opening_deal), "ticket": 890, "entry": 1}
    )
    wrong_magic_deal = SimpleNamespace(
        **{**vars(opening_deal), "ticket": 891, "magic": 99999}
    )
    wrong_symbol_deal = SimpleNamespace(
        **{**vars(opening_deal), "ticket": 892, "symbol": "EURUSD"}
    )
    order = SimpleNamespace(
        ticket=777, position_id=999, type=0, state=4,
        volume_initial=0.01, volume_current=0.0, price_open=2501.2,
        sl=2490.0, tp=2530.0,
        time_setup=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
        magic=88001, comment="gdr-test-order", symbol="XAUUSDm"
    )
    wrong_magic_order = SimpleNamespace(
        **{**vars(order), "ticket": 778, "magic": 99999}
    )
    wrong_symbol_order = SimpleNamespace(
        **{**vars(order), "ticket": 779, "symbol": "EURUSD"}
    )
    active_order = SimpleNamespace(
        **{**vars(order), "ticket": 780, "state": 1, "comment": "gdr-active-order"}
    )
    wrong_magic_active_order = SimpleNamespace(
        **{**vars(active_order), "ticket": 781, "magic": 99999}
    )
    wrong_symbol_active_order = SimpleNamespace(
        **{**vars(active_order), "ticket": 782, "symbol": "EURUSD"}
    )
    mt5.positions_get = lambda: [position, wrong_position]
    mt5.orders_get = lambda: [
        active_order, wrong_magic_active_order, wrong_symbol_active_order
    ]
    mt5.history_deals_get = lambda since, until: [
        opening_deal, reversal_deal, closing_deal,
        wrong_magic_deal, wrong_symbol_deal
    ]
    mt5.history_orders_get = lambda since, until: [
        order, wrong_magic_order, wrong_symbol_order
    ]
    broker = make_broker(monkeypatch, mt5)
    snapshot = broker.get_submission_snapshot(datetime.now(timezone.utc))
    assert snapshot["account"] == {
        "login": 123456,
        "server": "Exness-MT5Trial9",
        "trade_mode": mt5.ACCOUNT_TRADE_MODE_DEMO,
    }
    assert snapshot["checked_at"]
    assert [row["ticket"] for row in snapshot["active_orders"]] == [780]
    assert snapshot["active_orders"][0]["comment"] == "gdr-active-order"
    assert [row["ticket"] for row in snapshot["positions"]] == [999]
    assert [row["ticket"] for row in snapshot["opening_deals"]] == [888, 889]
    assert [row["ticket"] for row in snapshot["orders"]] == [777]
    deal = snapshot["opening_deals"][0]
    assert deal["order"] == 777
    assert deal["position_id"] == 999
    assert deal["volume"] == 0.01
    assert deal["magic"] == 88001
    assert deal["comment"] == "gdr-test-entry"
    saved_order = snapshot["orders"][0]
    assert saved_order["ticket"] == 777
    assert saved_order["position_id"] == 999
    assert saved_order["volume_initial"] == 0.01
    assert saved_order["magic"] == 88001
    assert saved_order["comment"] == "gdr-test-order"
    assert saved_order["time_setup"] == order.time_setup.isoformat()


@pytest.mark.parametrize(
    "account",
    [
        None,
        SimpleNamespace(login=123456, server="Wrong-Server", trade_mode=0),
        SimpleNamespace(login=999999, server="Exness-MT5Trial9", trade_mode=0),
        SimpleNamespace(login=123456, server="Exness-MT5Trial9", trade_mode=1),
    ],
    ids=["missing-account", "wrong-server", "wrong-login", "non-demo-account"],
)
def test_submission_snapshot_rejects_unverified_account(monkeypatch, account):
    mt5 = FakeMT5()
    mt5.account = account
    mt5.positions_get = lambda: []
    mt5.history_deals_get = lambda since, until: []
    mt5.history_orders_get = lambda since, until: []
    broker = make_broker(monkeypatch, mt5)
    with pytest.raises(RuntimeError, match="account identity could not be verified"):
        broker.get_submission_snapshot(datetime.now(timezone.utc))


@pytest.mark.parametrize(
    ("unavailable_source", "message"),
    [
        ("positions_get", "positions unavailable during reconciliation"),
        ("orders_get", "active orders unavailable during reconciliation"),
        ("history_deals_get", "deal history unavailable during reconciliation"),
        ("history_orders_get", "order history unavailable during reconciliation"),
    ],
)
def test_submission_snapshot_rejects_each_unavailable_evidence_source(
    monkeypatch, unavailable_source, message
):
    mt5 = FakeMT5()
    mt5.positions_get = lambda: []
    mt5.orders_get = lambda: []
    mt5.history_deals_get = lambda since, until: []
    mt5.history_orders_get = lambda since, until: []
    setattr(mt5, unavailable_source, lambda *args: None)
    mt5.last_error = lambda: (-1, "simulated query failure")
    broker = make_broker(monkeypatch, mt5)
    with pytest.raises(RuntimeError, match=message):
        broker.get_submission_snapshot(datetime.now(timezone.utc))

class _ConnectLifecycleMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0

    def __init__(self, *, initialize_result=True, account=None, account_error=None, initialize_error=None, shutdown_error=None):
        self.initialize_result = initialize_result
        self.account = account or SimpleNamespace(
            server="Exness-MT5Trial9", login=123456, trade_mode=0
        )
        self.account_error = account_error
        self.initialize_error = initialize_error
        self.shutdown_error = shutdown_error
        self.shutdown_calls = 0

    def initialize(self, *args):
        if self.initialize_error is not None:
            raise self.initialize_error
        return self.initialize_result

    def shutdown(self):
        self.shutdown_calls += 1
        if self.shutdown_error is not None:
            raise self.shutdown_error
        return True

    def last_error(self):
        return (1, "initialization failed")

    def account_info(self):
        if self.account_error:
            raise self.account_error
        return self.account


def _connect_test_config():
    return ExnessConfig(
        login=123456, password="test-only", server="Exness-MT5Trial9",
        symbol="XAUUSDm", enable_demo_trading=True
    )


def test_connect_shuts_down_when_initialization_raises(monkeypatch):
    original = RuntimeError("initialize exploded")
    mt5 = _ConnectLifecycleMT5(initialize_error=original)
    monkeypatch.setattr(
        ExnessMT5Broker, "_load_package", staticmethod(lambda: mt5)
    )

    with pytest.raises(RuntimeError, match="initialize exploded") as caught:
        ExnessMT5Broker(_connect_test_config())

    assert caught.value is original
    assert mt5.shutdown_calls == 1


def test_connect_preserves_initialization_error_when_shutdown_raises(monkeypatch):
    original = RuntimeError("initialize exploded")
    mt5 = _ConnectLifecycleMT5(
        initialize_error=original,
        shutdown_error=OSError("shutdown exploded"),
    )
    monkeypatch.setattr(
        ExnessMT5Broker, "_load_package", staticmethod(lambda: mt5)
    )

    with pytest.raises(RuntimeError, match="initialize exploded") as caught:
        ExnessMT5Broker(_connect_test_config())

    assert caught.value is original
    assert mt5.shutdown_calls == 1


def test_connect_shuts_down_when_account_info_raises(monkeypatch):
    mt5 = _ConnectLifecycleMT5(
        account_error=RuntimeError("account info exploded")
    )
    monkeypatch.setattr(
        ExnessMT5Broker, "_load_package", staticmethod(lambda: mt5)
    )

    with pytest.raises(RuntimeError, match="account info exploded"):
        ExnessMT5Broker(_connect_test_config())

    assert mt5.shutdown_calls == 1


def test_connect_shuts_down_when_account_property_raises(monkeypatch):
    class RaisingAccount:
        login = 123456
        trade_mode = 0

        @property
        def server(self):
            raise ValueError("server property exploded")

    mt5 = _ConnectLifecycleMT5(account=RaisingAccount())
    monkeypatch.setattr(
        ExnessMT5Broker, "_load_package", staticmethod(lambda: mt5)
    )

    with pytest.raises(ValueError, match="server property exploded"):
        ExnessMT5Broker(_connect_test_config())

    assert mt5.shutdown_calls == 1


def test_connect_shuts_down_when_initialization_fails(monkeypatch):
    mt5 = _ConnectLifecycleMT5(initialize_result=False)
    monkeypatch.setattr(
        ExnessMT5Broker, "_load_package", staticmethod(lambda: mt5)
    )

    with pytest.raises(RuntimeError, match="MT5 did not start"):
        ExnessMT5Broker(_connect_test_config())

    assert mt5.shutdown_calls == 1


@pytest.mark.parametrize(
    ("volume_min", "volume_max", "volume_step"),
    [
        (0.0, 1.0, 0.01),
        (-0.01, 1.0, 0.01),
        (0.01, 0.0, 0.01),
        (0.01, 0.005, 0.01),
        (0.01, 1.0, 0.0),
        (0.01, 1.0, float("nan")),
    ],
)
def test_lots_for_rejects_invalid_broker_volume_specs(
    monkeypatch, volume_min, volume_max, volume_step
):
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)
    monkeypatch.setattr(
        mt5,
        "symbol_info",
        lambda symbol: SimpleNamespace(
            volume_min=volume_min,
            volume_max=volume_max,
            volume_step=volume_step,
            filling_mode=1,
        ),
    )
    assert broker._lots_for("XAUUSDm", 0.10) == 0.0


def test_lots_for_floors_decimal_volume_steps(monkeypatch):
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)
    monkeypatch.setattr(
        mt5,
        "symbol_info",
        lambda symbol: SimpleNamespace(
            volume_min=0.03,
            volume_max=0.30,
            volume_step=0.03,
            filling_mode=1,
        ),
    )
    assert broker._lots_for("XAUUSDm", 0.10) == pytest.approx(0.09)


def test_lots_for_returns_zero_below_broker_minimum(monkeypatch):
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)
    assert broker._lots_for("XAUUSDm", 0.005) == 0.0


def test_lots_for_caps_normalized_volume_at_broker_maximum(monkeypatch):
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)
    monkeypatch.setattr(
        mt5,
        "symbol_info",
        lambda symbol: SimpleNamespace(
            volume_min=0.01,
            volume_max=0.05,
            volume_step=0.01,
            filling_mode=1,
        ),
    )
    assert broker._lots_for("XAUUSDm", 0.08) == pytest.approx(0.05)


def test_order_above_broker_maximum_is_rejected_without_submission(monkeypatch):
    mt5 = FakeMT5()
    broker = make_broker(monkeypatch, mt5)
    monkeypatch.setattr(
        mt5,
        "symbol_info",
        lambda symbol: SimpleNamespace(
            volume_min=0.01,
            volume_max=0.05,
            volume_step=0.01,
            filling_mode=1,
        ),
    )
    order = make_order()
    order.quantity = 0.08
    result = broker.place_order(order)
    assert result.status is OrderStatus.REJECTED
    assert mt5.sent == []

@pytest.mark.parametrize("method", ["get_balance", "get_equity"])
@pytest.mark.parametrize(
    "account",
    [
        None,
        SimpleNamespace(login=123456, server="Wrong-Server", trade_mode=0),
        SimpleNamespace(login=999999, server="Exness-MT5Trial9", trade_mode=0),
        SimpleNamespace(login=123456, server="Exness-MT5Trial9", trade_mode=1),
    ],
    ids=["missing", "wrong-server", "wrong-login", "non-demo"],
)
def test_account_value_reads_require_verified_demo_identity(monkeypatch, method, account):
    mt5 = FakeMT5()
    mt5.account = account
    if account is not None:
        account.balance = 500.0
        account.equity = 500.0
    broker = make_broker(monkeypatch, mt5)
    with pytest.raises(RuntimeError):
        getattr(broker, method)()
    assert not mt5.sent
@pytest.mark.parametrize(
    ("method", "field"),
    [("get_balance", "balance"), ("get_equity", "equity")],
)
@pytest.mark.parametrize(
    "value",
    [None, True, "500", -1.0, float("nan"), float("inf")],
    ids=["missing", "bool", "string", "negative", "nan", "infinity"],
)
def test_account_value_reads_reject_invalid_values(monkeypatch, method, field, value):
    mt5 = FakeMT5()
    setattr(mt5.account, field, value)
    broker = make_broker(monkeypatch, mt5)
    with pytest.raises(RuntimeError):
        getattr(broker, method)()
@pytest.mark.parametrize(
    ("method", "field"),
    [("get_balance", "balance"), ("get_equity", "equity")],
)
def test_account_value_reads_accept_verified_numeric_values(monkeypatch, method, field):
    mt5 = FakeMT5()
    setattr(mt5.account, field, 500.0)
    broker = make_broker(monkeypatch, mt5)
    assert getattr(broker, method)() == 500.0
