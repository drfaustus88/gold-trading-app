#!/usr/bin/env python3
"""Compare RSI Mean Reversion vs Moving Average Crossover on GOLD."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gold_trader.backtest.engine import BacktestEngine
from gold_trader.data.providers import EtoroProvider
from gold_trader.strategies.ma_crossover import MovingAverageCrossover
from gold_trader.strategies.rsi_mean_reversion import RSIMeanReversion
from gold_trader.utils.logging import setup_logging


def main() -> None:
    setup_logging()

    print("\nFetching historical GOLD data from eToro (1h)...")
    provider = EtoroProvider()
    bars = provider.get_historical(timeframe="1h", limit=800)

    if len(bars) < 100:
        print("Not enough data. Check your eToro API keys.")
        return

    print(f"Loaded {len(bars)} bars  ({bars[0].timestamp.date()} → {bars[-1].timestamp.date()})\n")

    engine = BacktestEngine(
        initial_capital=10_000.0,
        position_size_pct=0.95,
        commission_pct=0.0005,
    )

    strategies = [
        RSIMeanReversion(period=14, oversold=25, overbought=75),
        RSIMeanReversion(period=14, oversold=30, overbought=70),
        MovingAverageCrossover(fast_period=12, slow_period=26),
        MovingAverageCrossover(fast_period=8, slow_period=21),
    ]

    results = []
    for strat in strategies:
        result = engine.run(strat, bars)
        results.append(result)
        print(result.summary())

    print("\n" + "=" * 60)
    print("  COMPARISON SUMMARY")
    print("=" * 60)
    print(f"{'Strategy':<30} {'Return':>10} {'Trades':>8} {'WinRate':>9} {'MaxDD':>8}")
    print("-" * 60)
    for r in results:
        print(
            f"{r.strategy_name:<30} "
            f"{r.total_return_pct:>+9.2f}% "
            f"{r.total_trades:>8} "
            f"{r.win_rate:>8.1f}% "
            f"{r.max_drawdown_pct:>7.2f}%"
        )
    print("=" * 60)


if __name__ == "__main__":
    main()
