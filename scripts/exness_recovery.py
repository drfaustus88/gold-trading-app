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
    for attempt in attempts:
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
    from scripts.exness_recovery_journal import append_confirmed_resolutions
    report = reconcile_unresolved_attempts(attempts, evidence, expected_account, expected_magic, order_types, order_states, opening_deal_entries, checked_at)
    appended = append_confirmed_resolutions(journal_path, report)
    return {**report, "journal_appended": appended}
