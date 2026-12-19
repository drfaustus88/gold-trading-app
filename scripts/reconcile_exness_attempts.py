"""Read-only MT5 evidence collection and fail-closed journal recovery."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from pathlib import Path
from dotenv import load_dotenv
from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker
from scripts.exness_auto import unresolved_submission_attempts
from scripts.exness_reconciliation import normalize_mt5_snapshot
from scripts.exness_recovery import reconcile_unresolved_attempts
from scripts.exness_recovery_journal import append_confirmed_resolutions, execution_process_lock
JOURNAL = Path("data/signal_attempts.jsonl")
APPROVED_DEMO_SERVER = "Exness-MT5Trial9"
def _parse_aware_timestamp(raw: object, description: str) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise RuntimeError(f"{description} has no valid timestamp.")
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise RuntimeError(f"{description} has an invalid timestamp.") from exc
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise RuntimeError(f"{description} timestamp has no timezone.")
    return stamp.astimezone(timezone.utc)
def _earliest_attempt_time(attempts: list[dict]) -> datetime:
    """Validate attempt timestamps and return a buffered history start time."""
    if not attempts:
        raise RuntimeError("No unresolved attempts were supplied.")
    now = datetime.now(timezone.utc)
    timestamps = []
    for attempt in attempts:
        stamp = _parse_aware_timestamp(
            attempt.get("timestamp"), "An unresolved attempt"
        )
        if stamp > now + timedelta(seconds=30):
            raise RuntimeError("An unresolved attempt timestamp is in the future.")
        timestamps.append(stamp)
    return min(timestamps) - timedelta(seconds=60)
def _validate_snapshot_covers_attempts(
    attempts: list[dict], checked_at: object
) -> None:
    """Do not reconcile attempts newer than the broker evidence snapshot."""
    snapshot_time = _parse_aware_timestamp(checked_at, "The MT5 snapshot")
    attempt_times = [
        _parse_aware_timestamp(
            attempt.get("timestamp"), "An unresolved attempt"
        )
        for attempt in attempts
    ]
    if not attempt_times or max(attempt_times) > snapshot_time:
        raise RuntimeError(
            "The MT5 snapshot does not cover every unresolved attempt; "
            "no journal resolution was written."
        )
def _run_locked(args: object) -> int:
    broker = None
    try:
        load_dotenv()
        attempts = unresolved_submission_attempts(JOURNAL)
        if not attempts:
            print("No unresolved submission attempts. No broker connection needed.")
            return 0
        config = ExnessConfig.from_env()
        if config.server != APPROVED_DEMO_SERVER:
            raise RuntimeError("Recovery is restricted to Exness-MT5Trial9.")
        if config.enable_demo_trading:
            print("Demo execution switch is enabled; recovery will not submit orders.")
        since = _earliest_attempt_time(attempts)
        broker = ExnessMT5Broker(config)
        mt5 = broker._mt5
        required_constants = (
            "ACCOUNT_TRADE_MODE_DEMO",
            "ORDER_TYPE_BUY",
            "ORDER_TYPE_SELL",
            "ORDER_STATE_FILLED",
            "ORDER_STATE_PARTIAL",
            "ORDER_STATE_CANCELED",
            "ORDER_STATE_EXPIRED",
            "ORDER_STATE_REJECTED",
            "DEAL_ENTRY_IN",
            "DEAL_ENTRY_INOUT",
        )
        missing = [name for name in required_constants if not hasattr(mt5, name)]
        if missing:
            raise RuntimeError("MT5 is missing required reconciliation constants.")
        raw_snapshot = broker.get_submission_snapshot(since)
        evidence = normalize_mt5_snapshot(
            raw_snapshot,
            mt5.ACCOUNT_TRADE_MODE_DEMO,
        )
        _validate_snapshot_covers_attempts(attempts, evidence.get("checked_at"))
        expected_account = {
            "server": config.server,
            "login": config.login,
            "trade_mode": "DEMO",
        }
        order_types = {
            "BUY": mt5.ORDER_TYPE_BUY,
            "SELL": mt5.ORDER_TYPE_SELL,
        }
        order_states = {
            "FILLED": mt5.ORDER_STATE_FILLED,
            "PARTIAL": mt5.ORDER_STATE_PARTIAL,
            "CANCELED": mt5.ORDER_STATE_CANCELED,
            "EXPIRED": mt5.ORDER_STATE_EXPIRED,
            "REJECTED": mt5.ORDER_STATE_REJECTED,
        }
        report = reconcile_unresolved_attempts(
            attempts,
            evidence,
            expected_account,
            config.magic,
            order_types,
            order_states,
            (mt5.DEAL_ENTRY_IN, mt5.DEAL_ENTRY_INOUT),
            checked_at=evidence["checked_at"],
        )
        appended = 0
        if args.apply:
            appended = append_confirmed_resolutions(JOURNAL, report, lock_held=True)
        print("Recovery evidence collection completed.")
        print("Mode:", "APPLY" if args.apply else "DRY RUN")
        print("Attempts examined:", len(attempts))
        print("Proposed confirmed resolutions:", len(report["resolved_events"]))
        print("Confirmed resolutions appended:", appended)
        print("Still unresolved:", len(report["unresolved"]))
        for item in report["unresolved"]:
            print(
                "UNRESOLVED:",
                item.get("client_order_id", "unknown attempt"),
                "-",
                item.get("reason", "Manual review required."),
            )
        print("No trading orders were submitted.")
        return 0
    except Exception as exc:
        print("FAIL-CLOSED:", str(exc))
        print("No new trading order was submitted.")
        return 1
    finally:
        if broker is not None:
            try:
                broker.disconnect()
            except Exception:
                print("WARNING: MT5 shutdown reported an error; inspect the terminal.")

def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(
        description="Reconcile unresolved Exness demo submissions using MT5 evidence."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Report proposed resolutions without modifying the journal (default).",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Append only conclusively confirmed resolutions to the journal.",
    )
    args = parser.parse_args(argv)
    try:
        with execution_process_lock():
            return _run_locked(args)
    except Exception as exc:
        print("FAIL-CLOSED:", str(exc))
        print("No new trading order was submitted.")
        return 1
if __name__ == "__main__":
    raise SystemExit(main())
