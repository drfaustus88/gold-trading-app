from __future__ import annotations

import html
import json
from pathlib import Path


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            rows.append(value)
    return rows


def render_chart(
    bars_path: Path = Path("data/market_bars.jsonl"),
    trades_path: Path = Path("data/trade_events.jsonl"),
    output_path: Path = Path("data/live_trade_chart.html"),
) -> Path:
    bars = _read_jsonl(bars_path)[-240:]
    trades = [row for row in _read_jsonl(trades_path) if row.get("event") == "fill"]
    width, height, pad = 1100, 560, 64
    values = [float(row["close"]) for row in bars if _finite(row.get("close"))]
    for trade in trades:
        for key in ("price", "stop_loss", "take_profit"):
            if _finite(trade.get(key)):
                values.append(float(trade[key]))
    low = min(values) if values else 0.0
    high = max(values) if values else 1.0
    if high <= low:
        high = low + 1.0
    xspan = max(1, len(bars) - 1)
    plot_w, plot_h = width - 2 * pad, height - 2 * pad
    def point(index: int, value: float) -> tuple[float, float]:
        x = pad + (index / xspan) * plot_w
        y = pad + ((high - value) / (high - low)) * plot_h
        return x, y
    coords = []
    for i, row in enumerate(bars):
        if _finite(row.get("close")):
            x, y = point(i, float(row["close"]))
            coords.append(f"{x:.1f},{y:.1f}")
    polyline = " ".join(coords)
    markers = []
    index_by_stamp = {str(row.get("timestamp")): i for i, row in enumerate(bars)}
    for trade in trades:
        index = index_by_stamp.get(str(trade.get("bar_timestamp")))
        if index is None:
            continue
        price = trade.get("price")
        if not _finite(price):
            continue
        x, y = point(index, float(price))
        label = html.escape(str(trade.get("side", "")).upper())
        markers.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#16a34a" stroke="#ffffff" stroke-width="2" />'
            f'<text x="{x + 10:.1f}" y="{y - 10:.1f}" fill="#e5e7eb" font-size="13">{label}</text>'
        )
    levels = []
    for trade in trades:
        index = index_by_stamp.get(str(trade.get("bar_timestamp")))
        if index is None:
            continue
        for key, label, stroke in (
            ("stop_loss", "SL", "#f97316"),
            ("take_profit", "TP", "#22c55e"),
        ):
            if _finite(trade.get(key)):
                y = point(index, float(trade[key]))[1]
                levels.append(
                    f'<line x1="{pad}" y1="{y:.1f}" x2="{width-pad}" y2="{y:.1f}" stroke="{stroke}" stroke-dasharray="7 5" opacity="0.8" />'
                    f'<text x="{width-pad-28}" y="{y-5:.1f}" fill="{stroke}" font-size="12">{label}</text>'
                )
    latest = "No market data recorded yet. Start the Exness monitor on the Windows MT5 machine."
    if bars:
        latest = f"Latest closed candle: {html.escape(str(bars[-1].get('timestamp', 'unknown')))} | close {float(bars[-1]['close']):.3f}"
    rows = []
    for trade in trades[-20:][::-1]:
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(trade.get('timestamp', '')))}</td>"
            f"<td>{html.escape(str(trade.get('side', '')).upper())}</td>"
            f"<td>{html.escape(str(trade.get('status', '')))}</td>"
            f"<td>{float(trade.get('price', 0)):.3f}</td>"
            f"<td>{float(trade.get('lots', 0)):.2f}</td>"
            "</tr>"
        )
    table = "".join(rows) or '<tr><td colspan="5">No confirmed demo fills recorded.</td></tr>'
    svg = (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="XAUUSDm market close chart">'
        f'<rect width="{width}" height="{height}" fill="#111827" />'
        f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height-pad}" stroke="#64748b" />'
        f'<line x1="{pad}" y1="{height-pad}" x2="{width-pad}" y2="{height-pad}" stroke="#64748b" />'
        f'<text x="{pad}" y="30" fill="#e5e7eb" font-size="18">XAUUSDm · closed H1 prices</text>'
        f'<text x="{pad}" y="{height-18}" fill="#9ca3af" font-size="13">{low:.3f}</text>'
        f'<text x="{width-pad-90}" y="{height-18}" fill="#9ca3af" font-size="13">{high:.3f}</text>'
        f'<polyline points="{polyline}" fill="none" stroke="#38bdf8" stroke-width="2.5" />'
        + "".join(levels)
        + "".join(markers)
        + "</svg>"
    )
    document = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta http-equiv="refresh" content="20">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gold Monitor — Demo Trade Chart</title>
<style>body{{margin:0;padding:24px;background:#030712;color:#e5e7eb;font:15px Arial,sans-serif}}
main{{max-width:1100px;margin:auto}}svg{{width:100%;height:auto;border-radius:12px}}
table{{width:100%;border-collapse:collapse;margin-top:18px}}td,th{{padding:10px;border-bottom:1px solid #374151;text-align:left}}
.note{{color:#9ca3af}}h1{{font-size:24px}}</style></head>
<body><main><h1>Gold Trading Monitor — DEMO</h1>
<p class="note">Read-only chart view. Green markers are confirmed MT5 fills, not signals or simulated orders. Refreshes every 20 seconds.</p>
{svg}<p>{latest}</p><h2>Confirmed fills</h2>
<table><thead><tr><th>Time</th><th>Side</th><th>Status</th><th>Fill price</th><th>Lots</th></tr></thead>
<tbody>{table}</tbody></table></main></body></html>'''
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(document, encoding="utf-8")
    return output_path


def _finite(value: object) -> bool:
    try:
        return not isinstance(value, bool) and float(value) == float(value) and abs(float(value)) != float("inf")
    except (TypeError, ValueError, OverflowError):
        return False


if __name__ == "__main__":
    print(render_chart().resolve())
