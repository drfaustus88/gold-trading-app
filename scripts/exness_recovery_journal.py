import json
from pathlib import Path

RESOLVING_STATUSES = {'FILLED', 'CANCELED', 'EXPIRED', 'REJECTED'}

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
    for row in rows:
        key = row.get('bar_timestamp')
        if not isinstance(key, str) or not key:
            raise RuntimeError('Journal record missing bar timestamp.')
        if row['event'] == 'submission_attempt':
            pending[key] = row
        elif row['event'] == 'submission_resolved':
            attempt = pending.get(key)
            if attempt is not None and row.get('client_order_id') != attempt.get('client_order_id'):
                raise RuntimeError('Resolution client ID mismatch; recovery stopped.')
            pending.pop(key, None)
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
        accepted.append(event)
        pending.pop(key)
    if accepted:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as stream:
            for event in accepted:
                stream.write(json.dumps(event, sort_keys=True, allow_nan=False) + '\n')
    return len(accepted)
