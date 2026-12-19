from datetime import datetime, timedelta, timezone
import pytest
import scripts.reconcile_exness_attempts as recovery
_DEFAULT = object()
def attempt(timestamp=_DEFAULT):
    if timestamp is _DEFAULT:
        timestamp = datetime.now(timezone.utc).isoformat()
    return {
        "timestamp": timestamp,
        "client_order_id": "test-order",
    }
def test_earliest_attempt_time_includes_history_buffer():
    stamp = datetime.now(timezone.utc) - timedelta(minutes=5)
    result = recovery._earliest_attempt_time([attempt(stamp.isoformat())])
    assert result == stamp - timedelta(seconds=60)
@pytest.mark.parametrize(
    "timestamp",
    [None, "", "not-a-date", "2026-12-14T12:00:00"],
)
def test_invalid_attempt_timestamp_fails_closed(timestamp):
    with pytest.raises(RuntimeError):
        recovery._earliest_attempt_time([attempt(timestamp)])
def test_future_attempt_timestamp_fails_closed():
    future = datetime.now(timezone.utc) + timedelta(minutes=2)
    with pytest.raises(RuntimeError, match="future"):
        recovery._earliest_attempt_time([attempt(future.isoformat())])
def test_empty_attempt_list_fails_closed_in_timestamp_helper():
    with pytest.raises(RuntimeError, match="No unresolved attempts"):
        recovery._earliest_attempt_time([])
def test_snapshot_older_than_latest_attempt_fails_closed():
    stamp = datetime.now(timezone.utc)
    attempts = [attempt((stamp + timedelta(seconds=2)).isoformat())]
    with pytest.raises(RuntimeError, match="does not cover"):
        recovery._validate_snapshot_covers_attempts(attempts, stamp.isoformat())
def test_snapshot_covering_latest_attempt_is_accepted():
    stamp = datetime.now(timezone.utc)
    attempts = [attempt((stamp - timedelta(seconds=2)).isoformat())]
    assert recovery._validate_snapshot_covers_attempts(
        attempts, stamp.isoformat()
    ) is None
def test_naive_snapshot_timestamp_fails_closed():
    with pytest.raises(RuntimeError, match="no timezone"):
        recovery._validate_snapshot_covers_attempts(
            [attempt()], "2026-12-14T12:00:00"
        )
def test_no_unresolved_attempts_does_not_connect_to_broker(monkeypatch):
    monkeypatch.setattr(recovery, "load_dotenv", lambda: None)
    monkeypatch.setattr(
        recovery, "unresolved_submission_attempts", lambda path: []
    )
    def unexpected_connection(*args, **kwargs):
        pytest.fail("Broker must not be constructed when no attempts are pending.")
    monkeypatch.setattr(recovery, "ExnessMT5Broker", unexpected_connection)
    assert recovery.main([]) == 0
from types import SimpleNamespace
def _mock_cli_dependencies(monkeypatch, append_callback):
    events = []
    checked_at = datetime.now(timezone.utc).isoformat()
    class FakeConfig:
        server = recovery.APPROVED_DEMO_SERVER
        login = "123456"
        magic = 88001
        enable_demo_trading = False
        @staticmethod
        def from_env():
            return FakeConfig()
    class FakeBroker:
        def __init__(self, config):
            self._mt5 = SimpleNamespace(
                ACCOUNT_TRADE_MODE_DEMO=0,
                ORDER_TYPE_BUY=0,
                ORDER_TYPE_SELL=1,
                ORDER_STATE_FILLED=2,
                ORDER_STATE_PARTIAL=3,
                ORDER_STATE_CANCELED=4,
                ORDER_STATE_EXPIRED=5,
                ORDER_STATE_REJECTED=6,
                DEAL_ENTRY_IN=0,
                DEAL_ENTRY_INOUT=2,

            )
        def disconnect(self):
            events.append("shutdown")
        def get_submission_snapshot(self, since):
            events.append("snapshot")
            return {}
    monkeypatch.setattr(recovery, "load_dotenv", lambda: None)
    monkeypatch.setattr(
        recovery, "unresolved_submission_attempts", lambda path: [attempt()]
    )
    monkeypatch.setattr(recovery, "ExnessConfig", FakeConfig)
    monkeypatch.setattr(recovery, "ExnessMT5Broker", FakeBroker)
    monkeypatch.setattr(recovery, "_earliest_attempt_time", lambda rows: datetime.now(timezone.utc))
    monkeypatch.setattr(recovery, "_validate_snapshot_covers_attempts", lambda rows, stamp: None)
    monkeypatch.setattr(
        recovery,
        "normalize_mt5_snapshot",
        lambda snapshot, demo_mode: {"checked_at": checked_at},
    )
    def reconcile(*args, **kwargs):
        events.append("reconcile")
        return {"resolved_events": [{"status": "FILLED"}], "unresolved": []}
    def append(*args, **kwargs):
        events.append("append")
        return append_callback(*args, **kwargs)
    monkeypatch.setattr(recovery, "reconcile_unresolved_attempts", reconcile)
    monkeypatch.setattr(recovery, "append_confirmed_resolutions", append)
    return events
@pytest.mark.parametrize("argv", [[], ["--dry-run"]])
def test_dry_run_modes_never_append_to_journal(monkeypatch, argv):
    events = _mock_cli_dependencies(monkeypatch, lambda *args: 1)
    assert recovery.main(argv) == 0
    assert "reconcile" in events
    assert "append" not in events
    assert events[-1] == "shutdown"
def test_apply_appends_only_after_successful_reconciliation(monkeypatch):
    events = _mock_cli_dependencies(
        monkeypatch, lambda *args, **kwargs: events.append("append_confirmed") or 1
    )
    assert recovery.main(["--apply"]) == 0
    assert events.index("reconcile") < events.index("append")
    assert events.index("append") < events.index("append_confirmed")
    assert events[-1] == "shutdown"
def test_conflicting_modes_are_rejected_before_broker_connection(monkeypatch):
    events = _mock_cli_dependencies(monkeypatch, lambda *args: 1)
    with pytest.raises(SystemExit):
        recovery.main(["--dry-run", "--apply"])
    assert "snapshot" not in events
    assert "reconcile" not in events
    assert "append" not in events
def _raise_recovery_test_error(*args, **kwargs):
    raise RuntimeError("simulated recovery failure")
@pytest.mark.parametrize(
    ("failure_stage", "argv"),
    [
        ("snapshot", []),
        ("normalization", []),
        ("reconciliation", []),
        ("journal_append", ["--apply"]),
    ],
)
def test_cli_failure_paths_always_attempt_mt5_shutdown(
    monkeypatch, failure_stage, argv
):
    events = _mock_cli_dependencies(monkeypatch, lambda *args: 1)
    if failure_stage == "snapshot":
        monkeypatch.setattr(
            recovery.ExnessMT5Broker,
            "get_submission_snapshot",
            _raise_recovery_test_error,
        )
    elif failure_stage == "normalization":
        monkeypatch.setattr(
            recovery,
            "normalize_mt5_snapshot",
            _raise_recovery_test_error,
        )
    elif failure_stage == "reconciliation":
        monkeypatch.setattr(
            recovery,
            "reconcile_unresolved_attempts",
            _raise_recovery_test_error,
        )
    elif failure_stage == "journal_append":
        monkeypatch.setattr(
            recovery,
            "append_confirmed_resolutions",
            _raise_recovery_test_error,
        )
    assert recovery.main(argv) == 1
    assert events[-1] == "shutdown"
def test_cli_disconnect_error_emits_warning_without_masking_result(
    monkeypatch, capsys
):
    _mock_cli_dependencies(monkeypatch, lambda *args: 1)
    broker_class = recovery.ExnessMT5Broker
    original_init = broker_class.__init__
    def init_with_failing_shutdown(self, config):
        original_init(self, config)
        def fail_disconnect():
            raise RuntimeError("simulated shutdown failure")
        self.disconnect = fail_disconnect
    monkeypatch.setattr(
        broker_class, "__init__", init_with_failing_shutdown
    )
    assert recovery.main([]) == 0
    captured = capsys.readouterr()
    assert "WARNING: MT5 shutdown reported an error" in captured.out
