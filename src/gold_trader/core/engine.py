"""Main trading engine orchestrator (skeleton)."""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class TradingEngine:
    """
    Central orchestrator.

    Responsibilities (future):
    - Load configuration
    - Coordinate data feeds
    - Run strategies
    - Apply risk checks
    - Route orders to execution layer
    - Maintain portfolio state
    """

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}
        self._running = False
        logger.info("TradingEngine initialized (skeleton)")

    def start(self) -> None:
        """Start the engine."""
        if self._running:
            logger.warning("Engine already running")
            return
        self._running = True
        logger.info("TradingEngine started")

    def stop(self) -> None:
        """Gracefully stop the engine."""
        self._running = False
        logger.info("TradingEngine stopped")

    @property
    def is_running(self) -> bool:
        return self._running
