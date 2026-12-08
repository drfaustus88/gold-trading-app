from scripts.exness_auto import has_submission_attempt, append_jsonl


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

    # A fresh function call simulates the runner restarting.
    assert has_submission_attempt(stamp, journal) is True
    assert has_submission_attempt("2026-12-08T11:00:00+00:00", journal) is False


def test_non_submission_journal_events_do_not_block_bar(tmp_path):
    journal = tmp_path / "signal_attempts.jsonl"
    append_jsonl(journal, {
        "event": "fill",
        "bar_timestamp": "2026-12-08T10:00:00+00:00",
    })

    assert has_submission_attempt("2026-12-08T10:00:00+00:00", journal) is False
