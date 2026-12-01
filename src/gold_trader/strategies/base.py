"""Base strategy interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional

from gold_trader.core.models import Bar, Signal


class Strategy(ABC):
    """Abstract base class for all strategies."""

    def __init__(self, name: str, symbol: str = "GC=F") -> None:
        self.name = name
        self.symbol = symbol

    @abstractmethod
    def on_bar(self, bar: Bar, history: List[Bar]) -> Optional[Signal]:
        """Called on every new bar. Return a Signal or None."""
        ...

    def on_start(self) -> None:
        """Called once when strategy is activated."""
        pass

    def on_stop(self) -> None:
        """Called when strategy is deactivated."""
        pass
