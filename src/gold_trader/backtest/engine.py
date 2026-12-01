"""Backtesting engine skeleton (Phase 5)."""

from __future__ import annotations

import logging
from typing import List

from gold_trader.core.models import Bar
from gold_trader.strategies.base import Strategy

logger = logging.getLogger(__name__)


class BacktestEngine:
    """Run strategies over historical gold data."""

    def __init__(self, initial_capital: float = 10_000.0) -> None:
        self.initial_capital = initial_capital
        logger.info("BacktestEngine initialized (skeleton)")

    def run(self, strategy: Strategy, bars: List[Bar]) -> dict:
        """Execute a simple event-driven backtest."""
        logger.info("Backtest started for strategy=%s on %d bars", strategy.name, len(bars))
        # TODO: full implementation
        return {
            "strategy": strategy.name,
            "bars": len(bars),
            "status": "not_implemented",
        }
