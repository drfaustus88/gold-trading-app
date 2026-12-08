import json

from scripts.exness_auto import append_jsonl
from scripts.render_trade_chart import render_chart


def test_append_jsonl_writes_separate_valid_records(tmp_path):
    path = tmp_path / "trades.jsonl"
    append_jsonl(path, {"event": "fill", "price": 2500.0})
    append_jsonl(path, {"event": "rejected"})

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["event"] == "fill"
    assert json.loads(lines[1])["event"] == "rejected"


def test_render_chart_marks_only_confirmed_fill_events(tmp_path):
    bars = tmp_path / "bars.jsonl"
    trades = tmp_path / "trades.jsonl"
    output = tmp_path / "chart.html"
    snapshots = tmp_path / "account_snapshots.jsonl"
    bars.write_text(
        json.dumps({"timestamp": "2026-12-08T10:00:00+00:00", "close": 2600.0}) + "\n",
        encoding="utf-8",
    )
    trades.write_text(
        json.dumps({
            "event": "fill",
            "timestamp": "2026-12-08T10:01:00+00:00",
            "bar_timestamp": "2026-12-08T10:00:00+00:00",
            "side": "buy",
            "status": "filled",
            "price": 2600.2,
            "stop_loss": 2590.0,
            "take_profit": 2620.0,
            "lots": 0.01,
        }) + "\n"
        + json.dumps({"event": "rejected", "side": "sell", "price": 2590.0}) + "\n",
        encoding="utf-8",
    )

    snapshots.write_text(
        json.dumps({
            "event": "account_snapshot",
            "timestamp": "2026-12-08T10:00:00+00:00",
            "bar_timestamp": "2026-12-08T10:00:00+00:00",
            "balance": 503.7,
            "equity": 502.5,
            "daily_drawdown_pct": 0.5,
        }) + "\\n",
        encoding="utf-8",
    )
    render_chart(bars, trades, output)
    html = output.read_text(encoding="utf-8")
    assert "Confirmed fills" in html
    assert "BUY" in html
    assert "SELL" not in html
    assert ">SL</text>" in html
    assert ">TP</text>" in html
    assert "DEMO ACCOUNT EQUITY" in html
    assert "DAILY DRAWDOWN" in html
    assert "Latest balance: USD 503.70" in html
    assert "Closed trades" in html
