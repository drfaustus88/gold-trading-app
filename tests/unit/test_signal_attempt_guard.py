import pytest
import scripts.exness_auto as exness_auto

from scripts.exness_auto import (
    has_submission_attempt,
    append_jsonl,
    unresolved_submission_attempts,
)


def test_submission_attempt_blocks_same_bar_after_restart(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    stamp = "2026-12-08T10:00:00+00:00"

    assert has_submission_attempt(stamp, journal) is False
    append_jsonl(journal, {
        "event": "submission_attempt",
        "bar_timestamp": stamp,
        "client_order_id": "order-001",
        "side": "buy",
        "symbol": "XAUUSDm",
    })

    assert has_submission_attempt(stamp, journal) is True
    assert has_submission_attempt("2026-12-08T11:00:00+00:00", journal) is False
    assert unresolved_submission_attempts(journal)


def test_non_submission_journal_events_do_not_block_bar(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "fill",
        "bar_timestamp": "2026-12-08T10:00:00+00:00",
    })

    assert has_submission_attempt("2026-12-08T10:00:00+00:00", journal) is False
    assert unresolved_submission_attempts(journal) == []


def test_resolution_event_clears_global_unresolved_lock(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    stamp = "2026-12-08T10:00:00+00:00"
    append_jsonl(journal, {
        "event": "submission_attempt", "bar_timestamp": stamp,
        "client_order_id": "order-002", "request_comment": "gdr-order-002",
        "symbol": "XAUUSDm", "side": "buy", "requested_lots": 0.01,
    })
    assert unresolved_submission_attempts(journal)
    append_jsonl(journal, {
        "event": "submission_resolved", "bar_timestamp": stamp,
        "client_order_id": "order-002", "request_comment": "gdr-order-002",
        "symbol": "XAUUSDm", "side": "buy", "requested_lots": 0.01,
        "status": "FILLED", "order_id": "broker-order-002",
        "deal_id": "deal-002", "position_id": "position-002",
        "filled_lots": 0.01,
    })
    assert unresolved_submission_attempts(journal) == []


def test_unresolved_attempt_blocks_other_candles_after_restart(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt",
        "bar_timestamp": "2026-12-08T10:00:00+00:00",
        "client_order_id": "order-003",
    })
    assert unresolved_submission_attempts(journal)
    assert has_submission_attempt("2026-12-08T11:00:00+00:00", journal) is False


def test_malformed_execution_journal_fails_closed(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    journal.write_text('{"event":"submission_attempt","bar_timestamp":"x"}\n{bad json\n', encoding="utf-8")
    with pytest.raises(RuntimeError, match="malformed"):
        unresolved_submission_attempts(journal)


def test_orphan_resolution_fails_closed(tmp_path):
    journal = tmp_path / 'signal_attempts.jsonl'
    append_jsonl(journal, {'event': 'submission_resolved', 'bar_timestamp': 'bar-001', 'client_order_id': 'order-001', 'status': 'FILLED'})
    with pytest.raises(RuntimeError, match='Orphan'):
        unresolved_submission_attempts(journal)

def test_mismatched_resolution_client_id_fails_closed(tmp_path):
    journal = tmp_path / 'signal_attempts.jsonl'
    append_jsonl(journal, {'event': 'submission_attempt', 'bar_timestamp': 'bar-001', 'client_order_id': 'order-001'})
    append_jsonl(journal, {'event': 'submission_resolved', 'bar_timestamp': 'bar-001', 'client_order_id': 'other-order', 'status': 'FILLED'})
    with pytest.raises(RuntimeError, match='mismatch'):
        unresolved_submission_attempts(journal)

def test_partial_resolution_fails_closed(tmp_path):
    journal = tmp_path / 'signal_attempts.jsonl'
    append_jsonl(journal, {'event': 'submission_attempt', 'bar_timestamp': 'bar-001', 'client_order_id': 'order-001'})
    append_jsonl(journal, {'event': 'submission_resolved', 'bar_timestamp': 'bar-001', 'client_order_id': 'order-001', 'status': 'PARTIAL'})
    with pytest.raises(RuntimeError, match='Invalid submission resolution status'):
        unresolved_submission_attempts(journal)

def test_unknown_execution_journal_event_fails_closed(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {"event": "mystery_event", "bar_timestamp": "bar-unknown"})
    with pytest.raises(RuntimeError, match="Unknown execution journal event"):
        unresolved_submission_attempts(journal)


def test_duplicate_submission_attempt_fails_closed(tmp_path):
    journal = tmp_path / 'signal_attempts.jsonl'
    append_jsonl(journal, {'event': 'submission_attempt', 'bar_timestamp': 'bar-001', 'client_order_id': 'order-001'})
    append_jsonl(journal, {'event': 'submission_attempt', 'bar_timestamp': 'bar-001', 'client_order_id': 'order-002'})
    with pytest.raises(RuntimeError, match='Duplicate submission attempt'):
        unresolved_submission_attempts(journal)

@pytest.mark.parametrize("missing_field", ["order_id", "deal_id", "position_id", "filled_lots"])
def test_filled_resolution_missing_evidence_fails_closed(tmp_path, missing_field):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {"event": "submission_attempt", "bar_timestamp": "bar-fill", "client_order_id": "client-fill", "requested_lots": 0.01})
    event = {"event": "submission_resolved", "bar_timestamp": "bar-fill", "client_order_id": "client-fill", "status": "FILLED", "order_id": "broker-1", "deal_id": "deal-1", "position_id": "position-1", "filled_lots": 0.01}
    event.pop(missing_field)
    append_jsonl(journal, event)
    with pytest.raises(RuntimeError, match="Filled resolution"):
        unresolved_submission_attempts(journal)


@pytest.mark.parametrize("volume", [0, -0.01, True])
def test_filled_resolution_rejects_invalid_volume(tmp_path, volume):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {"event": "submission_attempt", "bar_timestamp": "bar-fill", "client_order_id": "client-fill", "requested_lots": 0.01})
    event = {"event": "submission_resolved", "bar_timestamp": "bar-fill", "client_order_id": "client-fill", "status": "FILLED", "order_id": "broker-1", "deal_id": "deal-1", "position_id": "position-1", "filled_lots": volume}
    append_jsonl(journal, event)
    with pytest.raises(RuntimeError, match="filled_lots"):
        unresolved_submission_attempts(journal)


@pytest.mark.parametrize("missing_field", ["order_id", "deal_id", "position_id"])
def test_terminal_resolution_requires_all_evidence_fields(tmp_path, missing_field):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {"event": "submission_attempt", "bar_timestamp": "bar-terminal", "client_order_id": "client-terminal"})
    event = {"event": "submission_resolved", "bar_timestamp": "bar-terminal", "client_order_id": "client-terminal", "status": "REJECTED", "order_id": "broker-1", "deal_id": None, "position_id": None}
    event.pop(missing_field)
    append_jsonl(journal, event)
    with pytest.raises(RuntimeError, match="Terminal broker resolution"):
        unresolved_submission_attempts(journal)


def test_valid_terminal_resolution_clears_lock(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt", "bar_timestamp": "bar-terminal",
        "client_order_id": "client-terminal", "request_comment": "gdr-client-terminal",
        "symbol": "XAUUSDm", "side": "buy", "requested_lots": 0.01,
    })
    append_jsonl(journal, {
        "event": "submission_resolved", "bar_timestamp": "bar-terminal",
        "client_order_id": "client-terminal", "request_comment": "gdr-client-terminal",
        "symbol": "XAUUSDm", "side": "buy", "requested_lots": 0.01,
        "status": "CANCELED", "order_id": "broker-1",
        "deal_id": None, "position_id": None,
    })
    assert unresolved_submission_attempts(journal) == []


def test_preflight_resolution_requires_explicit_false_flag(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt", "bar_timestamp": "bar-preflight",
        "client_order_id": "client-preflight", "request_comment": "gdr-client-preflight",
        "symbol": "XAUUSDm", "side": "buy", "requested_lots": 0.01,
    })
    append_jsonl(journal, {
        "event": "submission_resolved", "bar_timestamp": "bar-preflight",
        "timestamp": "2026-12-14T00:00:00+00:00",
        "client_order_id": "client-preflight", "request_comment": "gdr-client-preflight",
        "symbol": "XAUUSDm", "side": "buy", "requested_lots": 0.01,
        "status": "PREFLIGHT_REJECTED", "reason": "Rejected before broker submission.",
        "order_id": None, "deal_id": None, "position_id": None,
    })
    with pytest.raises(RuntimeError, match="Preflight resolution"):
        unresolved_submission_attempts(journal)


def test_valid_preflight_resolution_clears_lock(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt", "bar_timestamp": "bar-preflight",
        "client_order_id": "client-preflight", "request_comment": "gdr-client-preflight",
        "symbol": "XAUUSDm", "side": "buy", "requested_lots": 0.01,
    })
    append_jsonl(journal, {
        "event": "submission_resolved", "bar_timestamp": "bar-preflight",
        "timestamp": "2026-12-14T00:00:00+00:00",
        "client_order_id": "client-preflight", "request_comment": "gdr-client-preflight",
        "symbol": "XAUUSDm", "side": "buy", "requested_lots": 0.01,
        "status": "PREFLIGHT_REJECTED", "reason": "Rejected before broker submission.",
        "order_id": None, "deal_id": None, "position_id": None,
        "submission_attempted": False,
    })
    assert unresolved_submission_attempts(journal) == []


@pytest.mark.parametrize("status", ["FILLED", "CANCELED"])
@pytest.mark.parametrize("field", ["request_comment", "symbol", "side", "requested_lots"])
def test_resolution_identity_mismatch_cannot_clear_lock(tmp_path, status, field):
    journal = tmp_path / "signal_attempts.jsonl"
    attempt = {
        "event": "submission_attempt",
        "bar_timestamp": "bar-identity",
        "client_order_id": "client-identity",
        "request_comment": "gdr-client-identity",
        "symbol": "XAUUSDm",
        "side": "buy",
        "requested_lots": 0.01,
    }
    resolution = {
        "event": "submission_resolved",
        "bar_timestamp": "bar-identity",
        "client_order_id": "client-identity",
        "request_comment": "gdr-client-identity",
        "symbol": "XAUUSDm",
        "side": "buy",
        "requested_lots": 0.01,
        "status": status,
        "order_id": "broker-identity",
        "deal_id": "deal-identity" if status == "FILLED" else None,
        "position_id": "position-identity" if status == "FILLED" else None,
    }
    if status == "FILLED":
        resolution["filled_lots"] = 0.01
    resolution[field] = 0.02 if field == "requested_lots" else "mismatched-value"
    append_jsonl(journal, attempt)
    append_jsonl(journal, resolution)
    with pytest.raises(RuntimeError, match="does not match original attempt|requested_lots does not match"):
        unresolved_submission_attempts(journal)
def test_legacy_attempt_without_identity_cannot_be_resolved(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt",
        "bar_timestamp": "bar-legacy",
        "client_order_id": "client-legacy",
        "requested_lots": 0.01,
    })
    append_jsonl(journal, {
        "event": "submission_resolved",
        "bar_timestamp": "bar-legacy",
        "client_order_id": "client-legacy",
        "request_comment": "gdr-client-legacy",
        "symbol": "XAUUSDm",
        "side": "buy",
        "requested_lots": 0.01,
        "status": "CANCELED",
        "order_id": "broker-legacy",
        "deal_id": None,
        "position_id": None,
    })
    with pytest.raises(RuntimeError, match="does not match original attempt: request_comment"):
        unresolved_submission_attempts(journal)
def test_append_jsonl_calls_fsync(tmp_path, monkeypatch):
    journal = tmp_path / "signal_attempts.jsonl"
    calls = []
    monkeypatch.setattr(exness_auto.os, "fsync", lambda descriptor: calls.append(descriptor))
    append_jsonl(journal, {"event": "submission_attempt", "bar_timestamp": "bar-fsync", "client_order_id": "client-fsync"})
    assert len(calls) == 1
    assert journal.read_text(encoding="utf-8").endswith("\n")


def test_append_jsonl_propagates_fsync_failure(tmp_path, monkeypatch):
    journal = tmp_path / "signal_attempts.jsonl"
    def fail_fsync(descriptor):
        raise OSError("simulated fsync failure")
    monkeypatch.setattr(exness_auto.os, "fsync", fail_fsync)
    with pytest.raises(OSError, match="simulated fsync failure"):
        append_jsonl(journal, {"event": "submission_attempt", "bar_timestamp": "bar-fsync", "client_order_id": "client-fsync"})

def test_journal_failure_prevents_broker_submission(monkeypatch):
    from types import SimpleNamespace

    class FakeBroker:
        called = False

        def place_order(self, order):
            self.called = True
            raise AssertionError("Broker must not be called.")

    broker = FakeBroker()
    order = SimpleNamespace(id="rsi-test-order")
    signal = SimpleNamespace(
        side=SimpleNamespace(value="buy"),
        symbol="XAUUSDm",
    )

    def fail_append(path, record):
        raise OSError("simulated journal disk failure")

    monkeypatch.setattr(exness_auto, "append_jsonl", fail_append)

    with pytest.raises(OSError, match="simulated journal disk failure"):
        exness_auto.submit_order_after_journal(
            broker, order, bar_key="test-bar", signal=signal, lots=0.01
        )

    assert broker.called is False
@pytest.mark.parametrize("raw", ["null", "[]", '"text"', "7"])
def test_valid_json_non_object_journal_record_fails_closed(tmp_path, raw):
    journal = tmp_path / "signal_attempts.jsonl"
    journal.write_text(raw + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="record is invalid"):
        unresolved_submission_attempts(journal)
def test_duplicate_resolution_fails_closed(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    attempt = {
        "event": "submission_attempt",
        "bar_timestamp": "bar-duplicate-resolution",
        "client_order_id": "client-duplicate-resolution",
        "request_comment": "gdr-client-duplicate-resolution",
        "symbol": "XAUUSDm",
        "side": "buy",
        "requested_lots": 0.01,
    }
    resolution = {
        "event": "submission_resolved",
        "bar_timestamp": "bar-duplicate-resolution",
        "client_order_id": "client-duplicate-resolution",
        "request_comment": "gdr-client-duplicate-resolution",
        "symbol": "XAUUSDm",
        "side": "buy",
        "requested_lots": 0.01,
        "status": "FILLED",
        "order_id": "broker-1",
        "deal_id": "deal-1",
        "position_id": "position-1",
        "filled_lots": 0.01,
    }
    append_jsonl(journal, attempt)
    append_jsonl(journal, resolution)
    append_jsonl(journal, resolution)
    with pytest.raises(RuntimeError, match="Orphan"):
        unresolved_submission_attempts(journal)
@pytest.mark.parametrize("field", ["order_id", "deal_id", "position_id"])
@pytest.mark.parametrize("value", ["", "   "])
def test_filled_resolution_rejects_blank_broker_ids(tmp_path, field, value):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt",
        "bar_timestamp": "bar-blank-id",
        "client_order_id": "client-blank-id",
        "requested_lots": 0.01,
    })
    event = {
        "event": "submission_resolved",
        "bar_timestamp": "bar-blank-id",
        "client_order_id": "client-blank-id",
        "status": "FILLED",
        "order_id": "broker-1",
        "deal_id": "deal-1",
        "position_id": "position-1",
        "filled_lots": 0.01,
    }
    event[field] = value
    append_jsonl(journal, event)
    with pytest.raises(RuntimeError, match=f"Filled resolution missing valid {field}"):
        unresolved_submission_attempts(journal)
@pytest.mark.parametrize("volume", [float("nan"), float("inf"), float("-inf")])
def test_filled_resolution_rejects_non_finite_volume(tmp_path, volume):
    import json
    journal = tmp_path / "signal_attempts.jsonl"
    attempt = {
        "event": "submission_attempt",
        "bar_timestamp": "bar-non-finite",
        "client_order_id": "client-non-finite",
        "requested_lots": 0.01,
    }
    event = {
        "event": "submission_resolved",
        "bar_timestamp": "bar-non-finite",
        "client_order_id": "client-non-finite",
        "status": "FILLED",
        "order_id": "broker-1",
        "deal_id": "deal-1",
        "position_id": "position-1",
        "filled_lots": volume,
    }
    journal.write_text(
        json.dumps(attempt) + "\n" + json.dumps(event) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="filled_lots"):
        unresolved_submission_attempts(journal)
def test_broker_exception_leaves_submission_attempt_unresolved(tmp_path, monkeypatch):
    from types import SimpleNamespace
    journal = tmp_path / "signal_attempts.jsonl"
    original_append = exness_auto.append_jsonl
    def write_to_test_journal(path, record):
        original_append(journal, record)
    class FakeBroker:
        calls = 0
        def place_order(self, order):
            self.calls += 1
            raise TimeoutError("simulated broker timeout")
    broker = FakeBroker()
    order = SimpleNamespace(id="rsi-timeout-order")
    signal = SimpleNamespace(
        side=SimpleNamespace(value="BUY"),
        symbol="XAUUSDm",
    )
    monkeypatch.setattr(exness_auto, "append_jsonl", write_to_test_journal)
    with pytest.raises(TimeoutError, match="simulated broker timeout"):
        exness_auto.submit_order_after_journal(
            broker, order, bar_key="timeout-bar", signal=signal, lots=0.01
        )
    unresolved = exness_auto.unresolved_submission_attempts(journal)
    assert broker.calls == 1
    assert len(unresolved) == 1
    assert unresolved[0]["bar_timestamp"] == "timeout-bar"
    assert unresolved[0]["client_order_id"] == "rsi-timeout-order"

def test_filled_resolution_requires_requested_lots(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt",
        "bar_timestamp": "bar-missing-requested",
        "client_order_id": "client-missing-requested",
    })
    append_jsonl(journal, {
        "event": "submission_resolved",
        "bar_timestamp": "bar-missing-requested",
        "client_order_id": "client-missing-requested",
        "status": "FILLED",
        "order_id": "broker-1",
        "deal_id": "deal-1",
        "position_id": "position-1",
        "filled_lots": 0.01,
    })
    with pytest.raises(RuntimeError, match="requested_lots"):
        unresolved_submission_attempts(journal)
@pytest.mark.parametrize("volume", [None, 0, -0.01, True, float("nan"), float("inf")])
def test_filled_resolution_rejects_invalid_requested_lots(tmp_path, volume):
    import json
    journal = tmp_path / "signal_attempts.jsonl"
    attempt = {
        "event": "submission_attempt",
        "bar_timestamp": "bar-invalid-requested",
        "client_order_id": "client-invalid-requested",
        "requested_lots": volume,
    }
    event = {
        "event": "submission_resolved",
        "bar_timestamp": "bar-invalid-requested",
        "client_order_id": "client-invalid-requested",
        "status": "FILLED",
        "order_id": "broker-1",
        "deal_id": "deal-1",
        "position_id": "position-1",
        "filled_lots": 0.01,
    }
    journal.write_text(
        json.dumps(attempt) + "\n" + json.dumps(event) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="requested_lots"):
        unresolved_submission_attempts(journal)
@pytest.mark.parametrize("filled_volume", [0.005, 0.02])
def test_filled_resolution_volume_must_match_requested_lots(tmp_path, filled_volume):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt",
        "bar_timestamp": "bar-volume-mismatch",
        "client_order_id": "client-volume-mismatch",
        "requested_lots": 0.01,
    })
    append_jsonl(journal, {
        "event": "submission_resolved",
        "bar_timestamp": "bar-volume-mismatch",
        "client_order_id": "client-volume-mismatch",
        "status": "FILLED",
        "order_id": "broker-1",
        "deal_id": "deal-1",
        "position_id": "position-1",
        "filled_lots": filled_volume,
    })
    with pytest.raises(RuntimeError, match="does not match requested_lots"):
        unresolved_submission_attempts(journal)
from contextlib import contextmanager


def test_runner_holds_process_lock_for_entire_runtime(monkeypatch):
    events = []

    @contextmanager
    def fake_lock():
        events.append('lock_acquired')
        try:
            yield
        finally:
            events.append('lock_released')

    def fake_runner():
        events.append('runner_started')
        assert events == ['lock_acquired', 'runner_started']
        events.append('runner_finished')

    monkeypatch.setattr(exness_auto, 'execution_process_lock', fake_lock)
    monkeypatch.setattr(exness_auto, '_main_locked', fake_runner)

    exness_auto.main()

    assert events == [
        'lock_acquired',
        'runner_started',
        'runner_finished',
        'lock_released',
    ]

def test_full_fill_resolution_builder_clears_submission_lock(tmp_path):
    from types import SimpleNamespace

    journal = tmp_path / "signal_attempts.jsonl"
    stamp = "2026-12-16T10:00:00+00:00"
    order = SimpleNamespace(id="rsi-20261216100000")
    signal = SimpleNamespace(
        symbol="XAUUSDm",
        side=SimpleNamespace(value="buy"),
    )
    result = SimpleNamespace(
        status=SimpleNamespace(value="FILLED"),
        id="broker-order-123",
        deal_id="deal-123",
        position_id="position-123",
        quantity=0.01,
    )
    append_jsonl(journal, {
        "event": "submission_attempt",
        "bar_timestamp": stamp,
        "client_order_id": order.id,
        "request_comment": "gdr-" + order.id[-24:],
        "symbol": signal.symbol,
        "side": signal.side.value,
        "requested_lots": 0.01,
    })
    resolution = exness_auto.build_full_fill_resolution(
        order, result, bar_key=stamp, signal=signal, lots=0.01
    )
    append_jsonl(journal, resolution)
    assert resolution["request_comment"] == "gdr-" + order.id[-24:]
    assert resolution["symbol"] == "XAUUSDm"
    assert resolution["side"] == "buy"
    assert resolution["requested_lots"] == 0.01
    assert unresolved_submission_attempts(journal) == []


def test_runner_cleanup_disconnects_after_normal_return():
    events = []
    class Broker:
        def disconnect(self):
            events.append("disconnected")
    def runner():
        events.append("runner_finished")
    exness_auto._run_with_broker_cleanup(Broker(), runner)
    assert events == ["runner_finished", "disconnected"]


def test_runner_cleanup_disconnects_after_initialization_failure():
    events = []
    error = RuntimeError("strategy initialization failed")
    class Broker:
        def disconnect(self):
            events.append("disconnected")
    def runner():
        events.append("runner_started")
        raise error
    with pytest.raises(RuntimeError, match="strategy initialization failed") as caught:
        exness_auto._run_with_broker_cleanup(Broker(), runner)
    assert caught.value is error
    assert events == ["runner_started", "disconnected"]


def test_runner_cleanup_preserves_keyboard_interrupt_when_disconnect_fails(capsys):
    events = []
    interrupt = KeyboardInterrupt("stop requested")
    class Broker:
        def disconnect(self):
            events.append("disconnect_attempted")
            raise OSError("shutdown failed")
    def runner():
        events.append("runner_interrupted")
        raise interrupt
    with pytest.raises(KeyboardInterrupt) as caught:
        exness_auto._run_with_broker_cleanup(Broker(), runner)
    assert caught.value is interrupt
    assert events == ["runner_interrupted", "disconnect_attempted"]
    assert "shutdown failed" in capsys.readouterr().out


def test_runner_cleanup_propagates_disconnect_failure_after_normal_return():
    events = []
    class Broker:
        def disconnect(self):
            events.append("disconnect_attempted")
            raise OSError("shutdown failed")
    def runner():
        events.append("runner_finished")
    with pytest.raises(OSError, match="shutdown failed"):
        exness_auto._run_with_broker_cleanup(Broker(), runner)
    assert events == ["runner_finished", "disconnect_attempted"]
