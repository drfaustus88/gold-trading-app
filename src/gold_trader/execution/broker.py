"""Broker interface and paper trading implementation (skeleton)."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import List, Optional

from gold_trader.core.models import Order, Position

logger = logging.getLogger(__name__)


class Broker(ABC):
    """Abstract broker interface."""

    @abstractmethod
    def place_order(self, order: Order) -> Order:
        ...

    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        ...

    @abstractmethod
    def get_positions(self) -> List[Position]:
        ...

    @abstractmethod
    def get_balance(self) -> float:
        ...


class PaperBroker(Broker):
    """Simple paper trading broker for development and testing."""

    def __init__(self, initial_balance: float = 10_000.0) -> None:
        self.balance = initial_balance
        self.positions: List[Position] = []
        self.orders: List[Order] = []
        logger.info("PaperBroker initialized with balance=%.2f", initial_balance)

    def place_order(self, order: Order) -> Order:
        # TODO: simulate fill
        logger.info("Paper order placed: %s %s %s", order.side, order.quantity, order.symbol)
        self.orders.append(order)
        return order

    def cancel_order(self, order_id: str) -> bool:
        return True

    def get_positions(self) -> List[Position]:
        return self.positions

    def get_balance(self) -> float:
        return self.balance
