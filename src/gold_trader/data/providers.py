"""Data providers for gold prices.

Primary provider: eToro (GOLD instrument).
Fallback: Yahoo Finance (GC=F).
"""

from __future__ import annotations

import logging
import os
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import List, Optional

import requests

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
        """Fetch the most recent bar / quote."""
        ...

    def get_live_quote(self, symbol: str) -> Optional[dict]:
        """Optional richer live quote (bid/ask/spread)."""
        return None


class EtoroProvider(DataProvider):
    """
    eToro Public API provider.

    Primary instrument for gold: symbol="GOLD", instrumentId=18
    (Non-expiring gold CFD on eToro).

    Authentication:
    - Set ETORO_API_KEY and ETORO_USER_KEY in environment
      or pass them to the constructor.
    """

    BASE_URL = "https://public-api.etoro.com"
    GOLD_INSTRUMENT_ID = 18
    GOLD_SYMBOL = "GOLD"

    # Map our internal timeframe names to eToro interval values
    INTERVAL_MAP = {
        "1m": "1m",
        "5m": "5m",
        "10m": "10m",
        "15m": "15m",
        "30m": "30m",
        "1h": "1h",
        "4h": "4h",
        "1d": "1d",
        "1w": "1w",
    }

    def __init__(
        self,
        api_key: Optional[str] = None,
        user_key: Optional[str] = None,
    ) -> None:
        self.api_key = api_key or os.getenv("ETORO_API_KEY")
        self.user_key = user_key or os.getenv("ETORO_USER_KEY")

        if not self.api_key or not self.user_key:
            logger.warning(
                "EtoroProvider: ETORO_API_KEY / ETORO_USER_KEY not set. "
                "Live calls will fail until credentials are provided."
            )

        self.session = requests.Session()
        if self.api_key and self.user_key:
            self.session.headers.update({
                "x-api-key": self.api_key,
                "x-user-key": self.user_key,
                "Accept": "application/json",
            })

        logger.info("EtoroProvider initialized (GOLD instrumentId=%s)", self.GOLD_INSTRUMENT_ID)

    def _get(self, path: str, params: Optional[dict] = None) -> Optional[dict]:
        url = f"{self.BASE_URL}{path}"
        try:
            resp = self.session.get(url, params=params, timeout=20)
            if resp.status_code == 429:
                logger.warning("eToro rate limit hit (429). Back off and retry later.")
                return None
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error("eToro API request failed: %s", e)
            return None

    def get_live_quote(self, symbol: str = "GOLD") -> Optional[dict]:
        """Return live bid/ask/spread for GOLD."""
        data = self._get(
            "/api/v1/market-data/instruments/rates",
            {"instrumentIds": self.GOLD_INSTRUMENT_ID},
        )
        if not data:
            return None

        rates = data.get("rates") or data.get("results") or data
        if isinstance(rates, list) and rates:
            rate = rates[0]
            return {
                "symbol": "GOLD",
                "instrumentId": self.GOLD_INSTRUMENT_ID,
                "ask": rate.get("ask") or rate.get("Ask"),
                "bid": rate.get("bid") or rate.get("Bid"),
                "spread": rate.get("spread"),
                "asOf": rate.get("asOf") or rate.get("timestamp"),
            }
        return None

    def get_latest(self, symbol: str = "GOLD") -> Optional[Bar]:
        """Return a Bar built from the latest mid price."""
        quote = self.get_live_quote(symbol)
        if not quote or quote.get("ask") is None or quote.get("bid") is None:
            return None

        mid = (float(quote["ask"]) + float(quote["bid"])) / 2.0
        ts = datetime.now(timezone.utc)

        return Bar(
            timestamp=ts,
            open=mid,
            high=mid,
            low=mid,
            close=mid,
            volume=0.0,
            symbol="GOLD",
        )

    def get_historical(
        self,
        symbol: str = "GOLD",
        timeframe: str = "1h",
        limit: int = 500,
    ) -> List[Bar]:
        """
        Fetch historical OHLC candles from eToro.

        Uses: GET /api/v1/data/instruments/{instrumentId}/candles
        """
        interval = self.INTERVAL_MAP.get(timeframe, "1h")
        # eToro max per page is 2000
        page_limit = min(limit, 2000)

        params = {
            "interval": interval,
            "limit": page_limit,
            "side": "bid",  # consistent with most trading systems
        }

        data = self._get(
            f"/api/v1/data/instruments/{self.GOLD_INSTRUMENT_ID}/candles",
            params=params,
        )

        if not data or "results" not in data:
            logger.warning("No historical data returned from eToro")
            return []

        bars: List[Bar] = []
        for candle in data["results"]:
            try:
                ts = datetime.fromisoformat(
                    candle["time"].replace("Z", "+00:00")
                )
                bars.append(
                    Bar(
                        timestamp=ts,
                        open=float(candle["open"]),
                        high=float(candle["high"]),
                        low=float(candle["low"]),
                        close=float(candle["close"]),
                        volume=float(candle["volume"]) if candle.get("volume") else 0.0,
                        symbol="GOLD",
                    )
                )
            except (KeyError, ValueError, TypeError) as e:
                logger.debug("Skipping bad candle: %s", e)
                continue

        # eToro returns newest first → reverse to chronological order
        bars.reverse()
        logger.info("Fetched %d historical bars for GOLD (%s)", len(bars), interval)
        return bars


class YahooFinanceProvider(DataProvider):
    """Yahoo Finance provider – useful fallback for GC=F futures."""

    def __init__(self) -> None:
        logger.info("YahooFinanceProvider initialized")

    def get_historical(
        self,
        symbol: str = "GC=F",
        timeframe: str = "1h",
        limit: int = 500,
    ) -> List[Bar]:
        try:
            import yfinance as yf
            ticker = yf.Ticker(symbol)
            interval_map = {
                "1m": "1m", "5m": "5m", "15m": "15m",
                "1h": "1h", "4h": "1h", "1d": "1d",
            }
            interval = interval_map.get(timeframe, "1h")
            df = ticker.history(period="60d", interval=interval)
            if df.empty:
                return []

            bars: List[Bar] = []
            for idx, row in df.tail(limit).iterrows():
                bars.append(
                    Bar(
                        timestamp=idx.to_pydatetime().replace(tzinfo=timezone.utc),
                        open=float(row["Open"]),
                        high=float(row["High"]),
                        low=float(row["Low"]),
                        close=float(row["Close"]),
                        volume=float(row.get("Volume", 0)),
                        symbol=symbol,
                    )
                )
            return bars
        except Exception as e:
            logger.error("YahooFinanceProvider error: %s", e)
            return []

    def get_latest(self, symbol: str = "GC=F") -> Optional[Bar]:
        bars = self.get_historical(symbol=symbol, timeframe="1h", limit=1)
        return bars[-1] if bars else None
