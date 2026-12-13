import json
import pytest

from scripts.exness_recovery_journal import append_confirmed_resolutions

def attempt(bar="bar-001", client="order-001"):
    return {"event": "submission_attempt", "bar_timestamp": bar, "client_order_id": client}

def resolution(bar="bar-001", client="order-001", status="FILLED"):
    return {"event": "submission_resolved", "bar_timestamp": bar, "client_order_id": client, "status": status}

def write_journal(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

def test_duplicate_pending_bar_timestamp_stops_without_modifying_journal(tmp_path):
    path = tmp_path / "journal.jsonl"
    write_journal(path, [attempt(client="order-001"), attempt(client="order-002")])
    original = path.read_bytes()
    with pytest.raises(RuntimeError):
        append_confirmed_resolutions(path, {"resolved_events": [resolution()]})
    assert path.read_bytes() == original

def test_duplicate_pending_client_order_id_stops_without_modifying_journal(tmp_path):
    path = tmp_path / "journal.jsonl"
    write_journal(path, [attempt(bar="bar-001"), attempt(bar="bar-002")])
    original = path.read_bytes()
    with pytest.raises(RuntimeError):
        append_confirmed_resolutions(path, {"resolved_events": []})
    assert path.read_bytes() == original

def test_confirmed_resolution_is_appended_once(tmp_path):
    path = tmp_path / "journal.jsonl"
    write_journal(path, [attempt()])
    count = append_confirmed_resolutions(path, {"resolved_events": [resolution()]})
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert count == 1
    assert len(rows) == 2
    assert rows[-1]["status"] == "FILLED"

def test_partial_and_unknown_events_are_not_appended(tmp_path):
    path = tmp_path / "journal.jsonl"
    write_journal(path, [attempt()])
    original = path.read_bytes()
    count = append_confirmed_resolutions(path, {"resolved_events": [resolution(status="PARTIAL"), resolution(status="UNKNOWN")]})
    assert count == 0
    assert path.read_bytes() == original

def test_mismatched_client_id_is_not_appended(tmp_path):
    path = tmp_path / "journal.jsonl"
    write_journal(path, [attempt()])
    count = append_confirmed_resolutions(path, {"resolved_events": [resolution(client="wrong-order")]})
    assert count == 0
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1


def test_orphan_resolution_fails_closed_without_modifying_journal(tmp_path):
    path = tmp_path / 'journal.jsonl'
    write_journal(path, [resolution()])
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match='Orphan or duplicate'):
        append_confirmed_resolutions(path, {'resolved_events': []})
    assert path.read_bytes() == before

def test_duplicate_historical_resolution_fails_closed(tmp_path):
    path = tmp_path / 'journal.jsonl'
    write_journal(path, [attempt(), resolution(), resolution()])
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match='Orphan or duplicate'):
        append_confirmed_resolutions(path, {'resolved_events': []})
    assert path.read_bytes() == before

def test_resolved_bar_timestamp_cannot_be_reused(tmp_path):
    path = tmp_path / 'journal.jsonl'
    write_journal(path, [attempt(), resolution(), attempt(client='order-002')])
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match='Duplicate bar timestamp'):
        append_confirmed_resolutions(path, {'resolved_events': []})
    assert path.read_bytes() == before

def test_resolved_client_order_id_cannot_be_reused(tmp_path):
    path = tmp_path / 'journal.jsonl'
    write_journal(path, [attempt(), resolution(), attempt(bar='bar-002')])
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match='Duplicate client order ID'):
        append_confirmed_resolutions(path, {'resolved_events': []})
    assert path.read_bytes() == before

def test_invalid_historical_resolution_status_fails_closed(tmp_path):
    path = tmp_path / 'journal.jsonl'
    write_journal(path, [attempt(), resolution(status='PARTIAL')])
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match='Invalid resolution status'):
        append_confirmed_resolutions(path, {'resolved_events': []})
    assert path.read_bytes() == before


def test_preflight_rejection_is_valid_historical_resolution(tmp_path):
    path = tmp_path / 'journal.jsonl'
    write_journal(path, [attempt(), resolution(status='PREFLIGHT_REJECTED')])
    before = path.read_bytes()
    assert append_confirmed_resolutions(path, {'resolved_events': []}) == 0
    assert path.read_bytes() == before


def test_unknown_historical_event_fails_closed_without_modifying_journal(tmp_path):
    path = tmp_path / 'journal.jsonl'
    write_journal(path, [attempt(), {'event': 'mystery_event', 'bar_timestamp': 'bar-002'}])
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match='Unknown recovery journal event'):
        append_confirmed_resolutions(path, {'resolved_events': []})
    assert path.read_bytes() == before
