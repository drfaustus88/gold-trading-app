from __future__ import annotations

import html
import json
from datetime import datetime, timedelta, timezone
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


def _finite(value: object) -> bool:
    try:
        number = float(value)
        return not isinstance(value, bool) and number == number and abs(number) != float("inf")
    except (TypeError, ValueError, OverflowError):
        return False


def _rsi(values: list[float], period: int = 14) -> list[float | None]:
    result: list[float | None] = [None] * len(values)
    if len(values) <= period:
        return result
    gains = [max(values[i] - values[i - 1], 0.0) for i in range(1, len(values))]
    losses = [max(values[i - 1] - values[i], 0.0) for i in range(1, len(values))]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    def calculate(gain: float, loss: float) -> float:
        if loss == 0:
            return 100.0 if gain > 0 else 50.0
        rs = gain / loss
        return 100.0 - 100.0 / (1.0 + rs)

    result[period] = calculate(avg_gain, avg_loss)
    for i in range(period + 1, len(values)):
        j = i - 1
        avg_gain = (avg_gain * (period - 1) + gains[j]) / period
        avg_loss = (avg_loss * (period - 1) + losses[j]) / period
        result[i] = calculate(avg_gain, avg_loss)
    return result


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
    snapshots = [
        row for row in _read_jsonl(snapshots_path)
        if _finite(row.get("equity")) and _finite(row.get("balance"))
    ]

    candles = []
    for row in bars:
        if not _finite(row.get("close")) or row.get("timestamp") is None:
            continue
        c = float(row["close"])
        if all(_finite(row.get(k)) for k in ("open", "high", "low")):
            o, h, l = (float(row[k]) for k in ("open", "high", "low"))
            if h >= max(o, c, l) and l <= min(o, c, h):
                candles.append((row, o, h, l, c))
        else:
            # Close-only record: zero-range placeholder, not invented OHLC data.
            candles.append((row, c, c, c, c))
    bars = [item[0] for item in candles]
    rsi_values = _rsi([item[4] for item in candles], 14)

    width, height, pad = 1100, 610, 64
    values = [v for _, o, h, l, c in candles for v in (o, h, l, c)]
    for trade in trades:
        for key in ("price", "stop_loss", "take_profit"):
            if _finite(trade.get(key)):
                values.append(float(trade[key]))
    for close in closes:
        if _finite(close.get("price")):
            values.append(float(close["price"]))
    low, high = (min(values), max(values)) if values else (0.0, 1.0)
    if high <= low:
        high = low + 1.0
    xspan = max(1, len(candles) - 1)
    plot_w, plot_h = width - 2 * pad, height - 2 * pad

    def point(index: int, value: float) -> tuple[float, float]:
        return (
            pad + index / xspan * plot_w,
            pad + (high - value) / (high - low) * plot_h,
        )

    # South African Standard Time (UTC+2)
    sast = timezone(timedelta(hours=2), "SAST")
    time_labels = []
    if candles:
        label_count = min(6, len(candles))
        label_indices = sorted({round(i * (len(candles) - 1) / max(1, label_count - 1)) for i in range(label_count)})
        for index in label_indices:
            stamp = candles[index][0].get("timestamp")
            try:
                parsed = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                label = parsed.astimezone(sast).strftime("%d %b %H:%M")
                x = pad + index / xspan * plot_w
                time_labels.append("<text x=\"" + format(x, ".1f") + "\" y=\"" + str(height-pad+24) + "\" text-anchor=\"middle\" fill=\"#9ca3af\" font-size=\"12\">" + html.escape(label) + "</text>")
            except (TypeError, ValueError, OverflowError):
                continue
    time_axis = "".join(time_labels)
    candle_width = max(3.0, min(12.0, plot_w / max(1, len(candles)) * 0.62))
    candle_svg = []
    for i, (_, o, h, l, c) in enumerate(candles):
        x, yo = point(i, o)
        _, yh = point(i, h)
        _, yl = point(i, l)
        _, yc = point(i, c)
        color = "#22c55e" if c >= o else "#ef4444"
        candle_svg.append(
            f'<line x1="{x:.1f}" y1="{yh:.1f}" x2="{x:.1f}" y2="{yl:.1f}" stroke="{color}" stroke-width="1.5"/>'
            f'<rect x="{x-candle_width/2:.1f}" y="{min(yo,yc):.1f}" width="{candle_width:.1f}" '
            f'height="{max(1.5,abs(yc-yo)):.1f}" fill="{color}" stroke="{color}"/>'
        )

    index_by_stamp = {str(row.get("timestamp")): i for i, row in enumerate(bars)}
    markers, levels = [], []
    for trade in trades:
        index = index_by_stamp.get(str(trade.get("bar_timestamp")))
        if index is None or index >= len(candles) or not _finite(trade.get("price")):
            continue
        x, y = point(index, float(trade["price"]))
        side = html.escape(str(trade.get("side", "")).upper())
        markers.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#16a34a" stroke="#fff" stroke-width="2"/>'
            f'<text x="{x+10:.1f}" y="{y-10:.1f}" fill="#e5e7eb" font-size="13">{side}</text>'
        )
        for key, label, stroke in (
            ("stop_loss", "SL", "#f97316"), ("take_profit", "TP", "#22c55e")
        ):
            if _finite(trade.get(key)):
                yy = point(index, float(trade[key]))[1]
                levels.append(
                    f'<line x1="{pad}" y1="{yy:.1f}" x2="{width-pad}" y2="{yy:.1f}" '
                    f'stroke="{stroke}" stroke-dasharray="7 5" opacity="0.8"/>'
                    f'<text x="{width-pad-28}" y="{yy-5:.1f}" fill="{stroke}" font-size="12">{label}</text>'
                )

    def parse_time(value):
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except (TypeError, ValueError):
            return None

    exit_markers = []
    bar_times = [(parse_time(row.get("timestamp")), i) for i, row in enumerate(bars)]
    for close in closes:
        close_time = parse_time(close.get("timestamp"))
        if close_time is None or not bar_times or not _finite(close.get("price")):
            continue
        candidates = [
            (abs((stamp - close_time).total_seconds()), index)
            for stamp, index in bar_times if stamp is not None
        ]
        if not candidates:
            continue
        distance, index = min(candidates)
        if distance > 72 * 60 * 60:
            continue
        x, y = point(index, float(close["price"]))
        pnl = float(close.get("realized_pnl", 0.0))
        label = ("+" if pnl >= 0 else "") + f"{pnl:.2f}"
        exit_markers.append(
            f'<rect x="{x-6:.1f}" y="{y-6:.1f}" width="12" height="12" fill="#a78bfa" stroke="#fff"/>'
            f'<text x="{x+10:.1f}" y="{y+18:.1f}" fill="#c4b5fd" font-size="12">EXIT {html.escape(label)}</text>'
        )

    svg = (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="XAUUSDm H1 candlestick chart">'
        f'<rect width="{width}" height="{height}" fill="#111827"/>'
        f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height-pad}" stroke="#64748b"/>'
        f'<line x1="{pad}" y1="{height-pad}" x2="{width-pad}" y2="{height-pad}" stroke="#64748b"/>'
        f'<text x="{pad}" y="30" fill="#e5e7eb" font-size="18">XAUUSDm - H1 JAPANESE CANDLESTICKS</text>'
        f'<text x="{pad}" y="{height-18}" fill="#9ca3af" font-size="13">{low:.3f}</text>'
        f'<text x="{width-pad-90}" y="{height-18}" fill="#9ca3af" font-size="13">{high:.3f}</text>'
        + "".join(candle_svg) + time_axis + "".join(levels) + "".join(markers) + "".join(exit_markers)
        + "</svg>"
    )

    rw, rh, rp = 1100, 230, 64
    def rsi_y(value: float) -> float:
        return rp + (100.0 - value) / 100.0 * (rh - 2 * rp)
    rsi_points = []
    for i, value in enumerate(rsi_values):
        if value is not None:
            x = rp + i / max(1, len(rsi_values)-1) * (rw - 2 * rp)
            rsi_points.append(f"{x:.1f},{rsi_y(value):.1f}")
    y30, y70 = rsi_y(30), rsi_y(70)
    rsi_svg = (
        f'<svg viewBox="0 0 {rw} {rh}" role="img" aria-label="RSI 14 indicator">'
        f'<rect width="{rw}" height="{rh}" fill="#111827"/>'
        f'<text x="{rp}" y="30" fill="#e5e7eb" font-size="18">RSI (14) - WILDER</text>'
        f'<line x1="{rp}" y1="{y70:.1f}" x2="{rw-rp}" y2="{y70:.1f}" stroke="#f97316" stroke-dasharray="7 5"/>'
        f'<line x1="{rp}" y1="{y30:.1f}" x2="{rw-rp}" y2="{y30:.1f}" stroke="#22c55e" stroke-dasharray="7 5"/>'
        f'<text x="{rw-rp+5}" y="{y70+4:.1f}" fill="#f97316" font-size="12">70</text>'
        f'<text x="{rw-rp+5}" y="{y30+4:.1f}" fill="#22c55e" font-size="12">30</text>'
        f'<polyline points="{" ".join(rsi_points)}" fill="none" stroke="#38bdf8" stroke-width="2.5"/>'
        f'<text x="{rp}" y="{rh-12}" fill="#9ca3af" font-size="12">0</text>'
        f'<text x="{rw-rp-20}" y="{rh-12}" fill="#9ca3af" font-size="12">100</text></svg>'
    )

    equity_svg = ""
    account_summary = "No account snapshots recorded yet."
    if snapshots:
        ew, eh, ep = 1100, 260, 64
        selected = snapshots[-240:]
        eq = [float(row["equity"]) for row in selected]
        elo, ehi = min(eq), max(eq)
        if ehi <= elo:
            ehi = elo + 1.0
        pts = []
        for i, row in enumerate(selected):
            x = ep + i / max(1, len(selected)-1) * (ew-2*ep)
            y = ep + (ehi-float(row["equity"])) / (ehi-elo) * (eh-2*ep)
            pts.append(f"{x:.1f},{y:.1f}")
        equity_svg = (
            f'<svg viewBox="0 0 {ew} {eh}" role="img" aria-label="Demo account equity history">'
            f'<rect width="{ew}" height="{eh}" fill="#111827"/>'
            f'<text x="{ep}" y="30" fill="#e5e7eb" font-size="18">DEMO ACCOUNT EQUITY (USD)</text>'
            f'<text x="{ep}" y="{eh-16}" fill="#9ca3af" font-size="13">{elo:.2f}</text>'
            f'<text x="{ew-ep-90}" y="{eh-16}" fill="#9ca3af" font-size="13">{ehi:.2f}</text>'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="#fbbf24" stroke-width="2.5"/></svg>'
        )
        latest_snapshot = snapshots[-1]
        dd = latest_snapshot.get("daily_drawdown_pct")
        dd_text = f"{float(dd):.2f}%" if _finite(dd) else "baseline unavailable"
        account_summary = (
            f"Latest balance: USD {float(latest_snapshot['balance']):.2f} | "
            f"Equity: USD {float(latest_snapshot['equity']):.2f} | Daily drawdown: {dd_text}"
        )

    drawdown_svg = ""
    valid_dd = [row for row in snapshots if _finite(row.get("daily_drawdown_pct"))]
    if valid_dd:
        dw, dh, dp = 1100, 240, 64
        selected = valid_dd[-240:]
        dd_values = [float(row["daily_drawdown_pct"]) for row in selected]
        dlo, dhi = min(0.0, min(dd_values)), max(dd_values)
        if dhi <= dlo:
            dhi = dlo + 1.0
        pts = []
        for i, row in enumerate(selected):
            x = dp + i / max(1, len(selected)-1) * (dw-2*dp)
            y = dp + (dhi-float(row["daily_drawdown_pct"])) / (dhi-dlo) * (dh-2*dp)
            pts.append(f"{x:.1f},{y:.1f}")
        drawdown_svg = (
            f'<svg viewBox="0 0 {dw} {dh}" role="img" aria-label="Daily drawdown history">'
            f'<rect width="{dw}" height="{dh}" fill="#111827"/>'
            f'<text x="{dp}" y="30" fill="#e5e7eb" font-size="18">DAILY DRAWDOWN (%)</text>'
            f'<text x="{dp}" y="{dh-16}" fill="#9ca3af" font-size="13">{dlo:.2f}%</text>'
            f'<text x="{dw-dp-70}" y="{dh-16}" fill="#9ca3af" font-size="13">{dhi:.2f}%</text>'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="#fb7185" stroke-width="2.5"/></svg>'
        )

    latest = "No market data recorded yet. Start the Exness monitor on the Windows MT5 machine."
    if bars:
        latest = (
            f"Latest closed candle: {html.escape(str(bars[-1].get('timestamp', 'unknown')))} "
            f"| close {float(bars[-1]['close']):.3f}"
        )
    latest_rsi = next((v for v in reversed(rsi_values) if v is not None), None)
    rsi_status = f"Latest RSI(14): {latest_rsi:.2f}" if latest_rsi is not None else "RSI(14): waiting for enough closed candles"

    rows = []
    for trade in trades[-20:][::-1]:
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(trade.get('timestamp', '')))}</td>"
            f"<td>{html.escape(str(trade.get('side', '')).upper())}</td>"
            f"<td>{html.escape(str(trade.get('status', '')))}</td>"
            f"<td>{float(trade.get('price', 0)):.3f}</td>"
            f"<td>{float(trade.get('lots', 0)):.2f}</td></tr>"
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
            f"<td>{pnl:+.2f}</td></tr>"
        )
    close_table = "".join(close_rows) or '<tr><td colspan="5">No confirmed closing deals recorded.</td></tr>'
    net_realized = sum(float(row.get("realized_pnl", 0.0)) for row in closes)

    document = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta http-equiv="refresh" content="20">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gold Monitor - Demo Trade Chart</title>
<style>
body{{margin:0;padding:24px;background:#030712;color:#e5e7eb;font:15px Arial,sans-serif}}
main{{max-width:1100px;margin:auto}}svg{{width:100%;height:auto;border-radius:12px;margin:8px 0}}
table{{width:100%;border-collapse:collapse;margin-top:18px;overflow-wrap:anywhere}}
td,th{{padding:10px;border-bottom:1px solid #374151;text-align:left}}
.note{{color:#9ca3af}}h1{{font-size:24px}}
@media(max-width:650px){{body{{padding:10px}}td,th{{padding:6px;font-size:12px}}h1{{font-size:20px}}}}
</style></head>
<body><main><h1>Gold Trading Monitor - DEMO</h1>
<p class="note">Read-only chart view. Green markers are confirmed MT5 fills, not signals or simulated orders. Refreshes every 20 seconds.</p>
{svg}<p>{latest}</p><p class="note">{rsi_status}</p>{rsi_svg}
<p class="note">{account_summary}</p>{equity_svg}{drawdown_svg}
<h2>Confirmed fills</h2><table><thead><tr><th>Time</th><th>Side</th><th>Status</th><th>Fill price</th><th>Lots</th></tr></thead>
<tbody>{table}</tbody></table>
<h2>Closed trades</h2><p class="note">Net realized P/L from MT5 closing deals: USD {net_realized:+.2f} (includes recorded profit, commission, swap and fees).</p>
<table><thead><tr><th>Exit time</th><th>Closed side</th><th>Exit price</th><th>Lots</th><th>Net P/L USD</th></tr></thead>
<tbody>{close_table}</tbody></table></main></body></html>'''
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(document, encoding="utf-8")
    return output_path


if __name__ == "__main__":
    print(render_chart().resolve())
