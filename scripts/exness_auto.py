"""Exness XAUUSDm RSI monitor with strictly opt-in demo execution.

Demo orders require EXNESS_ENABLE_DEMO_TRADING=true and are restricted by
ExnessConfig to the approved Exness-MT5Trial9 demo account. Live trading is
not supported. Missing risk data or any failed check blocks execution.
"""

from __future__ import annotations

import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

from gold_trader.core.models import Order, OrderStatus, OrderType, Side
from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker
from gold_trader.risk.manager import RiskManager
from gold_trader.strategies.rsi_mean_reversion import RSIMeanReversion
try:
    from scripts.render_trade_chart import render_chart
except ModuleNotFoundError:
    # Supports direct execution: python scripts/exness_auto.py
    from render_trade_chart import render_chart


def load_daily_start_equity(path: Path = Path("data/daily_equity.json")) -> float:
    """Read an explicitly recorded baseline; never create or reset it."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("Daily equity baseline is missing or unreadable.") from exc
    if not isinstance(data, dict) or data.get("date") != date.today().isoformat():
        raise RuntimeError("Daily equity baseline is missing, invalid, or not dated for today.")
    value = data.get("equity")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError("Daily starting equity must be a number.")
    if not math.isfinite(value) or value <= 0:
        raise RuntimeError("Daily starting equity must be finite and positive.")
    return float(value)


def stop_and_target(side: Side, price: float, bars) -> tuple[float, float]:
    ranges = [float(bar.high) - float(bar.low) for bar in bars[-14:]]
    if not ranges or not math.isfinite(price) or price <= 0:
        raise ValueError("Cannot calculate stop and target from invalid market data.")
    if not all(math.isfinite(value) and value >= 0 for value in ranges):
        raise ValueError("Market data contains an invalid candle range.")
    width = max(sum(ranges) / len(ranges), price * 0.0015)
    if side == Side.BUY:
        return price - width * 1.6, price + width * 3.2
    if side == Side.SELL:
        return price + width * 1.6, price - width * 3.2
    raise ValueError("Unsupported signal side.")


def append_jsonl(path: Path, record: dict) -> None:
    """Append one JSON record to a private local journal."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")


def record_closed_bars(bars, path: Path = Path("data/market_bars.jsonl")) -> int:
    """Append closed candles once, keyed by symbol and UTC timestamp."""
    existing = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict) and row.get("timestamp") and row.get("symbol"):
                existing.add((str(row["symbol"]), str(row["timestamp"])))

    added = 0
    for bar in bars:
        timestamp = bar.timestamp.isoformat()
        key = (str(bar.symbol), timestamp)
        if key in existing:
            continue
        append_jsonl(path, {
            "timestamp": timestamp,
            "open": float(bar.open),
            "high": float(bar.high),
            "low": float(bar.low),
            "close": float(bar.close),
            "volume": float(bar.volume),
            "symbol": bar.symbol,
        })
        existing.add(key)
        added += 1
    return added


def _read_execution_journal(path: Path) -> list[dict]:
    """Read a critical execution journal strictly; corruption blocks execution."""
    if not path.exists():
        return []
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            raise RuntimeError(f"Execution journal contains an empty line at {path}:{number}.")
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Execution journal is malformed at {path}:{number}.") from exc
        if not isinstance(row, dict) or not isinstance(row.get("event"), str):
            raise RuntimeError(f"Execution journal record is invalid at {path}:{number}.")
        rows.append(row)
    return rows


def unresolved_submission_attempts(path: Path = Path("data/signal_attempts.jsonl")) -> list[dict]:
    """Return unresolved attempts and fail closed on invalid journal transitions."""
    state = {}
    seen_bars = set()
    seen_client_ids = set()
    resolving_statuses = {"FILLED", "CANCELED", "EXPIRED", "REJECTED", "PREFLIGHT_REJECTED"}
    for row in _read_execution_journal(path):
        bar_timestamp = row.get("bar_timestamp")
        if not isinstance(bar_timestamp, str) or not bar_timestamp:
            raise RuntimeError("Execution journal record is missing its bar timestamp.")
        event = row["event"]
        if event not in {"submission_attempt", "submission_resolved", "fill"}:
            raise RuntimeError(f"Unknown execution journal event: {event}; stopped.")
        if event == "submission_attempt":
            client_id = row.get("client_order_id")
            if not isinstance(client_id, str) or not client_id:
                raise RuntimeError("Submission attempt is missing its client order ID; stopped.")
            if bar_timestamp in seen_bars or client_id in seen_client_ids:
                raise RuntimeError("Duplicate submission attempt detected; stopped.")
            seen_bars.add(bar_timestamp)
            seen_client_ids.add(client_id)
            state[bar_timestamp] = row
        elif event == "submission_resolved":
            attempt = state.get(bar_timestamp)
            if attempt is None:
                raise RuntimeError("Orphan submission resolution detected; stopped.")
            if row.get("client_order_id") != attempt.get("client_order_id"):
                raise RuntimeError("Submission resolution client ID mismatch; stopped.")
            if row.get("status") not in resolving_statuses:
                raise RuntimeError("Invalid submission resolution status; stopped.")
            state.pop(bar_timestamp)
    return list(state.values())

def has_submission_attempt(bar_timestamp: str, path: Path = Path("data/signal_attempts.jsonl")) -> bool:
    """Return True when this candle has ever had a submission attempt."""
    return any(
        row.get("bar_timestamp") == bar_timestamp and row.get("event") == "submission_attempt"
        for row in _read_execution_journal(path)
    )


def record_closed_deals(broker, path: Path = Path("data/trade_events.jsonl")) -> int:
    """Journal new confirmed MT5 closing deals exactly once by deal ticket."""
    existing = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("event") == "close" and row.get("deal_id"):
                existing.add(str(row["deal_id"]))

    deals = broker.get_closed_deals(datetime.now(timezone.utc) - timedelta(days=30))
    added = 0
    for deal in deals:
        deal_id = str(deal.get("deal_id", ""))
        if not deal_id or deal_id in existing:
            continue
        append_jsonl(path, {"event": "close", **deal})
        existing.add(deal_id)
        added += 1
    return added


def record_account_snapshot(broker, bar_timestamp: str,
                            path: Path = Path("data/account_snapshots.jsonl")) -> None:
    """Store account balance/equity once per closed candle; never place orders."""
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("bar_timestamp") == bar_timestamp:
                return
    balance = float(broker.get_balance())
    equity = float(broker.get_equity())
    if not all(math.isfinite(value) and value >= 0 for value in (balance, equity)):
        raise RuntimeError("MT5 returned invalid balance/equity; snapshot skipped.")
    drawdown_pct = None
    try:
        baseline = load_daily_start_equity()
        drawdown_pct = max(0.0, (baseline - equity) / baseline * 100.0)
    except RuntimeError:
        # No baseline is permitted in dry-run mode; execution still fails closed later.
        pass
    append_jsonl(path, {
        "event": "account_snapshot",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "bar_timestamp": bar_timestamp,
        "balance": balance,
        "equity": equity,
        "daily_drawdown_pct": drawdown_pct,
    })


def main() -> None:
    load_dotenv()
    config = ExnessConfig.from_env()
    broker = ExnessMT5Broker(config)
    strategy = RSIMeanReversion(symbol=broker.config.symbol)
    risk = RiskManager(max_risk_per_trade=0.0075, max_daily_drawdown=0.03, max_open_positions=1)
    last_bar = None
    history_seeded = False
    demo_enabled = config.enable_demo_trading
    print("CONNECTED:", broker.config.server)
    print("SYMBOL:", broker.config.symbol)
    print("MODE:", "AUTOMATIC DEMO EXECUTION" if demo_enabled else "SIGNAL MONITOR / DRY-RUN")
    if demo_enabled:
        print("DEMO SAFETY: verified demo account only; max risk 0.75%; max positions 1; daily drawdown stop 3%.")

    while True:
        try:
            bars = broker.copy_bars(200)
            closed = bars[:-1]
            if not closed:
                print("No closed market bars available.")
                time.sleep(20)
                continue

            stamp = closed[-1].timestamp
            if stamp == last_bar:
                time.sleep(20)
                continue
            last_bar = stamp
            if not history_seeded:
                seeded = record_closed_bars(closed)
                history_seeded = True
                print("CHART HISTORY INITIALIZED: added", seeded, "closed H1 candles.")
            else:
                record_closed_bars(closed[-1:])
            record_account_snapshot(broker, stamp.isoformat())
            new_closes = record_closed_deals(broker)
            if new_closes:
                print("MT5 closing deals journaled:", new_closes)
            render_chart()
            positions = broker.get_positions()
            if demo_enabled:
                unresolved = unresolved_submission_attempts()
                if unresolved:
                    print(
                        "EXECUTION LOCKED: unresolved prior submission(s); "
                        "reconcile MT5 history and positions before any new order:",
                        [row.get("bar_timestamp") for row in unresolved],
                    )
                    time.sleep(20)
                    continue
            signal = strategy.generate_signal(closed)
            if signal is None:
                print(stamp.isoformat(), "no RSI signal")
                time.sleep(20)
                continue
            if positions:
                print(stamp.isoformat(), "risk blocked: an account position is already open")
                time.sleep(20)
                continue
            if signal.symbol != broker.config.symbol:
                print("RISK BLOCKED: signal symbol does not match configured symbol.")
                time.sleep(20)
                continue

            baseline = load_daily_start_equity()
            equity = broker.get_equity()
            bid, ask = broker.get_tick()
            entry_price = ask if signal.side == Side.BUY else bid
            stop, target = stop_and_target(signal.side, entry_price, closed)
            signal.stop_loss, signal.take_profit = stop, target
            if not risk.approve_signal(signal, len(positions), equity,
                                       entry_price=entry_price, daily_start_equity=baseline):
                print("RISK BLOCKED: signal failed approval.")
                time.sleep(20)
                continue

            loss_per_lot = broker.calculate_loss_per_lot(
                broker.config.symbol, signal.side, entry_price, stop
            )
            volume_min, volume_max, volume_step = broker.get_volume_specs(broker.config.symbol)
            lots = risk.calculate_position_size(
                equity, loss_per_lot, volume_min, volume_max, volume_step
            )
            if lots <= 0:
                print("RISK BLOCKED: risk budget is below broker minimum volume.")
                time.sleep(20)
                continue

            print(
                "APPROVED RSI SIGNAL:", signal.side.value,
                "lots:", f"{lots:.2f}", "equity:", f"${equity:.2f}",
                "risk budget:", f"${equity * risk.max_risk_per_trade:.2f}",
                "entry quote:", round(entry_price, 3),
                "stop:", round(stop, 3), "target:", round(target, 3),
            )
            if not demo_enabled:
                print("DRY-RUN: demo execution switch is off; no order sent.")
                time.sleep(20)
                continue

            bar_key = stamp.isoformat()
            if has_submission_attempt(bar_key):
                print("DUPLICATE BLOCKED: this RSI candle already had a submission attempt.")
                time.sleep(20)
                continue
            order = Order(
                id=f"rsi-{stamp.strftime('%Y%m%d%H%M%S')}",
                symbol=broker.config.symbol,
                side=signal.side,
                quantity=lots,
                order_type=OrderType.MARKET,
                limit_price=target,
                stop_price=stop,
                created_at=datetime.now(timezone.utc),
            )
            # Persist exact client identity before calling the broker. A crash
            # from this point onward keeps all future submissions locked.
            append_jsonl(Path("data/signal_attempts.jsonl"), {
                "event": "submission_attempt",
                "bar_timestamp": bar_key,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "client_order_id": order.id,
                "request_comment": "gdr-" + order.id[-24:],
                "side": signal.side.value,
                "symbol": signal.symbol,
                "requested_lots": float(lots),
            })
            result = broker.place_order(order)
            if result.status in (OrderStatus.FILLED, OrderStatus.PARTIALLY_FILLED):
                event_time = (result.filled_at or datetime.now(timezone.utc)).isoformat()
                append_jsonl(Path("data/trade_events.jsonl"), {
                    "event": "fill",
                    "timestamp": event_time,
                    "bar_timestamp": stamp.isoformat(),
                    "order_id": result.id,
                    "deal_id": str(getattr(result, "deal_id", "") or ""),
                    "position_id": str(getattr(result, "position_id", "") or ""),
                    "symbol": result.symbol,
                    "side": result.side.value,
                    "status": result.status.value,
                    "price": float(result.filled_price),
                    "lots": float(result.quantity),
                    "stop_loss": stop,
                    "take_profit": target,
                    "signal_reason": signal.reason,
                })
                full_fill = result.status is OrderStatus.FILLED and math.isclose(float(result.quantity), float(lots), rel_tol=0.0, abs_tol=1e-9)
                if full_fill:
                    append_jsonl(Path("data/signal_attempts.jsonl"), {
                        "event": "submission_resolved",
                        "bar_timestamp": bar_key,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "status": result.status.value,
                        "client_order_id": order.id,
                        "order_id": result.id,
                        "deal_id": str(getattr(result, "deal_id", "") or ""),
                        "position_id": str(getattr(result, "position_id", "") or ""),
                    })
                    print("MT5 FULL FILL CONFIRMED; execution lock resolved.", result.id)
                else:
                    print("MT5 PARTIAL OR INCONSISTENT FILL: execution lock retained; manual reconciliation required.")
                render_chart()
            elif result.status is OrderStatus.REJECTED:
                append_jsonl(Path("data/trade_events.jsonl"), {
                    "event": "rejected",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "bar_timestamp": stamp.isoformat(),
                    "order_id": result.id,
                    "symbol": result.symbol,
                    "side": result.side.value,
                    "status": result.status.value,
                    "lots": float(result.quantity),
                    "submission_attempted": bool(getattr(result, "submission_attempted", False)),
                    "signal_reason": signal.reason,
                })
                if not getattr(result, "submission_attempted", False):
                    append_jsonl(Path("data/signal_attempts.jsonl"), {
                        "event": "submission_resolved",
                        "bar_timestamp": bar_key,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "status": "PREFLIGHT_REJECTED",
                        "client_order_id": order.id,
                        "order_id": result.id,
                    })
                    print("MT5 preflight rejection; no broker submission was attempted.")
                else:
                    print("MT5 broker rejection after submission: execution lock retained for independent reconciliation.")
            else:
                append_jsonl(Path("data/trade_events.jsonl"), {
                    "event": "submission_uncertain",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "bar_timestamp": stamp.isoformat(),
                    "order_id": result.id,
                    "symbol": result.symbol,
                    "side": result.side.value,
                    "status": result.status.value,
                    "requested_lots": float(lots),
                    "submission_attempted": bool(getattr(result, "submission_attempted", False)),
                    "signal_reason": signal.reason,
                })
                print("MT5 outcome not safely resolved: execution lock retained; do not retry.")
        except (RuntimeError, ValueError, TypeError, OverflowError, OSError) as exc:
            print("FAIL-CLOSED:", str(exc))
        except Exception as exc:
            # Unexpected errors must stop this iteration, never bypass risk gates.
            print("UNEXPECTED ERROR â€” no retry/order this cycle:", repr(exc))
        time.sleep(20)


if __name__ == "__main__":
    main()
