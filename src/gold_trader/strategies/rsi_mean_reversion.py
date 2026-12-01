"""RSI Mean Reversion strategy – works well on gold ranges."""

from __future__ import annotations

from typing import List, Optional

from gold_trader.core.models import Bar, Signal, Side
from gold_trader.strategies.base import Strategy
from gold_trader.strategies.indicators import rsi, closes_from_bars


class RSIMeanReversion(Strategy):
    """
    Mean-reversion using RSI.

    - Buy when RSI crosses up from oversold
    - Sell (or short) when RSI crosses down from overbought
    """

    def __init__(
        self,
        period: int = 14,
        oversold: float = 25.0,      # slightly more aggressive than classic 30
        overbought: float = 75.0,    # slightly more aggressive than classic 70
        symbol: str = "GOLD",
    ) -> None:
        super().__init__(name="RSI_MeanReversion", symbol=symbol)
        self.period = period
        self.oversold = oversold
        self.overbought = overbought

    def generate_signal(self, bars: List[Bar]) -> Optional[Signal]:
        if len(bars) < self.period + 2:
            return None

        closes = closes_from_bars(bars)
        rsi_values = rsi(closes, self.period)

        curr_rsi = rsi_values[-1]
        prev_rsi = rsi_values[-2]

        if curr_rsi != curr_rsi:  # NaN check
            return None

        # Crossed up from oversold → BUY
        if prev_rsi < self.oversold <= curr_rsi:
            strength = min(1.0, (self.oversold - prev_rsi) / 15 + 0.55)
            return Signal(
                symbol=self.symbol,
                side=Side.BUY,
                strength=strength,
                timestamp=bars[-1].timestamp,
                reason=f"RSI crossed above {self.oversold:.0f} (was {prev_rsi:.1f})",
            )

        # Crossed down from overbought → SELL / SHORT
        if prev_rsi > self.overbought >= curr_rsi:
            strength = min(1.0, (prev_rsi - self.overbought) / 15 + 0.55)
            return Signal(
                symbol=self.symbol,
                side=Side.SELL,
                strength=strength,
                timestamp=bars[-1].timestamp,
                reason=f"RSI crossed below {self.overbought:.0f} (was {prev_rsi:.1f})",
            )

        return None
