"""Strategy package."""

from gold_trader.strategies.base import Strategy
from gold_trader.strategies.ma_crossover import MovingAverageCrossover
from gold_trader.strategies.rsi_mean_reversion import RSIMeanReversion

__all__ = [
    "Strategy",
    "MovingAverageCrossover",
    "RSIMeanReversion",
]
