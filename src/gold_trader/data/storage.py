"""Local storage / caching for market data."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List

from gold_trader.core.models import Bar

logger = logging.getLogger(__name__)


class DataStorage:
    """Simple file-based storage for bars."""

    def __init__(self, base_path: str = "data") -> None:
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        logger.info("DataStorage ready at %s", self.base_path.resolve())

    def _file_for(self, symbol: str, timeframe: str) -> Path:
        safe_symbol = symbol.replace("=", "_").replace("/", "_")
        return self.base_path / f"{safe_symbol}_{timeframe}.json"

    def save_bars(self, symbol: str, timeframe: str, bars: List[Bar]) -> None:
        path = self._file_for(symbol, timeframe)
        payload = [
            {
                "timestamp": b.timestamp.isoformat(),
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": b.volume,
                "symbol": b.symbol,
            }
            for b in bars
        ]
        path.write_text(json.dumps(payload, indent=2))
        logger.info("Saved %d bars → %s", len(bars), path)

    def load_bars(self, symbol: str, timeframe: str) -> List[Bar]:
        path = self._file_for(symbol, timeframe)
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text())
            return [
                Bar(
                    timestamp=datetime.fromisoformat(row["timestamp"]),
                    open=row["open"],
                    high=row["high"],
                    low=row["low"],
                    close=row["close"],
                    volume=row.get("volume", 0.0),
                    symbol=row.get("symbol", symbol),
                )
                for row in data
            ]
        except Exception as e:
            logger.error("Failed to load bars: %s", e)
            return []
