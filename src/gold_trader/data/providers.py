"""Data providers for gold (XAUUSD / GC) prices.

Phase 2 focus area.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import List, Optional

from gold_trader.core.models import Bar

logger = logging.getLogger(__name__)


class DataProvider(ABC):
    """Abstract base for market data providers."""

    @abstractmethod
    def get_historical(
        self,
        symbol: str,
        timeframe: str = "1h",
        limit: int = 500,
    ) -> List[Bar]:
        """Fetch historical bars."""
        ...

    @abstractmethod
    def get_latest(self, symbol: str) -> Optional[Bar]:
        """Fetch the most recent bar."""
        ...


class YahooFinanceProvider(DataProvider):
    """Yahoo Finance provider (good starting point for GC=F)."""

    def __init__(self) -> None:
        logger.info("YahooFinanceProvider initialized (stub)")

    def get_historical(
        self,
        symbol: str = "GC=F",
        timeframe: str = "1h",
        limit: int = 500,
    ) -> List[Bar]:
        # TODO: implement with yfinance
        logger.warning("get_historical not yet implemented")
        return []

    def get_latest(self, symbol: str = "GC=F") -> Optional[Bar]:
        # TODO: implement
        return None
