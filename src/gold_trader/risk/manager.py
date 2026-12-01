"""Risk Manager – position sizing, limits, circuit breakers.

Critical component. Will be built early (Phase 4).
"""

from __future__ import annotations

import logging
from typing import Optional

from gold_trader.core.models import Signal, Side

logger = logging.getLogger(__name__)


class RiskManager:
    """Enforces risk rules before any order is sent."""

    def __init__(
        self,
        max_risk_per_trade: float = 0.01,
        max_daily_drawdown: float = 0.03,
        max_open_positions: int = 3,
    ) -> None:
        self.max_risk_per_trade = max_risk_per_trade
        self.max_daily_drawdown = max_daily_drawdown
        self.max_open_positions = max_open_positions
        logger.info("RiskManager initialized (skeleton)")

    def calculate_position_size(
        self,
        equity: float,
        entry_price: float,
        stop_loss: float,
        side: Side,
    ) -> float:
        """Return quantity based on risk percentage."""
        # TODO: implement proper sizing
        risk_amount = equity * self.max_risk_per_trade
        risk_per_unit = abs(entry_price - stop_loss)
        if risk_per_unit <= 0:
            return 0.0
        return risk_amount / risk_per_unit

    def approve_signal(self, signal: Signal, current_positions: int, equity: float) -> bool:
        """Return True if the signal passes risk checks."""
        if current_positions >= self.max_open_positions:
            logger.warning("Max open positions reached")
            return False
        # More checks later...
        return True
