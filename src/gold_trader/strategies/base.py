"""Base strategy interface and helpers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional

from gold_trader.core.models import Bar, Signal, Side


class Strategy(ABC):
    """Abstract base class for all trading strategies."""

    def __init__(self, name: str, symbol: str = "GOLD") -> None:
        self.name = name
        self.symbol = symbol
        self._history: List[Bar] = []

    @abstractmethod
    def generate_signal(self, bars: List[Bar]) -> Optional[Signal]:
        """
        Core method: analyse the bar history and optionally return a Signal.

        Parameters
        ----------
        bars : List[Bar]
            Chronological list of bars (oldest first). The last bar is the most recent.
        """
        ...

    def on_bar(self, bar: Bar, history: List[Bar]) -> Optional[Signal]:
        """Called on every new bar. Keeps internal history and delegates."""
        self._history = history + [bar] if history else [bar]
        return self.generate_signal(self._history)

    def on_start(self) -> None:
        """Called once when the strategy is activated."""
        pass

    def on_stop(self) -> None:
        """Called when the strategy is deactivated."""
        pass

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name!r} symbol={self.symbol!r}>"
