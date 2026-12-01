"""Local storage / caching for market data (Phase 2)."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class DataStorage:
    """Simple interface for persisting bars / ticks."""

    def __init__(self, base_path: str = "data") -> None:
        self.base_path = base_path
        logger.info("DataStorage initialized (stub)")

    # Future methods: save_bars, load_bars, etc.
