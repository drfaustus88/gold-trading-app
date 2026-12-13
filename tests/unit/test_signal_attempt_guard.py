import pytest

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
    append_jsonl(journal, {"event": "submission_attempt", "bar_timestamp": stamp, "client_order_id": "order-002"})
    assert unresolved_submission_attempts(journal)
    append_jsonl(journal, {"event": "submission_resolved", "bar_timestamp": stamp, "client_order_id": "order-002", "status": "FILLED"})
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
