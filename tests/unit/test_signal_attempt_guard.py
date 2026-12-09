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
    append_jsonl(journal, {"event": "submission_attempt", "bar_timestamp": stamp})
    assert unresolved_submission_attempts(journal)
    append_jsonl(journal, {"event": "submission_resolved", "bar_timestamp": stamp})
    assert unresolved_submission_attempts(journal) == []


def test_unresolved_attempt_blocks_other_candles_after_restart(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "submission_attempt",
        "bar_timestamp": "2026-12-08T10:00:00+00:00",
    })
    assert unresolved_submission_attempts(journal)
    assert has_submission_attempt("2026-12-08T11:00:00+00:00", journal) is False


def test_malformed_execution_journal_fails_closed(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    journal.write_text('{"event":"submission_attempt","bar_timestamp":"x"}\\n{bad json\\n', encoding="utf-8")
    with pytest.raises(RuntimeError, match="malformed"):
        unresolved_submission_attempts(journal)
