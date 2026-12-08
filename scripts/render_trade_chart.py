from __future__ import annotations

import html
import json
from datetime import datetime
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
    events = _read_jsonl(trades_path)
    trades = [row for row in events if row.get("event") == "fill"]
    closes = [row for row in events if row.get("event") == "close"]
    snapshots_path = bars_path.parent / "account_snapshots.jsonl"
    snapshots = [row for row in _read_jsonl(snapshots_path)
                 if _finite(row.get("equity")) and _finite(row.get("balance"))]
    width, height, pad = 1100, 560, 64
    values = [float(row["close"]) for row in bars if _finite(row.get("close"))]
    for trade in trades:
        for key in ("price", "stop_loss", "take_profit"):
            if _finite(trade.get(key)):
                values.append(float(trade[key]))
    for close in closes:
        if _finite(close.get("price")):
            values.append(float(close["price"]))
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
    exit_markers = []
    def parse_time(value):
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None

    bar_times = [(parse_time(row.get("timestamp")), i) for i, row in enumerate(bars)]
    for close in closes:
        close_time = parse_time(close.get("timestamp"))
        if close_time is None or not bar_times:
            continue
        candidates = [(abs((stamp - close_time).total_seconds()), index)
                      for stamp, index in bar_times if stamp is not None]
        if not candidates:
            continue
        distance_seconds, index = min(candidates)
        # Do not pin an old closing deal to an unrelated recent candle.
        if distance_seconds > 72 * 60 * 60:
            continue
        price = close.get("price")
        if not _finite(price):
            continue
        x, y = point(index, float(price))
        pnl = float(close.get("realized_pnl", 0.0))
        label = ("+" if pnl >= 0 else "") + f"{pnl:.2f}"
        exit_markers.append(
            f'<rect x="{x-6:.1f}" y="{y-6:.1f}" width="12" height="12" fill="#a78bfa" stroke="#ffffff" stroke-width="1.5" />'
            f'<text x="{x+10:.1f}" y="{y+18:.1f}" fill="#c4b5fd" font-size="12">EXIT {html.escape(label)}</text>'
        )

    equity_svg = ""
    if snapshots:
        ew, eh, ep = 1100, 260, 64
        equity_values = [float(row["equity"]) for row in snapshots[-240:]]
        elo, ehi = min(equity_values), max(equity_values)
        if ehi <= elo:
            ehi = elo + 1.0
        epoints = []
        selected = snapshots[-240:]
        for i, row in enumerate(selected):
            x = ep + (i / max(1, len(selected)-1)) * (ew - 2*ep)
            y = ep + ((ehi - float(row["equity"])) / (ehi - elo)) * (eh - 2*ep)
            epoints.append(f"{x:.1f},{y:.1f}")
        equity_svg = (
            f'<svg viewBox="0 0 {ew} {eh}" role="img" aria-label="Demo account equity history">'
            f'<rect width="{ew}" height="{eh}" fill="#111827" />'
            f'<text x="{ep}" y="30" fill="#e5e7eb" font-size="18">DEMO ACCOUNT EQUITY (USD)</text>'
            f'<text x="{ep}" y="{eh-16}" fill="#9ca3af" font-size="13">{elo:.2f}</text>'
            f'<text x="{ew-ep-90}" y="{eh-16}" fill="#9ca3af" font-size="13">{ehi:.2f}</text>'
            f'<polyline points="{" ".join(epoints)}" fill="none" stroke="#fbbf24" stroke-width="2.5" />'
            f'</svg>'
        )
    drawdown_svg = ""
    account_summary = "No account snapshots recorded yet."
    if snapshots:
        latest_snapshot = snapshots[-1]
        current_dd = latest_snapshot.get("daily_drawdown_pct")
        dd_text = f"{float(current_dd):.2f}%" if _finite(current_dd) else "baseline unavailable"
        account_summary = (
            f"Latest balance: USD {float(latest_snapshot['balance']):.2f} | "
            f"Equity: USD {float(latest_snapshot['equity']):.2f} | "
            f"Daily drawdown: {dd_text}"
        )
        valid_dd = [row for row in snapshots if _finite(row.get("daily_drawdown_pct"))]
        if valid_dd:
            dw, dh, dp = 1100, 240, 64
            dd_values = [float(row["daily_drawdown_pct"]) for row in valid_dd[-240:]]
            dlo, dhi = min(0.0, min(dd_values)), max(dd_values)
            if dhi <= dlo:
                dhi = dlo + 1.0
            dpoints = []
            selected_dd = valid_dd[-240:]
            for i, row in enumerate(selected_dd):
                x = dp + (i / max(1, len(selected_dd)-1)) * (dw - 2*dp)
                y = dp + ((dhi - float(row["daily_drawdown_pct"])) / (dhi - dlo)) * (dh - 2*dp)
                dpoints.append(f"{x:.1f},{y:.1f}")
            drawdown_svg = (
                f'<svg viewBox="0 0 {dw} {dh}" role="img" aria-label="Daily drawdown history">'
                f'<rect width="{dw}" height="{dh}" fill="#111827" />'
                f'<text x="{dp}" y="30" fill="#e5e7eb" font-size="18">DAILY DRAWDOWN (%)</text>'
                f'<text x="{dp}" y="{dh-16}" fill="#9ca3af" font-size="13">{dlo:.2f}%</text>'
                f'<text x="{dw-dp-70}" y="{dh-16}" fill="#9ca3af" font-size="13">{dhi:.2f}%</text>'
                f'<polyline points="{" ".join(dpoints)}" fill="none" stroke="#fb7185" stroke-width="2.5" />'
                f'</svg>'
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
    close_rows = []
    for close in closes[-20:][::-1]:
        pnl = float(close.get("realized_pnl", 0.0))
        close_rows.append(
            "<tr>"
            f"<td>{html.escape(str(close.get('timestamp', '')))}</td>"
            f"<td>{html.escape(str(close.get('side', '')).upper())}</td>"
            f"<td>{float(close.get('price', 0)):.3f}</td>"
            f"<td>{float(close.get('lots', 0)):.2f}</td>"
            f"<td>{pnl:+.2f}</td>"
            "</tr>"
        )
    close_table = "".join(close_rows) or '<tr><td colspan="5">No confirmed closing deals recorded.</td></tr>'
    net_realized = sum(float(row.get("realized_pnl", 0.0)) for row in closes)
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
        + "".join(exit_markers)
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
{svg}<p>{latest}</p><p class="note">{account_summary}</p>{equity_svg}{drawdown_svg}<h2>Confirmed fills</h2>
<table><thead><tr><th>Time</th><th>Side</th><th>Status</th><th>Fill price</th><th>Lots</th></tr></thead>
<tbody>{table}</tbody></table>
<h2>Closed trades</h2><p class="note">Net realized P/L from MT5 closing deals: USD {net_realized:+.2f} (includes recorded profit, commission, swap and fees).</p>
<table><thead><tr><th>Exit time</th><th>Closed side</th><th>Exit price</th><th>Lots</th><th>Net P/L USD</th></tr></thead>
<tbody>{close_table}</tbody></table></main></body></html>'''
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
