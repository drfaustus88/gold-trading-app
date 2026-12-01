#!/usr/bin/env python3
"""Run RSI Mean Reversion strategy backtest on eToro GOLD data."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gold_trader.backtest.engine import BacktestEngine
from gold_trader.data.providers import EtoroProvider
from gold_trader.strategies.rsi_mean_reversion import RSIMeanReversion
from gold_trader.utils.logging import setup_logging


def main() -> None:
    setup_logging()

    print("\nFetching historical GOLD data from eToro...")
    provider = EtoroProvider()
    bars = provider.get_historical(timeframe="1h", limit=500)

    if len(bars) < 50:
        print("Not enough data returned. Check your eToro API keys.")
        return

    print(f"Loaded {len(bars)} hourly bars")
    print(f"From: {bars[0].timestamp} → {bars[-1].timestamp}")

    strategy = RSIMeanReversion(
        period=14,
        oversold=30.0,
        overbought=70.0,
        symbol="GOLD",
    )

    engine = BacktestEngine(
        initial_capital=10_000.0,
        position_size_pct=0.95,
        commission_pct=0.0005,
    )

    result = engine.run(strategy, bars)
    print(result.summary())

    if result.trades:
        print("Last 5 trades:")
        for t in result.trades[-5:]:
            direction = "LONG"
            pnl_str = f"{t.pnl:+.2f}"
            print(f"  {t.entry_time.date()} → {t.exit_time.date() if t.exit_time else 'open'} | {direction} | PnL: {pnl_str}")


if __name__ == "__main__":
    main()
