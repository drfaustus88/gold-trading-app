"""Classic Moving Average Crossover strategy."""

from __future__ import annotations

from typing import List, Optional

from gold_trader.core.models import Bar, Signal, Side
from gold_trader.strategies.base import Strategy
from gold_trader.strategies.indicators import ema, closes_from_bars


class MovingAverageCrossover(Strategy):
    """
    Golden / Death cross style strategy.

    - Buy when fast EMA crosses above slow EMA
    - Sell when fast EMA crosses below slow EMA
    """

    def __init__(
        self,
        fast_period: int = 12,
        slow_period: int = 26,
        symbol: str = "GOLD",
    ) -> None:
        super().__init__(name="MA_Crossover", symbol=symbol)
        self.fast_period = fast_period
        self.slow_period = slow_period

    def generate_signal(self, bars: List[Bar]) -> Optional[Signal]:
        if len(bars) < self.slow_period + 2:
            return None

        closes = closes_from_bars(bars)
        fast = ema(closes, self.fast_period)
        slow = ema(closes, self.slow_period)

        # Need two valid points to detect a cross
        if any(v != v for v in (fast[-1], fast[-2], slow[-1], slow[-2])):  # NaN check
            return None

        prev_fast, curr_fast = fast[-2], fast[-1]
        prev_slow, curr_slow = slow[-2], slow[-1]

        # Bullish cross
        if prev_fast <= prev_slow and curr_fast > curr_slow:
            return Signal(
                symbol=self.symbol,
                side=Side.BUY,
                strength=0.7,
                timestamp=bars[-1].timestamp,
                reason=f"EMA{self.fast_period} crossed above EMA{self.slow_period}",
            )

        # Bearish cross
        if prev_fast >= prev_slow and curr_fast < curr_slow:
            return Signal(
                symbol=self.symbol,
                side=Side.SELL,
                strength=0.7,
                timestamp=bars[-1].timestamp,
                reason=f"EMA{self.fast_period} crossed below EMA{self.slow_period}",
            )

        return None
