import json
import math
from pathlib import Path

def _validate_new_resolution(event):
    status = event.get("status")
    if status not in {"FILLED", "CANCELED", "EXPIRED", "REJECTED"}:
        raise RuntimeError("Invalid new broker resolution status.")
    for field in ("bar_timestamp", "timestamp", "client_order_id", "reason", "order_id"):
        value = event.get(field)
        if not isinstance(value, str) or not value.strip():
            raise RuntimeError(f"Invalid resolution field: {field}.")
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
    else:
        if "deal_id" not in event or event["deal_id"] is not None:
            raise RuntimeError("Terminal resolution has deal evidence.")
        if "position_id" not in event or event["position_id"] is not None:
            raise RuntimeError("Terminal resolution has position evidence.")
        if "filled_lots" in event:
            raise RuntimeError("Terminal resolution must not contain filled volume.")


RESOLVING_STATUSES = {'FILLED', 'CANCELED', 'EXPIRED', 'REJECTED', 'PREFLIGHT_REJECTED'}

def append_confirmed_resolutions(path, reconciliation):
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
            pending.pop(key)
    events = reconciliation.get('resolved_events')
    if not isinstance(events, list):
        raise RuntimeError('Invalid recovery result.')
    accepted = []
    for event in events:
        if not isinstance(event, dict) or event.get('event') != 'submission_resolved':
            raise RuntimeError('Invalid resolution event.')
        key = event.get('bar_timestamp')
        attempt = pending.get(key)
        if attempt is None or event.get('client_order_id') != attempt.get('client_order_id'):
            continue
        if event.get('status') not in RESOLVING_STATUSES:
            continue
        _validate_new_resolution(event)
        accepted.append(event)
        pending.pop(key)
    if accepted:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as stream:
            for event in accepted:
                stream.write(json.dumps(event, sort_keys=True, allow_nan=False) + '\n')
    return len(accepted)
