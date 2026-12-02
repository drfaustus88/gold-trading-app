"""Read-only Exness XAUUSDm signal monitor with fail-closed risk checks.

This runner is permanently dry-run. It contains no order-submission pathway.
"""

from __future__ import annotations

import json
import math
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from gold_trader.core.models import Side
from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker
from gold_trader.risk.manager import RiskManager
from gold_trader.strategies.rsi_mean_reversion import RSIMeanReversion


def load_daily_start_equity(path: Path = Path("data/daily_equity.json")) -> float:
    """Read an explicitly recorded baseline; never create or reset one."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("Daily equity baseline is missing or unreadable.") from exc

    if not isinstance(data, dict):
        raise RuntimeError("Daily equity baseline has an invalid format.")
    if data.get("date") != date.today().isoformat():
        raise RuntimeError("Daily equity baseline is not dated for today.")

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


def main() -> None:
    load_dotenv()
    broker = ExnessMT5Broker(ExnessConfig.from_env())
    strategy = RSIMeanReversion(symbol=broker.config.symbol)
    risk = RiskManager(
        max_risk_per_trade=0.0075,
        max_daily_drawdown=0.03,
        max_open_positions=1,
    )
    last_bar = None

    print("CONNECTED:", broker.config.server)
    print("SYMBOL:", broker.config.symbol)
    print("MODE: PERMANENT DRY-RUN — NO ORDERS CAN BE SENT")

    while True:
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

        positions = broker.get_positions()
        signal = strategy.generate_signal(closed)

        if signal is None:
            print(stamp.isoformat(), "no signal")
            time.sleep(20)
            continue
        if positions:
            print(stamp.isoformat(), "risk blocked: account already has an open position")
            time.sleep(20)
            continue
        if signal.symbol != broker.config.symbol:
            print("RISK BLOCKED: signal symbol does not match configured symbol.")
            time.sleep(20)
            continue

        try:
            baseline = load_daily_start_equity()
            equity = broker.get_equity()
            entry_price = float(closed[-1].close)
            stop, target = stop_and_target(signal.side, entry_price, closed)
            signal.stop_loss = stop
            signal.take_profit = target

            if not risk.approve_signal(
                signal,
                len(positions),
                equity,
                entry_price=entry_price,
                daily_start_equity=baseline,
            ):
                print("RISK BLOCKED: signal failed approval.")
                time.sleep(20)
                continue

            loss_per_lot = broker.calculate_loss_per_lot(
                broker.config.symbol,
                signal.side,
                entry_price,
                stop,
            )
            volume_min, volume_max, volume_step = broker.get_volume_specs(
                broker.config.symbol
            )
            lots = risk.calculate_position_size(
                equity,
                loss_per_lot,
                volume_min,
                volume_max,
                volume_step,
            )
            if lots <= 0:
                print("RISK BLOCKED: risk budget is below the broker minimum volume.")
                time.sleep(20)
                continue

            risk_amount = equity * risk.max_risk_per_trade
            print(
                "DRY-RUN SIGNAL:",
                signal.side.value,
                "lots:", f"{lots:.2f}",
                "equity:", f"${equity:.2f}",
                "daily baseline:", f"${baseline:.2f}",
                "risk budget:", f"${risk_amount:.2f}",
                "entry:", round(entry_price, 3),
                "stop:", round(stop, 3),
                "target:", round(target, 3),
            )
            print("NO ORDER SENT — dry-run only.")

        except (RuntimeError, ValueError, TypeError, OverflowError) as exc:
            print("RISK BLOCKED:", str(exc))

        time.sleep(20)


if __name__ == "__main__":
    main()
