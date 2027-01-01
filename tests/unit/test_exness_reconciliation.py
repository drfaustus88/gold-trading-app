from datetime import datetime, timedelta, timezone

import pytest
from scripts.exness_reconciliation import normalize_mt5_snapshot, reconcile_attempt
ACCOUNT = {"server": "Exness-MT5Trial9", "login": 123456, "trade_mode": "DEMO"}
ATTEMPT = {"bar_timestamp": "2026-12-10T10:00:00+00:00", "client_order_id": "rsi-test-001", "request_comment": "gdr-rsi-test-001", "symbol": "XAUUSDm", "side": "BUY", "requested_lots": 0.01}
ORDER_TYPES = {"BUY": 0, "SELL": 1}
ORDER_STATES = {"FILLED": 4, "PARTIAL": 3, "CANCELED": 2, "EXPIRED": 6, "REJECTED": 5}
def evidence(state=4, volume=0.01, duplicate=False, complete=True):
    order = {"ticket": 777, "comment": ATTEMPT["request_comment"], "symbol": "XAUUSDm", "magic": 88001, "type": 0, "state": state, "position_id": 999, "volume_initial": 0.01, "volume_current": 0.0}
    orders = [order, dict(order)] if duplicate else [order]
    deals = [] if state in (2, 5, 6) else [{"ticket": 888, "order": 777, "position_id": 999, "symbol": "XAUUSDm", "magic": 88001, "type": 0, "entry": 0, "volume": volume}]
    return {"complete": complete, "account": dict(ACCOUNT), "orders": orders, "active_orders": [], "deals": deals, "positions": []}

def reconcile(data, expected=ACCOUNT):
    return reconcile_attempt(ATTEMPT, data, expected, 88001, ORDER_TYPES, ORDER_STATES, (0, 2))
def test_filled_order():
    result = reconcile(evidence())
    assert result["status"] == "FILLED"
    assert result["filled_lots"] == pytest.approx(0.01)
    assert result["position_id"] == "999"
@pytest.mark.parametrize("value", [None, 0.02, 0, -0.01, True, float("nan")])
def test_invalid_initial_order_volume_stays_unresolved(value):
    data = evidence()
    data["orders"][0]["volume_initial"] = value
    assert reconcile(data)["status"] == "UNRESOLVED"
@pytest.mark.parametrize("value", [None, 0.01, -0.01, True, float("nan"), float("inf")])
def test_invalid_remaining_order_volume_stays_unresolved(value):
    data = evidence()
    data["orders"][0]["volume_current"] = value
    assert reconcile(data)["status"] == "UNRESOLVED"

def test_rejected_order():
    assert reconcile(evidence(state=5))["status"] == "REJECTED"

def test_partial_order_stays_unresolved():
    assert reconcile(evidence(state=3))["status"] == "UNRESOLVED"
def test_duplicate_orders_stay_unresolved():
    assert reconcile(evidence(duplicate=True))["status"] == "UNRESOLVED"

def test_wrong_account_stays_unresolved():
    assert reconcile(evidence(), dict(ACCOUNT, login=999999))["status"] == "UNRESOLVED"

@pytest.mark.parametrize("login", [True, False, 0, -1, "123456", None])
def test_invalid_observed_broker_login_stays_unresolved(login):
    data = evidence()
    data["account"]["login"] = login
    assert reconcile(data)["status"] == "UNRESOLVED"

def test_volume_mismatch_stays_unresolved():
    assert reconcile(evidence(volume=0.02))["status"] == "UNRESOLVED"

def test_incomplete_evidence_stays_unresolved():
    assert reconcile(evidence(complete=False))["status"] == "UNRESOLVED"
def test_snapshot_normalizer_maps_fields():
    now = datetime.now(timezone.utc)
    snapshot = {"account": {"server": ACCOUNT["server"], "login": ACCOUNT["login"], "trade_mode": 0}, "checked_at": now.isoformat(), "orders": [{"ticket": 777}], "active_orders": [{"ticket": 779}], "opening_deals": [{"ticket": 888}], "positions": []}
    result = normalize_mt5_snapshot(snapshot, 0, now=now)
    assert result["complete"] is True
    assert result["account"] == ACCOUNT
    assert result["orders"] == snapshot["orders"]
    assert result["active_orders"] == snapshot["active_orders"]
    assert result["deals"] == snapshot["opening_deals"]

@pytest.mark.parametrize("login", [True, False, 0, -1, "123456", None])
def test_snapshot_normalizer_rejects_invalid_login(login):
    now = datetime.now(timezone.utc)
    snapshot = {
        "account": {"server": ACCOUNT["server"], "login": login, "trade_mode": 0},
        "checked_at": now.isoformat(),
        "orders": [], "active_orders": [],
        "opening_deals": [],
        "positions": [],
    }
    with pytest.raises(ValueError, match="login"):
        normalize_mt5_snapshot(snapshot, 0, now=now)

@pytest.mark.parametrize("active_orders", [None, (), {}])
def test_snapshot_normalizer_rejects_missing_or_invalid_active_orders(active_orders):
    now = datetime.now(timezone.utc)
    snapshot = {
        "account": {"server": ACCOUNT["server"], "login": ACCOUNT["login"], "trade_mode": 0},
        "checked_at": now.isoformat(),
        "orders": [],
        "active_orders": active_orders,
        "opening_deals": [],
        "positions": [],
    }
    with pytest.raises(ValueError, match="active_orders"):
        normalize_mt5_snapshot(snapshot, 0, now=now)

@pytest.mark.parametrize("server", [None, "", "   ", 123])
def test_snapshot_normalizer_rejects_invalid_server(server):
    now = datetime.now(timezone.utc)
    snapshot = {
        "account": {"server": server, "login": ACCOUNT["login"], "trade_mode": 0},
        "checked_at": now.isoformat(),
        "orders": [], "active_orders": [],
        "opening_deals": [],
        "positions": [],
    }
    with pytest.raises(ValueError, match="server"):
        normalize_mt5_snapshot(snapshot, 0, now=now)

@pytest.mark.parametrize("checked_at", [None, "", "not-a-date", "2026-12-14T10:00:00"])
def test_snapshot_normalizer_rejects_missing_invalid_or_naive_timestamp(checked_at):
    now = datetime.now(timezone.utc)
    snapshot = {"account": {"server": ACCOUNT["server"], "login": ACCOUNT["login"], "trade_mode": 0}, "checked_at": checked_at, "orders": [], "active_orders": [], "opening_deals": [], "positions": []}
    with pytest.raises(ValueError):
        normalize_mt5_snapshot(snapshot, 0, now=now)
def test_snapshot_normalizer_rejects_stale_timestamp():
    now = datetime.now(timezone.utc)
    snapshot = {"account": {"server": ACCOUNT["server"], "login": ACCOUNT["login"], "trade_mode": 0}, "checked_at": (now - timedelta(seconds=121)).isoformat(), "orders": [], "active_orders": [], "opening_deals": [], "positions": []}
    with pytest.raises(ValueError, match="stale"):
        normalize_mt5_snapshot(snapshot, 0, now=now)
def test_snapshot_normalizer_rejects_future_timestamp():
    now = datetime.now(timezone.utc)
    snapshot = {"account": {"server": ACCOUNT["server"], "login": ACCOUNT["login"], "trade_mode": 0}, "checked_at": (now + timedelta(seconds=31)).isoformat(), "orders": [], "active_orders": [], "opening_deals": [], "positions": []}
    with pytest.raises(ValueError, match="future"):
        normalize_mt5_snapshot(snapshot, 0, now=now)
def test_snapshot_normalizer_rejects_non_demo():
    now = datetime.now(timezone.utc)
    snapshot = {"account": {"server": ACCOUNT["server"], "login": ACCOUNT["login"], "trade_mode": 1}, "checked_at": now.isoformat(), "orders": [], "active_orders": [], "opening_deals": [], "positions": []}
    with pytest.raises(ValueError, match="demo trade mode"):
        normalize_mt5_snapshot(snapshot, 0, now=now)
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
@pytest.mark.parametrize("entries", [None, (), [], (0, 0), (0, True), ("IN", "INOUT")])
def test_invalid_opening_deal_entry_mapping_stays_unresolved(entries):
    result = reconcile_attempt(
        ATTEMPT, evidence(), ACCOUNT, 88001,
        ORDER_TYPES, ORDER_STATES, entries,
    )
    assert result["status"] == "UNRESOLVED"
    assert "opening-deal entry mapping" in result["reason"].lower()


def test_filled_order_missing_position_id_stays_unresolved():
    data = evidence()
    del data["orders"][0]["position_id"]
    assert reconcile(data)["status"] == "UNRESOLVED"


def test_order_position_id_mismatch_stays_unresolved():
    data = evidence()
    data["orders"][0]["position_id"] = 123
    assert reconcile(data)["status"] == "UNRESOLVED"
@pytest.mark.parametrize("state", [2, 5, 6])
def test_terminal_order_with_linked_opening_deal_stays_unresolved(state):
    data = evidence(state=4)
    data["orders"][0]["state"] = state
    assert reconcile(data)["status"] == "UNRESOLVED"
def test_multiple_opening_deals_with_matching_total_volume_reconcile():
    data = evidence()
    data["deals"] = [
        dict(data["deals"][0], ticket=888, volume=0.004),
        dict(data["deals"][0], ticket=889, volume=0.006),
    ]
    result = reconcile(data)
    assert result["status"] == "FILLED"
    assert result["filled_lots"] == pytest.approx(0.01)
    assert result["deal_id"] == "888,889"
    assert result["position_id"] == "999"
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("symbol", "OTHER"),
        ("magic", 123),
        ("type", 1),
        ("entry", 1),
    ],
)
def test_linked_opening_deal_conflicting_fields_stay_unresolved(field, value):
    data = evidence()
    data["deals"][0][field] = value
    assert reconcile(data)["status"] == "UNRESOLVED"
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("ticket", None),
        ("ticket", True),
        ("ticket", ""),
        ("position_id", None),
        ("position_id", True),
        ("position_id", ""),
    ],
)
def test_linked_opening_deal_invalid_identifiers_stay_unresolved(field, value):
    data = evidence()
    data["deals"][0][field] = value
    assert reconcile(data)["status"] == "UNRESOLVED"
@pytest.mark.parametrize(
    "volume",
    [None, True, 0, -0.01, float("nan"), float("inf")],
)
def test_linked_opening_deal_invalid_volume_stays_unresolved(volume):
    data = evidence()
    data["deals"][0]["volume"] = volume
    assert reconcile(data)["status"] == "UNRESOLVED"
def test_multiple_opening_deals_with_conflicting_positions_stay_unresolved():
    data = evidence()
    data["deals"] = [
        dict(data["deals"][0], ticket=888, volume=0.005, position_id=999),
        dict(data["deals"][0], ticket=889, volume=0.005, position_id=1000),
    ]
    assert reconcile(data)["status"] == "UNRESOLVED"


@pytest.mark.parametrize(
    "ticket",
    [None, True, False, 0, -1, "", "777", 777.0, 777.5],
)
def test_invalid_matching_order_ticket_stays_unresolved(ticket):
    data = evidence()
    data["orders"][0]["ticket"] = ticket
    assert reconcile(data)["status"] == "UNRESOLVED"


def test_reconciler_requires_active_order_evidence_list():
    data = evidence()
    del data["active_orders"]
    result = reconcile(data)
    assert result["status"] == "UNRESOLVED"
    assert "active_orders" in result["reason"]


def test_normalized_snapshot_reconciles_verified_fill():
    now = datetime.now(timezone.utc)
    data = evidence()
    snapshot = {
        "account": {
            "server": ACCOUNT["server"],
            "login": ACCOUNT["login"],
            "trade_mode": 0,
        },
        "checked_at": now.isoformat(),
        "orders": data["orders"],
        "active_orders": [],
        "opening_deals": data["deals"],
        "positions": data["positions"],
    }

    normalized = normalize_mt5_snapshot(snapshot, 0, now=now)
    result = reconcile(normalized)

    assert normalized["complete"] is True
    assert result["status"] == "FILLED"
    assert result["order_id"] == "777"
    assert result["deal_id"] == "888"
    assert result["filled_lots"] == pytest.approx(0.01)


def test_active_order_without_historical_fill_evidence_stays_unresolved():
    now = datetime.now(timezone.utc)
    active_order = {
        "ticket": 779,
        "comment": ATTEMPT["request_comment"],
        "symbol": "XAUUSDm",
        "magic": 88001,
        "type": 0,
        "state": 1,
        "volume_initial": 0.01,
        "volume_current": 0.01,
    }
    snapshot = {
        "account": {
            "server": ACCOUNT["server"],
            "login": ACCOUNT["login"],
            "trade_mode": 0,
        },
        "checked_at": now.isoformat(),
        "orders": [],
        "active_orders": [active_order],
        "opening_deals": [],
        "positions": [],
    }

    normalized = normalize_mt5_snapshot(snapshot, 0, now=now)
    result = reconcile(normalized)

    assert normalized["active_orders"] == [active_order]
    assert normalized["orders"] == []
    assert result["status"] == "UNRESOLVED"
    assert "exactly one matching broker order" in result["reason"]


def test_normalized_terminal_rejection_without_opening_deals_reconciles_rejected():
    now = datetime.now(timezone.utc)
    data = evidence(state=5)
    snapshot = {
        "account": {
            "server": ACCOUNT["server"],
            "login": ACCOUNT["login"],
            "trade_mode": 0,
        },
        "checked_at": now.isoformat(),
        "orders": data["orders"],
        "active_orders": [],
        "opening_deals": [],
        "positions": [],
    }

    normalized = normalize_mt5_snapshot(snapshot, 0, now=now)
    result = reconcile(normalized)

    assert result["status"] == "REJECTED"
    assert result["order_id"] == "777"
    assert result["deal_id"] is None


@pytest.mark.parametrize('state', [2, 5, 6])
def test_terminal_order_with_matching_active_order_stays_unresolved(state):
    data = evidence(state=state)
    data['active_orders'] = [dict(data['orders'][0], ticket=779, state=1, volume_current=0.01)]
    result = reconcile(data)
    assert result['status'] == 'UNRESOLVED'
    assert 'active broker order' in result['reason'].lower()

@pytest.mark.parametrize('state', [2, 5, 6])
def test_terminal_order_with_matching_open_position_stays_unresolved(state):
    data = evidence(state=state)
    data['positions'] = [{'ticket': 999, 'identifier': 999, 'symbol': 'XAUUSDm', 'magic': 88001, 'type': 0, 'comment': ATTEMPT['request_comment'], 'volume': 0.01}]
    result = reconcile(data)
    assert result['status'] == 'UNRESOLVED'
    assert 'open position' in result['reason'].lower()

@pytest.mark.parametrize('field', ['active_orders', 'positions'])
def test_malformed_conflicting_evidence_stays_unresolved(field):
    data = evidence(state=5)
    data[field] = [None]
    assert reconcile(data)['status'] == 'UNRESOLVED'


@pytest.mark.parametrize('field, record', [('active_orders', {'symbol': 'XAUUSDm', 'magic': 88001}), ('positions', {'symbol': 'XAUUSDm'})])
def test_malformed_dictionary_evidence_blocks_filled_reconciliation(field, record):
    data = evidence(state=4)
    data[field] = [record]
    assert reconcile(data)['status'] == 'UNRESOLVED'


def test_unrelated_active_order_with_empty_comment_does_not_block_fill():
    data = evidence(state=4)
    data['active_orders'] = [{'comment': '', 'symbol': 'EURUSD', 'magic': 123, 'type': 0}]
    assert reconcile(data)['status'] == 'FILLED'


def _sell_evidence():
    data = evidence()
    data["orders"][0]["type"] = 1
    data["deals"][0]["type"] = 1
    return data


def test_boolean_sell_order_type_stays_unresolved():
    data = _sell_evidence()
    data["orders"][0]["type"] = True
    result = reconcile_attempt(
        dict(ATTEMPT, side="SELL"), data, ACCOUNT, 88001,
        ORDER_TYPES, ORDER_STATES, (0, 2),
    )
    assert result["status"] == "UNRESOLVED"


def test_boolean_sell_deal_type_stays_unresolved():
    data = _sell_evidence()
    data["deals"][0]["type"] = True
    result = reconcile_attempt(
        dict(ATTEMPT, side="SELL"), data, ACCOUNT, 88001,
        ORDER_TYPES, ORDER_STATES, (0, 2),
    )
    assert result["status"] == "UNRESOLVED"


def test_boolean_sell_active_order_type_stays_unresolved():
    data = _sell_evidence()
    data["active_orders"] = [
        dict(data["orders"][0], ticket=779, state=1, volume_current=0.01, type=True)
    ]
    result = reconcile_attempt(
        dict(ATTEMPT, side="SELL"), data, ACCOUNT, 88001,
        ORDER_TYPES, ORDER_STATES, (0, 2),
    )
    assert result["status"] == "UNRESOLVED"
