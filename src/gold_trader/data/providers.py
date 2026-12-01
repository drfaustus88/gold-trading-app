"""Data providers for gold prices.

Primary recommended: OANDA (easier verification)
Secondary: eToro
Fallback: Yahoo Finance (GC=F)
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


class OandaProvider(DataProvider):
    """
    OANDA v20 REST API provider.

    Gold instrument: XAU_USD

    Authentication:
    - Set OANDA_API_TOKEN and OANDA_ACCOUNT_ID in environment
    - Use practice account first (easier verification)

    Practice base URL: https://api-fxpractice.oanda.com
    Live base URL:     https://api-fxtrade.oanda.com
    """

    GOLD_INSTRUMENT = "XAU_USD"

    # OANDA granularity mapping
    GRANULARITY_MAP = {
        "1m": "M1",
        "5m": "M5",
        "15m": "M15",
        "30m": "M30",
        "1h": "H1",
        "4h": "H4",
        "1d": "D",
        "1w": "W",
    }

    def __init__(
        self,
        api_token: Optional[str] = None,
        account_id: Optional[str] = None,
        practice: bool = True,
    ) -> None:
        self.api_token = api_token or os.getenv("OANDA_API_TOKEN")
        self.account_id = account_id or os.getenv("OANDA_ACCOUNT_ID")
        self.practice = practice

        if practice:
            self.base_url = "https://api-fxpractice.oanda.com"
        else:
            self.base_url = "https://api-fxtrade.oanda.com"

        if not self.api_token:
            logger.warning(
                "OandaProvider: OANDA_API_TOKEN not set. "
                "Live calls will fail until credentials are provided."
            )

        self.session = requests.Session()
        if self.api_token:
            self.session.headers.update({
                "Authorization": f"Bearer {self.api_token}",
                "Accept-Datetime-Format": "RFC3339",
                "Content-Type": "application/json",
            })

        env = "PRACTICE" if practice else "LIVE"
        logger.info("OandaProvider initialized (%s) - instrument=%s", env, self.GOLD_INSTRUMENT)

    def _get(self, path: str, params: Optional[dict] = None) -> Optional[dict]:
        url = f"{self.base_url}{path}"
        try:
            resp = self.session.get(url, params=params, timeout=20)
            if resp.status_code == 429:
                logger.warning("OANDA rate limit hit (429). Back off and retry later.")
                return None
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error("OANDA API request failed: %s", e)
            return None

    def get_live_quote(self, symbol: str = "XAU_USD") -> Optional[dict]:
        """Return live bid/ask for XAU_USD."""
        data = self._get(
            f"/v3/accounts/{self.account_id}/pricing",
            {"instruments": self.GOLD_INSTRUMENT},
        )
        if not data or "prices" not in data:
            return None

        prices = data["prices"]
        if not prices:
            return None

        price = prices[0]
        bids = price.get("bids", [])
        asks = price.get("asks", [])

        bid = float(bids[0]["price"]) if bids else None
        ask = float(asks[0]["price"]) if asks else None

        return {
            "symbol": "XAU_USD",
            "bid": bid,
            "ask": ask,
            "spread": (ask - bid) if (ask and bid) else None,
            "asOf": price.get("time"),
            "tradeable": price.get("tradeable", False),
        }

    def get_latest(self, symbol: str = "XAU_USD") -> Optional[Bar]:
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
            symbol="XAU_USD",
        )

    def get_historical(
        self,
        symbol: str = "XAU_USD",
        timeframe: str = "1h",
        limit: int = 500,
    ) -> List[Bar]:
        """
        Fetch historical candles from OANDA.

        Uses: GET /v3/instruments/{instrument}/candles
        """
        granularity = self.GRANULARITY_MAP.get(timeframe, "H1")
        count = min(limit, 5000)  # OANDA max is 5000

        params = {
            "granularity": granularity,
            "count": count,
            "price": "M",  # midpoint
        }

        data = self._get(
            f"/v3/instruments/{self.GOLD_INSTRUMENT}/candles",
            params=params,
        )

        if not data or "candles" not in data:
            logger.warning("No historical data returned from OANDA")
            return []

        bars: List[Bar] = []
        for candle in data["candles"]:
            if not candle.get("complete", True):
                continue  # skip incomplete candle
            try:
                mid = candle["mid"]
                ts = datetime.fromisoformat(
                    candle["time"].replace("Z", "+00:00")
                )
                bars.append(
                    Bar(
                        timestamp=ts,
                        open=float(mid["o"]),
                        high=float(mid["h"]),
                        low=float(mid["l"]),
                        close=float(mid["c"]),
                        volume=float(candle.get("volume", 0)),
                        symbol="XAU_USD",
                    )
                )
            except (KeyError, ValueError, TypeError) as e:
                logger.debug("Skipping bad candle: %s", e)
                continue

        logger.info("Fetched %d historical bars for XAU_USD (%s)", len(bars), granularity)
        return bars


class EtoroProvider(DataProvider):
    """
    eToro Public API provider.

    Primary instrument for gold: symbol="GOLD", instrumentId=18
    """

    BASE_URL = "https://public-api.etoro.com"
    GOLD_INSTRUMENT_ID = 18
    GOLD_SYMBOL = "GOLD"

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
        interval = self.INTERVAL_MAP.get(timeframe, "1h")
        page_limit = min(limit, 2000)

        params = {
            "interval": interval,
            "limit": page_limit,
            "side": "bid",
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
