from scripts.exness_recovery import reconcile_unresolved_attempts

ACCOUNT = {"server": "Exness-MT5Trial9", "login": 123456, "trade_mode": "DEMO"}
ATTEMPT = {
    "bar_timestamp": "2026-12-10T10:00:00+00:00",
    "client_order_id": "rsi-test-001",
    "request_comment": "gdr-rsi-test-001",
    "symbol": "XAUUSDm",
    "side": "BUY",
    "requested_lots": 0.01,
}
ORDER_TYPES = {"BUY": 0, "SELL": 1}
ORDER_STATES = {"FILLED": 4, "PARTIAL": 3, "CANCELED": 2, "EXPIRED": 6, "REJECTED": 5}


def evidence(state=4, volume=0.01, duplicate=False):
    order = {
        "ticket": 777,
        "comment": ATTEMPT["request_comment"],
        "symbol": "XAUUSDm",
        "magic": 88001,
        "type": 0,
        "state": state,
        "position_id": 999,
        "volume_initial": 0.01,
        "volume_current": 0.0,
    }
    orders = [order, dict(order)] if duplicate else [order]
    deals = [] if state in (2, 5, 6) else [{
        "ticket": 888,
        "order": 777,
        "position_id": 999,
        "symbol": "XAUUSDm",
        "magic": 88001,
        "type": 0,
        "entry": 0,
        "volume": volume,
    }]
    return {
        "complete": True,
        "account": dict(ACCOUNT),
        "orders": orders,
        "deals": deals,
        "active_orders": [],
        "positions": [],
    }


def recover(data, attempts=None):
    return reconcile_unresolved_attempts(
        [ATTEMPT] if attempts is None else attempts,
        data,
        ACCOUNT,
        88001,
        ORDER_TYPES,
        ORDER_STATES,
        (0, 2),
        checked_at="2026-12-10T12:00:00+00:00",
    )


def test_filled_attempt_creates_complete_resolution_event():
    result = recover(evidence())
    assert result["unresolved"] == []
    assert len(result["resolved_events"]) == 1
    event = result["resolved_events"][0]
    assert event["event"] == "submission_resolved"
    assert event["status"] == "FILLED"
    assert event["bar_timestamp"] == ATTEMPT["bar_timestamp"]
    assert event["client_order_id"] == ATTEMPT["client_order_id"]
    assert event["order_id"] == "777"
    assert event["deal_id"] == "888"
    assert event["position_id"] == "999"
    assert event["filled_lots"] == 0.01
    assert event["timestamp"] == "2026-12-10T12:00:00+00:00"


def test_partial_attempt_remains_unresolved_without_resolution_event():
    result = recover(evidence(state=3))
    assert result["resolved_events"] == []
    assert len(result["unresolved"]) == 1
    assert result["unresolved"][0]["client_order_id"] == ATTEMPT["client_order_id"]


def test_rejected_attempt_creates_resolution_event():
    result = recover(evidence(state=5))
    assert len(result["resolved_events"]) == 1
    assert result["resolved_events"][0]["status"] == "REJECTED"
    assert result["unresolved"] == []


def test_duplicate_broker_orders_remain_unresolved():
    result = recover(evidence(duplicate=True))
    assert result["resolved_events"] == []
    assert len(result["unresolved"]) == 1


def test_volume_mismatch_remains_unresolved():
    result = recover(evidence(volume=0.02))
    assert result["resolved_events"] == []
    assert len(result["unresolved"]) == 1
def test_terminal_order_with_linked_opening_deal_creates_no_resolution():
    data = evidence()
    data["orders"][0]["state"] = ORDER_STATES["REJECTED"]
    result = recover(data)
    assert result["resolved_events"] == []
    assert len(result["unresolved"]) == 1
def test_multiple_opening_deals_create_complete_fill_resolution():
    data = evidence()
    data["deals"] = [
        dict(data["deals"][0], ticket=888, volume=0.004),
        dict(data["deals"][0], ticket=889, volume=0.006),
    ]
    result = recover(data)
    assert result["unresolved"] == []
    assert len(result["resolved_events"]) == 1
    event = result["resolved_events"][0]
    assert event["status"] == "FILLED"
    assert event["deal_id"] == "888,889"
    assert event["filled_lots"] == 0.01
def test_multiple_opening_deals_with_conflicting_positions_do_not_resolve():
    data = evidence()
    data["deals"] = [
        dict(data["deals"][0], ticket=888, volume=0.005, position_id=999),
        dict(data["deals"][0], ticket=889, volume=0.005, position_id=1000),
    ]
    result = recover(data)
    assert result["resolved_events"] == []
    assert len(result["unresolved"]) == 1
def test_duplicate_attempts_are_not_silently_resolved_twice():
    duplicate_attempts = [dict(ATTEMPT), dict(ATTEMPT)]
    result = recover(evidence(), attempts=duplicate_attempts)
    assert result["resolved_events"] == []
    assert len(result["unresolved"]) == 2
