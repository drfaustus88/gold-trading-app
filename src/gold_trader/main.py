"""Entry point for the Gold Trading App."""

from __future__ import annotations

import logging
from pathlib import Path

from gold_trader.utils.logging import setup_logging

logger = logging.getLogger(__name__)


def main() -> None:
    """Main application entry point."""
    setup_logging()
    logger.info("Gold Trading App starting...")
    logger.info("Foundation phase complete. Ready for Data Layer development.")
    # Future: load config, start engine, etc.


if __name__ == "__main__":
    main()
