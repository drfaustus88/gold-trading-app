"""Fail-closed risk checks and broker-volume position sizing."""

from __future__ import annotations

import logging
import math
from decimal import Decimal, InvalidOperation, ROUND_FLOOR

from gold_trader.core.models import Signal, Side

logger = logging.getLogger(__name__)


class RiskManager:
    """Validate signals and calculate volume without exceeding the risk budget."""

    def __init__(
        self,
        max_risk_per_trade: float = 0.01,
        max_daily_drawdown: float = 0.03,
        max_open_positions: int = 3,
    ) -> None:
        if not self._finite_number(max_risk_per_trade) or not 0 < max_risk_per_trade <= 1:
            raise ValueError("max_risk_per_trade must be finite and between 0 and 1")
        if not self._finite_number(max_daily_drawdown) or not 0 < max_daily_drawdown <= 1:
            raise ValueError("max_daily_drawdown must be finite and between 0 and 1")
        if isinstance(max_open_positions, bool) or not isinstance(max_open_positions, int) or max_open_positions < 1:
            raise ValueError("max_open_positions must be a positive integer")

        self.max_risk_per_trade = float(max_risk_per_trade)
        self.max_daily_drawdown = float(max_daily_drawdown)
        self.max_open_positions = max_open_positions
        logger.info("RiskManager initialized with fail-closed checks")

    @staticmethod
    def _finite_number(value: object) -> bool:
        if isinstance(value, (bool, str, bytes, bytearray)):
            return False
        try:
            return math.isfinite(float(value))
        except (TypeError, ValueError, OverflowError):
            return False

    def calculate_position_size(
        self,
        equity: float,
        loss_per_lot: float,
        volume_min: float,
        volume_max: float,
        volume_step: float,
    ) -> float:
        """Return broker lots, rounded down; return zero if sizing is unsafe."""
        values = (equity, loss_per_lot, volume_min, volume_max, volume_step)
        if not all(self._finite_number(value) for value in values):
            return 0.0
        if equity <= 0 or loss_per_lot <= 0:
            return 0.0
        if volume_min <= 0 or volume_max < volume_min or volume_step <= 0:
            return 0.0

        try:
            risk_amount = Decimal(str(equity)) * Decimal(str(self.max_risk_per_trade))
            loss = Decimal(str(loss_per_lot))
            minimum = Decimal(str(volume_min))
            maximum = Decimal(str(volume_max))
            step = Decimal(str(volume_step))

            raw_lots = risk_amount / loss
            steps = (raw_lots / step).to_integral_value(rounding=ROUND_FLOOR)
            lots = steps * step

            if lots < minimum:
                return 0.0
            if lots > maximum:
                lots = (maximum / step).to_integral_value(rounding=ROUND_FLOOR) * step
            if lots < minimum:
                return 0.0

            return float(lots)
        except (InvalidOperation, ZeroDivisionError, ValueError, OverflowError):
            return 0.0

    def approve_signal(
        self,
        signal: Signal,
        current_positions: int,
        equity: float,
        *,
        entry_price: float,
        daily_start_equity: float | None = None,
    ) -> bool:
        """Approve only a valid signal with a valid stop and daily baseline."""
        if not isinstance(signal, Signal):
            logger.warning("Risk blocked: invalid signal object")
            return False

        if isinstance(current_positions, bool) or not isinstance(current_positions, int) or current_positions < 0:
            logger.warning("Risk blocked: invalid position count")
            return False
        if current_positions >= self.max_open_positions:
            logger.warning("Risk blocked: maximum open positions reached")
            return False

        if not self._finite_number(equity) or equity <= 0:
            logger.warning("Risk blocked: invalid account equity")
            return False
        if not self._finite_number(entry_price) or entry_price <= 0:
            logger.warning("Risk blocked: invalid entry price")
            return False

        if daily_start_equity is None or not self._finite_number(daily_start_equity) or daily_start_equity <= 0:
            logger.warning("Risk blocked: valid daily starting equity is required")
            return False
        drawdown = (float(daily_start_equity) - float(equity)) / float(daily_start_equity)
        if drawdown >= self.max_daily_drawdown:
            logger.warning("Risk blocked: daily drawdown limit reached")
            return False

        if not self._finite_number(signal.strength) or not 0 < float(signal.strength) <= 1:
            logger.warning("Risk blocked: invalid signal strength")
            return False
        if not isinstance(signal.side, Side):
            logger.warning("Risk blocked: invalid signal side")
            return False
        if not isinstance(signal.symbol, str) or not signal.symbol.strip():
            logger.warning("Risk blocked: invalid signal symbol")
            return False
        if signal.stop_loss is None or not self._finite_number(signal.stop_loss):
            logger.warning("Risk blocked: a valid stop-loss is required")
            return False

        stop = float(signal.stop_loss)
        entry = float(entry_price)
        if signal.side == Side.BUY and not stop < entry:
            logger.warning("Risk blocked: buy stop-loss must be below entry")
            return False
        if signal.side == Side.SELL and not stop > entry:
            logger.warning("Risk blocked: sell stop-loss must be above entry")
            return False

        return True
