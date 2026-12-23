"""Exness XAUUSDm RSI monitor with strictly opt-in demo execution.

Demo orders require EXNESS_ENABLE_DEMO_TRADING=true and are restricted by
ExnessConfig to the approved Exness-MT5Trial9 demo account. Live trading is
not supported. Missing risk data or any failed check blocks execution.
"""

from __future__ import annotations

import json
import math
import os
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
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

try:
    from scripts.exness_recovery_journal import execution_process_lock
except ModuleNotFoundError:
    from exness_recovery_journal import execution_process_lock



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
    payload = json.dumps(record, sort_keys=True, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def submit_order_after_journal(broker, order, *, bar_key: str, signal, lots: float):
    """Persist the submission attempt before making any broker call."""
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
    return broker.place_order(order)

def build_full_fill_resolution(order, result, *, bar_key: str, signal, lots: float) -> dict:
    return {
        "event": "submission_resolved",
        "bar_timestamp": bar_key,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": result.status.value,
        "client_order_id": order.id,
        "request_comment": "gdr-" + order.id[-24:],
        "symbol": signal.symbol,
        "side": signal.side.value,
        "requested_lots": float(lots),
        "order_id": result.id,
        "deal_id": str(getattr(result, "deal_id", "") or ""),
        "position_id": str(getattr(result, "position_id", "") or ""),
        "filled_lots": float(result.quantity),
    }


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
            if not isinstance(client_id, str) or not client_id.strip():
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
            status = row.get("status")
            if status not in resolving_statuses:
                raise RuntimeError("Invalid submission resolution status; stopped.")
            if status == "FILLED":
                for field in ("order_id", "deal_id", "position_id"):
                    value = row.get(field)
                    if not isinstance(value, str) or not value.strip():
                        raise RuntimeError(f"Filled resolution missing valid {field}; stopped.")
                lots = row.get("filled_lots")
                if isinstance(lots, bool) or not isinstance(lots, (int, float)):
                    raise RuntimeError("Filled resolution has invalid filled_lots; stopped.")
                try:
                    finite = math.isfinite(lots)
                except OverflowError:
                    finite = False
                if not finite or lots <= 0:
                    raise RuntimeError("Filled resolution has invalid filled_lots; stopped.")
                requested_lots = attempt.get("requested_lots")
                if isinstance(requested_lots, bool) or not isinstance(requested_lots, (int, float)):
                    raise RuntimeError("Filled resolution has missing or invalid requested_lots; stopped.")
                try:
                    requested_finite = math.isfinite(requested_lots)
                except OverflowError:
                    requested_finite = False
                if not requested_finite or requested_lots <= 0:
                    raise RuntimeError("Filled resolution has missing or invalid requested_lots; stopped.")
                if not math.isclose(
                    float(lots), float(requested_lots),
                    rel_tol=0.0, abs_tol=1e-9,
                ):
                    raise RuntimeError("Filled resolution volume does not match requested_lots; stopped.")
            elif status in {"CANCELED", "EXPIRED", "REJECTED"}:
                order_id = row.get("order_id")
                if not isinstance(order_id, str) or not order_id.strip():
                    raise RuntimeError("Terminal broker resolution missing valid order_id; stopped.")
                if "deal_id" not in row or row["deal_id"] is not None:
                    raise RuntimeError("Terminal broker resolution must have null deal_id; stopped.")
                if "position_id" not in row or row["position_id"] is not None:
                    raise RuntimeError("Terminal broker resolution must have null position_id; stopped.")
                if "filled_lots" in row:
                    raise RuntimeError("Terminal broker resolution must not contain filled_lots; stopped.")
            elif status == "PREFLIGHT_REJECTED":
                if row.get("submission_attempted") is not False:
                    raise RuntimeError("Preflight resolution lacks explicit proof that submission was not attempted; stopped.")
                for field in ("request_comment", "symbol", "side"):
                    value = row.get(field)
                    if not isinstance(value, str) or not value.strip() or value != attempt.get(field):
                        raise RuntimeError(f"Preflight resolution does not match original attempt: {field}; stopped.")
                requested = attempt.get("requested_lots")
                resolved_requested = row.get("requested_lots")
                if (
                    isinstance(requested, bool) or not isinstance(requested, (int, float))
                    or isinstance(resolved_requested, bool) or not isinstance(resolved_requested, (int, float))
                    or not math.isfinite(requested) or not math.isfinite(resolved_requested)
                    or requested <= 0 or resolved_requested <= 0
                    or not math.isclose(float(requested), float(resolved_requested), rel_tol=0.0, abs_tol=1e-9)
                ):
                    raise RuntimeError("Preflight resolution requested_lots does not match original attempt; stopped.")
                for field in ("timestamp", "reason"):
                    value = row.get(field)
                    if not isinstance(value, str) or not value.strip():
                        raise RuntimeError(f"Preflight resolution missing valid {field}; stopped.")
                for field in ("order_id", "deal_id", "position_id"):
                    if field not in row or row[field] is not None:
                        raise RuntimeError(f"Preflight resolution must have null {field}; stopped.")
                if "filled_lots" in row:
                    raise RuntimeError("Preflight resolution must not contain filled_lots; stopped.")
            # Every resolution must prove it refers to the exact original request.
            for field in ("request_comment", "symbol", "side"):
                original = attempt.get(field)
                resolved = row.get(field)
                if (
                    not isinstance(original, str) or not original.strip()
                    or not isinstance(resolved, str) or not resolved.strip()
                    or resolved != original
                ):
                    raise RuntimeError(
                        f"Submission resolution does not match original attempt: {field}; stopped."
                    )
            original_lots = attempt.get("requested_lots")
            resolved_lots = row.get("requested_lots")
            valid_lots = True
            for value in (original_lots, resolved_lots):
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    valid_lots = False
                    break
                try:
                    if not math.isfinite(float(value)) or value <= 0:
                        valid_lots = False
                        break
                except (OverflowError, TypeError, ValueError):
                    valid_lots = False
                    break
            if not valid_lots or not math.isclose(
                float(original_lots), float(resolved_lots),
                rel_tol=0.0, abs_tol=1e-9,
            ):
                raise RuntimeError(
                    "Submission resolution requested_lots does not match original attempt; stopped."
                )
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


STOP_FILE = Path("data/STOP")
DEFAULT_MAX_SPREAD = 0.50      # quote units (USD per oz for XAUUSD)
DEFAULT_MAX_LOTS = 0.01        # absolute per-order cap, independent of risk sizing
MAX_BAR_AGE = timedelta(minutes=90)  # measured from the closed H1 bar's open time


@dataclass(frozen=True)
class ExecutionGuardLimits:
    max_spread: float = DEFAULT_MAX_SPREAD
    max_lots: float = DEFAULT_MAX_LOTS
    max_bar_age: timedelta = MAX_BAR_AGE


def _positive_env_float(env, name: str, default: float) -> float:
    raw = env.get(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a positive finite number.") from exc
    if not math.isfinite(value) or value <= 0:
        raise RuntimeError(f"{name} must be a positive finite number.")
    return value


def load_execution_guard_limits(env=None) -> ExecutionGuardLimits:
    """Read guard limits from the environment; invalid values stop startup."""
    env = os.environ if env is None else env
    return ExecutionGuardLimits(
        max_spread=_positive_env_float(env, "EXNESS_MAX_SPREAD", DEFAULT_MAX_SPREAD),
        max_lots=_positive_env_float(env, "EXNESS_MAX_LOTS", DEFAULT_MAX_LOTS),
    )


def kill_switch_active(path: Path = STOP_FILE) -> bool:
    """Fail closed if the STOP directory or path cannot be inspected."""
    stop_path = Path(path)
    try:
        stop_path.parent.stat()
    except OSError:
        return True
    try:
        stop_path.stat()
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return True


def _finite_positive(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value) and value > 0
    except OverflowError:
        return False


def pre_submit_block_reason(*, stamp, now, bid, ask, limits: ExecutionGuardLimits,
                            stop_file: Path = STOP_FILE) -> str | None:
    """Return why a new order must not be sent, or None when every guard passes."""
    if kill_switch_active(stop_file):
        return f"kill switch active or cannot be inspected ({stop_file})"
    if not isinstance(stamp, datetime) or stamp.tzinfo is None:
        return "bar timestamp is missing or not timezone-aware"
    age = now - stamp
    if age < timedelta(0):
        return "bar timestamp is in the future"
    if age > limits.max_bar_age:
        return f"stale bar: opened {age} ago (limit {limits.max_bar_age})"
    if not _finite_positive(bid) or not _finite_positive(ask):
        return "invalid bid/ask quote"
    spread = ask - bid
    if spread < 0:
        return "crossed quote (ask below bid)"
    if spread > limits.max_spread:
        return f"spread {spread:.3f} exceeds limit {limits.max_spread:.3f}"
    return None


def apply_lot_cap(
    lots: float,
    limits: ExecutionGuardLimits,
    *,
    volume_min: float,
    volume_step: float,
) -> float:
    """Apply the absolute cap and floor to a valid broker volume step."""
    if not all(_finite_positive(value) for value in (
        lots, limits.max_lots, volume_min, volume_step
    )):
        return 0.0
    try:
        requested = Decimal(str(lots))
        cap = Decimal(str(limits.max_lots))
        minimum = Decimal(str(volume_min))
        step = Decimal(str(volume_step))
        capped = min(requested, cap)
        steps = (capped / step).to_integral_value(rounding=ROUND_FLOOR)
        normalized = steps * step
        if normalized < minimum:
            return 0.0
        return float(normalized)
    except (InvalidOperation, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return 0.0



def _run_with_broker_cleanup(broker, runner) -> None:
    try:
        runner()
    except BaseException:
        try:
            broker.disconnect()
        except BaseException as cleanup_exc:
            print("MT5 disconnect also failed while handling runner exit:", repr(cleanup_exc))
        raise
    else:
        broker.disconnect()


def _main_locked() -> None:
    load_dotenv()
    config = ExnessConfig.from_env()
    broker = ExnessMT5Broker(
        config,
        pre_submit_guard=lambda: kill_switch_active(STOP_FILE),
    )

    def run_session() -> None:
        strategy = RSIMeanReversion(symbol=broker.config.symbol)
        risk = RiskManager(max_risk_per_trade=0.0075, max_daily_drawdown=0.03, max_open_positions=1)
        limits = load_execution_guard_limits()
        last_bar = None
        history_seeded = False
        demo_enabled = config.enable_demo_trading
        print("CONNECTED:", broker.config.server)
        print("SYMBOL:", broker.config.symbol)
        print("MODE:", "AUTOMATIC DEMO EXECUTION" if demo_enabled else "SIGNAL MONITOR / DRY-RUN")
        if demo_enabled:
            print("DEMO SAFETY: verified demo account only; max risk 0.75%; max positions 1; daily drawdown stop 3%.")
            print("EXECUTION GUARDS: max spread", limits.max_spread, "| max lots", limits.max_lots,
                  "| max bar age", limits.max_bar_age, "| stop file", STOP_FILE)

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
                lots = apply_lot_cap(
                    lots, limits, volume_min=volume_min, volume_step=volume_step
                )
                if lots <= 0:
                    print("RISK BLOCKED: execution lot cap is below broker minimum volume.")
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

                block_reason = pre_submit_block_reason(
                    stamp=stamp, now=datetime.now(timezone.utc), bid=bid, ask=ask, limits=limits,
                )
                if block_reason:
                    print("EXECUTION GUARD BLOCKED:", block_reason)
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
                result = submit_order_after_journal(broker, order, bar_key=bar_key, signal=signal, lots=lots)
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
                        append_jsonl(
                            Path("data/signal_attempts.jsonl"),
                            build_full_fill_resolution(
                                order, result, bar_key=bar_key, signal=signal, lots=lots
                            ),
                        )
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
                            "request_comment": "gdr-" + order.id[-24:],
                            "symbol": signal.symbol,
                            "side": signal.side.value,
                            "requested_lots": float(lots),
                            "reason": "A pre-submission safety check rejected the order before broker submission.",
                            "order_id": None,
                            "deal_id": None,
                            "position_id": None,
                            "submission_attempted": False,
                        })
                        print("Pre-submission safety rejection; no broker submission was attempted.")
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
                print("UNEXPECTED ERROR - no retry/order this cycle:", repr(exc))
            time.sleep(20)
    _run_with_broker_cleanup(broker, run_session)


def main() -> None:
    # Hold the shared execution-process lock for the runner lifetime.
    with execution_process_lock():
        _main_locked()


if __name__ == "__main__":
    main()
