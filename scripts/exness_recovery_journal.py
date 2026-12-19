import json
import math
import os
from contextlib import contextmanager
from pathlib import Path

def _validate_new_resolution(event, attempt, allow_preflight=False):
    for field in ("request_comment", "symbol", "side"):
        value = event.get(field)
        original = attempt.get(field)
        if not isinstance(value, str) or not value.strip() or value != original:
            raise RuntimeError(f"Resolution does not match original attempt: {field}.")
    lots = event.get("requested_lots")
    original_lots = attempt.get("requested_lots")
    valid_volume = False
    if (
        not isinstance(lots, bool) and isinstance(lots, (int, float))
        and not isinstance(original_lots, bool)
        and isinstance(original_lots, (int, float))
    ):
        try:
            valid_volume = (
                math.isfinite(lots)
                and math.isfinite(original_lots)
                and math.isclose(lots, original_lots, rel_tol=1e-8, abs_tol=1e-8)
            )
        except (OverflowError, ValueError):
            valid_volume = False
    if not valid_volume:
        raise RuntimeError("Resolution does not match original requested volume.")
    status = event.get("status")
    allowed = {"FILLED", "CANCELED", "EXPIRED", "REJECTED"}
    if allow_preflight:
        allowed.add("PREFLIGHT_REJECTED")
    if status not in allowed:
        raise RuntimeError("Invalid resolution status.")
    required_fields = ["bar_timestamp", "timestamp", "client_order_id", "reason"]
    if status != "PREFLIGHT_REJECTED":
        required_fields.append("order_id")
    for field in required_fields:
        value = event.get(field)
        if not isinstance(value, str) or not value.strip():
            raise RuntimeError(f"Invalid resolution field: {field}.")
    if status == "PREFLIGHT_REJECTED":
        if event.get("submission_attempted") is not False:
            raise RuntimeError("Historical preflight resolution lacks proof no submission was attempted.")
        for field in ("order_id", "deal_id", "position_id"):
            if field not in event or event[field] is not None:
                raise RuntimeError(f"Preflight resolution must have null {field}.")
        if "filled_lots" in event:
            raise RuntimeError("Preflight resolution must not contain filled volume.")
        return
    if status == "FILLED":
        for field in ("deal_id", "position_id"):
            value = event.get(field)
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError(f"Filled resolution missing {field}.")
        lots = event.get("filled_lots")
        if isinstance(lots, bool) or not isinstance(lots, (int, float)):
            raise RuntimeError("Invalid filled volume.")
        try:
            finite = math.isfinite(lots)
        except OverflowError:
            raise RuntimeError("Invalid filled volume.")
        if not finite or lots <= 0:
            raise RuntimeError("Invalid filled volume.")
        if not math.isclose(
            lots, event["requested_lots"], rel_tol=1e-8, abs_tol=1e-8
        ):
            raise RuntimeError("Filled volume does not match requested volume.")
    else:
        if "deal_id" not in event or event["deal_id"] is not None:
            raise RuntimeError("Terminal resolution has deal evidence.")
        if "position_id" not in event or event["position_id"] is not None:
            raise RuntimeError("Terminal resolution has position evidence.")
        if "filled_lots" in event:
            raise RuntimeError("Terminal resolution must not contain filled volume.")


@contextmanager
def execution_process_lock(path=Path("data/.exness_execution.lock")):
    """Hold a non-blocking OS-level lock for one execution/recovery process."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = path.open("a+b")
    acquired = False
    lock_kind = None
    try:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            lock_kind = "windows"
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError(
                    "Another execution or recovery process holds the Exness process lock."
                ) from exc
        elif os.name == "posix":
            import fcntl
            lock_kind = "posix"
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError(
                    "Another execution or recovery process holds the Exness process lock."
                ) from exc
        else:
            raise RuntimeError("This platform has no supported Exness process-lock implementation.")
        acquired = True
        yield
    finally:
        if acquired:
            try:
                if lock_kind == "windows":
                    import msvcrt
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                elif lock_kind == "posix":
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
            finally:
                stream.close()
        else:
            stream.close()

RESOLVING_STATUSES = {'FILLED', 'CANCELED', 'EXPIRED', 'REJECTED', 'PREFLIGHT_REJECTED'}

def append_confirmed_resolutions(path, reconciliation, *, lock_held=False):
    """Serialize journal validation and append against all execution processes."""
    if lock_held:
        return _append_confirmed_resolutions_locked(path, reconciliation)
    with execution_process_lock():
        return _append_confirmed_resolutions_locked(path, reconciliation)
def _append_confirmed_resolutions_locked(path, reconciliation):
    path = Path(path)
    rows = []
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                raise RuntimeError('Empty journal line; recovery stopped.')
            row = json.loads(line)
            if not isinstance(row, dict) or not isinstance(row.get('event'), str):
                raise RuntimeError('Invalid journal record; recovery stopped.')
            rows.append(row)
    pending = {}
    seen_bars = set()
    seen_client_ids = set()
    for row in rows:
        key = row.get('bar_timestamp')
        if not isinstance(key, str) or not key:
            raise RuntimeError('Journal record missing bar timestamp.')
        if row['event'] not in {'submission_attempt', 'submission_resolved'}:
            raise RuntimeError('Unknown recovery journal event; recovery stopped.')
        if row['event'] == 'submission_attempt':
            client_id = row.get('client_order_id')
            if not isinstance(client_id, str) or not client_id:
                raise RuntimeError('Attempt missing client order ID; recovery stopped.')
            if key in seen_bars:
                raise RuntimeError('Duplicate bar timestamp; recovery stopped.')
            if client_id in seen_client_ids:
                raise RuntimeError('Duplicate client order ID; recovery stopped.')
            seen_bars.add(key)
            seen_client_ids.add(client_id)
            pending[key] = row
        elif row['event'] == 'submission_resolved':
            attempt = pending.get(key)
            if attempt is None:
                raise RuntimeError('Orphan or duplicate resolution; recovery stopped.')
            if row.get('client_order_id') != attempt.get('client_order_id'):
                raise RuntimeError('Resolution client ID mismatch; recovery stopped.')
            if row.get('status') not in RESOLVING_STATUSES:
                raise RuntimeError('Invalid resolution status; recovery stopped.')
            _validate_new_resolution(row, attempt, allow_preflight=True)
            pending.pop(key)
    events = reconciliation.get('resolved_events')
    if not isinstance(events, list):
        raise RuntimeError('Invalid recovery result.')
    accepted = []
    accepted_bars = set()
    accepted_client_ids = set()
    for event in events:
        if not isinstance(event, dict) or event.get('event') != 'submission_resolved':
            raise RuntimeError('Invalid resolution event.')
        key = event.get('bar_timestamp')
        client_id = event.get('client_order_id')
        if (
            (isinstance(key, str) and key in accepted_bars)
            or (isinstance(client_id, str) and client_id in accepted_client_ids)
        ):
            raise RuntimeError('Duplicate resolution event in reconciliation result; recovery stopped.')
        attempt = pending.get(key)
        if attempt is None or client_id != attempt.get('client_order_id'):
            continue
        if event.get('status') not in RESOLVING_STATUSES:
            continue
        _validate_new_resolution(event, attempt)
        accepted.append(event)
        accepted_bars.add(key)
        accepted_client_ids.add(client_id)
        pending.pop(key)
    if accepted:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as stream:
            for event in accepted:
                stream.write(json.dumps(event, sort_keys=True, allow_nan=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
    return len(accepted)
