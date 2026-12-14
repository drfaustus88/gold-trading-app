import pytest
from scripts.exness_reconciliation import normalize_mt5_snapshot, reconcile_attempt
ACCOUNT = {"server": "Exness-MT5Trial9", "login": 123456, "trade_mode": "DEMO"}
ATTEMPT = {"bar_timestamp": "2026-12-10T10:00:00+00:00", "client_order_id": "rsi-test-001", "request_comment": "gdr-rsi-test-001", "symbol": "XAUUSDm", "side": "BUY", "requested_lots": 0.01}
ORDER_TYPES = {"BUY": 0, "SELL": 1}
ORDER_STATES = {"FILLED": 4, "PARTIAL": 3, "CANCELED": 2, "EXPIRED": 6, "REJECTED": 5}
def evidence(state=4, volume=0.01, duplicate=False, complete=True):
    order = {"ticket": 777, "comment": ATTEMPT["request_comment"], "symbol": "XAUUSDm", "magic": 88001, "type": 0, "state": state, "position_id": 999}
    orders = [order, dict(order)] if duplicate else [order]
    deals = [] if state in (2, 5, 6) else [{"ticket": 888, "order": 777, "position_id": 999, "symbol": "XAUUSDm", "magic": 88001, "type": 0, "entry": 0, "volume": volume}]
    return {"complete": complete, "account": dict(ACCOUNT), "orders": orders, "deals": deals, "positions": []}

def reconcile(data, expected=ACCOUNT):
    return reconcile_attempt(ATTEMPT, data, expected, 88001, ORDER_TYPES, ORDER_STATES, (0, 2))
def test_filled_order():
    result = reconcile(evidence())
    assert result["status"] == "FILLED"
    assert result["filled_lots"] == pytest.approx(0.01)
    assert result["position_id"] == "999"

def test_rejected_order():
    assert reconcile(evidence(state=5))["status"] == "REJECTED"

def test_partial_order_stays_unresolved():
    assert reconcile(evidence(state=3))["status"] == "UNRESOLVED"
def test_duplicate_orders_stay_unresolved():
    assert reconcile(evidence(duplicate=True))["status"] == "UNRESOLVED"

def test_wrong_account_stays_unresolved():
    assert reconcile(evidence(), dict(ACCOUNT, login=999999))["status"] == "UNRESOLVED"

def test_volume_mismatch_stays_unresolved():
    assert reconcile(evidence(volume=0.02))["status"] == "UNRESOLVED"

def test_incomplete_evidence_stays_unresolved():
    assert reconcile(evidence(complete=False))["status"] == "UNRESOLVED"
def test_snapshot_normalizer_maps_fields():
    snapshot = {"account": {"server": ACCOUNT["server"], "login": ACCOUNT["login"], "trade_mode": 0}, "orders": [{"ticket": 777}], "opening_deals": [{"ticket": 888}], "positions": []}
    result = normalize_mt5_snapshot(snapshot, 0)
    assert result["complete"] is True
    assert result["account"] == ACCOUNT
    assert result["orders"] == snapshot["orders"]
    assert result["deals"] == snapshot["opening_deals"]

def test_snapshot_normalizer_rejects_non_demo():
    snapshot = {"account": {"server": ACCOUNT["server"], "login": ACCOUNT["login"], "trade_mode": 1}, "orders": [], "opening_deals": [], "positions": []}
    with pytest.raises(ValueError):
        normalize_mt5_snapshot(snapshot, 0)
def test_duplicate_deal_ticket_stays_unresolved():
    data = evidence()
    data["deals"].append(dict(data["deals"][0]))
    assert reconcile(data)["status"] == "UNRESOLVED"

def test_duplicate_order_type_constants_stay_unresolved():
    duplicate_types = {"BUY": 0, "SELL": 0}
    result = reconcile_attempt(
        ATTEMPT, evidence(), ACCOUNT, 88001,
        duplicate_types, ORDER_STATES, (0, 2),
    )
    assert result["status"] == "UNRESOLVED"
    assert "order-type mapping" in result["reason"].lower()


def test_boolean_order_type_constant_stays_unresolved():
    invalid_types = {"BUY": 0, "SELL": True}
    result = reconcile_attempt(
        ATTEMPT, evidence(), ACCOUNT, 88001,
        invalid_types, ORDER_STATES, (0, 2),
    )
    assert result["status"] == "UNRESOLVED"
    assert "order-type mapping" in result["reason"].lower()


def test_duplicate_order_state_constants_stay_unresolved():
    duplicate_states = dict(ORDER_STATES, REJECTED=4)
    result = reconcile_attempt(
        ATTEMPT, evidence(), ACCOUNT, 88001,
        ORDER_TYPES, duplicate_states, (0, 2),
    )
    assert result["status"] == "UNRESOLVED"
    assert "order-state mapping" in result["reason"].lower()


def test_boolean_order_state_constant_stays_unresolved():
    invalid_states = dict(ORDER_STATES, FILLED=True)
    result = reconcile_attempt(
        ATTEMPT, evidence(), ACCOUNT, 88001,
        ORDER_TYPES, invalid_states, (0, 2),
    )
    assert result["status"] == "UNRESOLVED"
    assert "order-state mapping" in result["reason"].lower()


def test_filled_order_missing_position_id_stays_unresolved():
    data = evidence()
    del data["orders"][0]["position_id"]
    assert reconcile(data)["status"] == "UNRESOLVED"


def test_order_position_id_mismatch_stays_unresolved():
    data = evidence()
    data["orders"][0]["position_id"] = 123
    assert reconcile(data)["status"] == "UNRESOLVED"
