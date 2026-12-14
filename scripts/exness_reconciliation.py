# Exness reconciliation module

from __future__ import annotations

import math
from typing import Any


def _number(value: Any) -> float:
    """Return a finite number or raise ValueError."""
    if isinstance(value, bool):
        raise ValueError("Boolean values are not valid numbers.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Expected a numeric value.") from exc
    if not math.isfinite(result):
        raise ValueError("Expected a finite number.")
    return result


def _same_volume(left: Any, right: Any) -> bool:
    """Compare two positive finite trading volumes safely."""
    try:
        a = _number(left)
        b = _number(right)
    except ValueError:
        return False
    if a <= 0 or b <= 0:
        return False
    return math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-8)


TERMINAL_ORDER_STATES = {
    "FILLED",
    "CANCELED",
    "EXPIRED",
    "REJECTED",
}

OPENING_DEAL_ENTRIES = {"IN", "INOUT"}
CLOSING_DEAL_ENTRIES = {"OUT", "OUT_BY"}


def _unresolved(reason: str) -> dict[str, Any]:
    """Return a fail-closed result without resolving the journal attempt."""
    return {"status": "UNRESOLVED", "reason": reason}


def _required_text(record: dict[str, Any], field: str) -> str:
    """Read a required non-empty string from a record."""
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or invalid required field: {field}")
    return value.strip()


def _validate_attempt(attempt: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize the journal submission attempt."""
    if not isinstance(attempt, dict):
        raise ValueError("Attempt must be a dictionary.")
    fields = ("bar_timestamp", "client_order_id", "request_comment", "symbol", "side")
    result = {field: _required_text(attempt, field) for field in fields}
    result["side"] = result["side"].upper()
    if result["side"] not in {"BUY", "SELL"}:
        raise ValueError("Attempt side must be BUY or SELL.")
    result["requested_lots"] = _number(attempt.get("requested_lots"))
    if result["requested_lots"] <= 0:
        raise ValueError("Requested volume must be positive.")
    return result


def _validate_evidence(evidence: dict[str, Any], expected_account: dict[str, Any]) -> None:
    """Require complete evidence from the independently expected demo account."""
    if not isinstance(evidence, dict) or evidence.get("complete") is not True:
        raise ValueError("Broker evidence is missing or incomplete.")
    if not isinstance(expected_account, dict) or not isinstance(evidence.get("account"), dict):
        raise ValueError("Account identity evidence is missing.")
    account = evidence["account"]
    for field in ("server", "login", "trade_mode"):
        if field not in expected_account or field not in account:
            raise ValueError(f"Missing account identity field: {field}")
        if account[field] != expected_account[field]:
            raise ValueError(f"Broker account identity mismatch: {field}")
    if not isinstance(expected_account["login"], int) or isinstance(expected_account["login"], bool):
        raise ValueError("Expected account login must be an integer.")
    for field in ("orders", "deals", "positions"):
        if not isinstance(evidence.get(field), list):
            raise ValueError(f"Missing or invalid broker evidence list: {field}")


def _require_demo_account(expected_account: dict[str, Any]) -> None:
    """Reject any expected account that is not explicitly identified as demo."""
    if not isinstance(expected_account, dict):
        raise ValueError("Expected account configuration is missing.")
    if expected_account.get("trade_mode") != "DEMO":
        raise ValueError("Reconciliation is restricted to demo accounts.")
    server = expected_account.get("server")
    if not isinstance(server, str) or not server.strip():
        raise ValueError("Expected demo server is missing.")
    login = expected_account.get("login")
    if not isinstance(login, int) or isinstance(login, bool) or login <= 0:
        raise ValueError("Expected demo login must be a positive integer.")


def _find_matching_order(attempt: dict[str, Any], orders: list[dict[str, Any]], expected_magic: int) -> dict[str, Any]:
    """Find exactly one order matching all independent correlation fields."""
    matches = []
    for order in orders:
        if not isinstance(order, dict):
            raise ValueError("Invalid order evidence record.")
        if order.get("comment") != attempt["request_comment"]:
            continue
        if order.get("symbol") != attempt["symbol"]:
            continue
        if order.get("magic") != expected_magic:
            continue
        if order.get("type") != attempt["side"]:
            continue
        matches.append(order)
    if len(matches) != 1:
        raise ValueError("Expected exactly one matching broker order; found " + str(len(matches)))
    return matches[0]


def _find_matching_order_mt5(attempt: dict[str, Any], orders: list[dict[str, Any]], expected_magic: int, expected_order_type: int) -> dict[str, Any]:
    """Match one MT5 order using its numeric direction constant."""
    matches = []
    for order in orders:
        if not isinstance(order, dict):
            raise ValueError("Invalid order evidence record.")
        if order.get("comment") != attempt["request_comment"]:
            continue
        if order.get("symbol") != attempt["symbol"]:
            continue
        if order.get("magic") != expected_magic:
            continue
        if order.get("type") != expected_order_type:
            continue
        matches.append(order)
    if len(matches) != 1:
        raise ValueError("Expected exactly one matching MT5 order; found " + str(len(matches)))
    return matches[0]


def normalize_mt5_snapshot(snapshot: dict[str, Any], demo_trade_mode: int) -> dict[str, Any]:
    """Normalize a successfully retrieved MT5 demo snapshot."""
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("account"), dict):
        raise ValueError("MT5 snapshot or account identity is missing.")
    account = snapshot["account"]
    if account.get("trade_mode") != demo_trade_mode:
        raise ValueError("MT5 snapshot is not from the expected demo trade mode.")
    for field in ("orders", "opening_deals", "positions"):
        if not isinstance(snapshot.get(field), list):
            raise ValueError(f"MT5 snapshot is missing {field}.")
    return {
        "complete": True,
        "account": {
            "server": account.get("server"),
            "login": account.get("login"),
            "trade_mode": "DEMO",
        },
        "checked_at": snapshot.get("checked_at"),
        "orders": snapshot["orders"],
        "deals": snapshot["opening_deals"],
        "positions": snapshot["positions"],
    }


def reconcile_attempt(
    attempt: dict[str, Any],
    evidence: dict[str, Any],
    expected_account: dict[str, Any],
    expected_magic: int,
    order_types: dict[str, int],
    order_states: dict[str, int],
    opening_deal_entries: tuple[int, ...] | list[int],
) -> dict[str, Any]:
    """Resolve only conclusive evidence; ambiguous outcomes stay locked."""
    try:
        a = _validate_attempt(attempt)
        _require_demo_account(expected_account)
        _validate_evidence(evidence, expected_account)
        if not isinstance(expected_magic, int) or isinstance(expected_magic, bool):
            raise ValueError("Expected magic number must be an integer.")
        if (
            not isinstance(order_types, dict)
            or set(order_types) != {"BUY", "SELL"}
            or any(
                not isinstance(value, int) or isinstance(value, bool)
                for value in order_types.values()
            )
            or len(set(order_types.values())) != 2
        ):
            raise ValueError(
                "MT5 order-type mapping must contain distinct integer constants."
            )
        required = {"FILLED", "PARTIAL", "CANCELED", "EXPIRED", "REJECTED"}
        if (
            not isinstance(order_states, dict)
            or not required.issubset(order_states)
            or any(
                not isinstance(value, int) or isinstance(value, bool)
                for value in order_states.values()
            )
            or len(set(order_states.values())) != len(order_states)
        ):
            raise ValueError(
                "MT5 order-state mapping must contain unique integer constants."
            )

        matches = []
        for order in evidence["orders"]:
            if not isinstance(order, dict):
                raise ValueError("Invalid order evidence record.")
            if (order.get("comment") == a["request_comment"]
                and order.get("symbol") == a["symbol"]
                and order.get("magic") == expected_magic
                and order.get("type") == order_types[a["side"]]):
                matches.append(order)
        if len(matches) != 1:
            return _unresolved(f"Expected exactly one matching broker order; found {len(matches)}.")

        order = matches[0]
        ticket = order.get("ticket")
        if ticket is None:
            return _unresolved("Matching broker order has no ticket.")
        state_names = {v: k for k, v in order_states.items()}
        state = state_names.get(order.get("state"))
        if state is None:
            return _unresolved("Broker order has an unrecognized state.")

        linked = []
        for deal in evidence["deals"]:
            if not isinstance(deal, dict):
                raise ValueError("Invalid deal evidence record.")
            if deal.get("order") == ticket:
                linked.append(deal)

        if state == "PARTIAL":
            return _unresolved("Partial broker order requires manual review.")
        if state in {"CANCELED", "EXPIRED", "REJECTED"}:
            if linked:
                return _unresolved("Terminal order conflicts with linked opening deals.")
            return {
                "status": state, "reason": "Unique terminal order; no linked opening deals.",
                "bar_timestamp": a["bar_timestamp"], "order_id": str(ticket),
                "deal_id": None, "position_id": None,
            }
        if state != "FILLED":
            return _unresolved("Broker order is not in a conclusive terminal state.")
        if not linked:
            return _unresolved("Filled order has no linked opening-deal evidence.")

        volume = 0.0
        deal_ids = []
        position_ids = set()
        for deal in linked:
            if (deal.get("symbol") != a["symbol"]
                or deal.get("magic") != expected_magic
                or deal.get("type") != order_types[a["side"]]
                or deal.get("entry") not in opening_deal_entries):
                return _unresolved("Linked deal has conflicting symbol, magic, side, or entry.")
            amount = _number(deal.get("volume"))
            if amount <= 0 or deal.get("ticket") is None or deal.get("position_id") is None:
                return _unresolved("Linked opening deal has invalid volume or missing IDs.")
            volume += amount
            deal_ids.append(str(deal["ticket"]))
            position_ids.add(str(deal["position_id"]))

        if not _same_volume(volume, a["requested_lots"]):
            return _unresolved("Verified opening volume does not equal requested volume.")
        if len(deal_ids) != len(set(deal_ids)):
            return _unresolved("Duplicate opening deal ticket IDs detected.")
        if len(position_ids) != 1:
            return _unresolved("Opening deals refer to multiple position IDs.")
        order_position_id = order.get("position_id")
        if order_position_id is None:
            return _unresolved("Filled order is missing its position ID.")
        if str(order_position_id) != next(iter(position_ids)):
            return _unresolved("Order position ID conflicts with linked opening deals.")
        return {
            "status": "FILLED",
            "reason": "Filled order and linked opening deals verify requested volume.",
            "bar_timestamp": a["bar_timestamp"], "order_id": str(ticket),
            "deal_id": ",".join(deal_ids), "position_id": next(iter(position_ids)),
            "filled_lots": volume,
        }
    except (TypeError, ValueError, KeyError) as exc:
        return _unresolved(str(exc))