"""Watch Exness XAUUSD and send one order when RSI says so.

Dry-run unless EXNESS_AUTO_TRADE=true. One open gold position at a time.
Run this on the Windows PC where MetaTrader 5 is logged in.
"""

from __future__ import annotations

import os
import time
import uuid

from dotenv import load_dotenv

from gold_trader.core.models import Order, OrderType, Side
from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker
from gold_trader.risk.manager import RiskManager
from gold_trader.strategies.rsi_mean_reversion import RSIMeanReversion


def stop_and_target(side: Side, price: float, bars) -> tuple[float, float]:
    ranges = [bar.high - bar.low for bar in bars[-14:]]
    width = max(sum(ranges) / len(ranges), price * 0.0015)
    if side == Side.BUY:
        return price - width * 1.6, price + width * 3.2
    return price + width * 1.6, price - width * 3.2


def main() -> None:
    load_dotenv()
    live = os.environ.get("EXNESS_AUTO_TRADE", "").strip().lower() in {"1", "true", "yes"}
    broker = ExnessMT5Broker(ExnessConfig.from_env())
    strategy = RSIMeanReversion(symbol=broker.config.symbol)
    risk = RiskManager(max_risk_per_trade=0.0075, max_open_positions=1)
    last_bar = None
    print("connected", broker.config.server, "auto", live)

    while True:
        bars = broker.copy_bars(200)
        closed = bars[:-1]
        stamp = closed[-1].timestamp
        if stamp == last_bar:
            time.sleep(20)
            continue
        last_bar = stamp

        positions = broker.get_positions()
        signal = strategy.generate_signal(closed)
        price = closed[-1].close
        if signal is None or positions:
            print(stamp.isoformat(), "flat" if signal is None else "already in a trade")
            time.sleep(20)
            continue

        stop, target = stop_and_target(signal.side, price, closed)
        equity = broker.get_balance()
        if not risk.approve_signal(signal, len(positions), equity):
            print("risk blocked the signal")
            time.sleep(20)
            continue
        ounces = risk.calculate_position_size(equity, price, stop, signal.side)
        print(signal.side.value, f"{ounces:.2f} oz", "stop", round(stop, 2), "target", round(target, 2))
        if not live:
            print("dry run. set EXNESS_AUTO_TRADE=true to send the order")
            time.sleep(20)
            continue

        order = Order(
            id=str(uuid.uuid4()),
            symbol=broker.config.symbol,
            side=signal.side,
            quantity=ounces,
            order_type=OrderType.MARKET,
            stop_price=stop,
            limit_price=target,
        )
        filled = broker.place_order(order)
        print(filled.status.value, filled.filled_price)
        time.sleep(20)


if __name__ == "__main__":
    main()
