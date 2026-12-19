from datetime import datetime, timezone
from typing import Any

from scripts.exness_reconciliation import reconcile_attempt


RESOLVING_STATUSES = {"FILLED", "CANCELED", "EXPIRED", "REJECTED"}


def reconcile_unresolved_attempts(
    attempts: list[dict[str, Any]],
    evidence: dict[str, Any],
    expected_account: dict[str, Any],
    expected_magic: int,
    order_types: dict[str, int],
    order_states: dict[str, int],
    opening_deal_entries: tuple[int, ...] | list[int],
    checked_at: str | None = None,
) -> dict[str, Any]:
    """Build resolution events only for conclusively reconciled attempts."""
    timestamp = checked_at or datetime.now(timezone.utc).isoformat()
    resolved = []
    unresolved = []
    bar_counts = {}
    client_id_counts = {}
    for attempt in attempts:
        if not isinstance(attempt, dict):
            continue
        bar = attempt.get("bar_timestamp")
        client_id = attempt.get("client_order_id")
        if isinstance(bar, str) and bar:
            bar_counts[bar] = bar_counts.get(bar, 0) + 1
        if isinstance(client_id, str) and client_id.strip():
            client_id_counts[client_id] = client_id_counts.get(client_id, 0) + 1
    for attempt in attempts:
        if not isinstance(attempt, dict):
            unresolved.append({
                "bar_timestamp": None,
                "client_order_id": None,
                "reason": "Invalid submission attempt record.",
            })
            continue
        bar = attempt.get("bar_timestamp")
        client_id = attempt.get("client_order_id")
        if not isinstance(bar, str) or not bar:
            unresolved.append({
                "bar_timestamp": bar,
                "client_order_id": client_id,
                "reason": "Missing or invalid submission bar timestamp.",
            })
            continue
        if not isinstance(client_id, str) or not client_id.strip():
            unresolved.append({
                "bar_timestamp": bar,
                "client_order_id": client_id,
                "reason": "Missing or invalid client order ID.",
            })
            continue
        if bar_counts.get(bar, 0) > 1 or client_id_counts.get(client_id, 0) > 1:
            unresolved.append({
                "bar_timestamp": bar,
                "client_order_id": client_id,
                "reason": "Duplicate submission attempt identity; manual review required.",
            })
            continue
        result = reconcile_attempt(
            attempt, evidence, expected_account, expected_magic,
            order_types, order_states, opening_deal_entries,
        )
        if result.get("status") not in RESOLVING_STATUSES:
            unresolved.append({
                "bar_timestamp": attempt.get("bar_timestamp"),
                "client_order_id": attempt.get("client_order_id"),
                "reason": result.get("reason", "Unresolved broker outcome."),
            })
            continue
        event = {
            "event": "submission_resolved",
            "bar_timestamp": result["bar_timestamp"],
            "timestamp": timestamp,
            "client_order_id": attempt["client_order_id"],
            "request_comment": attempt["request_comment"],
            "symbol": attempt["symbol"],
            "side": attempt["side"],
            "requested_lots": attempt["requested_lots"],
            "status": result["status"],
            "reason": result["reason"],
            "order_id": result.get("order_id"),
            "deal_id": result.get("deal_id"),
            "position_id": result.get("position_id"),
        }
        if "filled_lots" in result:
            event["filled_lots"] = result["filled_lots"]
        resolved.append(event)
    return {"resolved_events": resolved, "unresolved": unresolved}


def reconcile_and_journal(journal_path, attempts, evidence, expected_account, expected_magic, order_types, order_states, opening_deal_entries, checked_at=None):
    """Reconcile broker evidence and journal only confirmed resolutions."""
    from scripts.exness_recovery_journal import append_confirmed_resolutions, execution_process_lock
    with execution_process_lock():
        report = reconcile_unresolved_attempts(attempts, evidence, expected_account, expected_magic, order_types, order_states, opening_deal_entries, checked_at)
        appended = append_confirmed_resolutions(journal_path, report, lock_held=True)
        return {**report, "journal_appended": appended}
