"""Unit tests for data providers."""

from __future__ import annotations

import os
from datetime import datetime, timezone

import pytest

from gold_trader.core.models import Bar
from gold_trader.data.providers import EtoroProvider, YahooFinanceProvider


def test_etoro_provider_init():
    provider = EtoroProvider()
    assert provider.GOLD_INSTRUMENT_ID == 18
    assert provider.GOLD_SYMBOL == "GOLD"


def test_etoro_interval_map():
    provider = EtoroProvider()
    assert provider.INTERVAL_MAP["1h"] == "1h"
    assert provider.INTERVAL_MAP["1d"] == "1d"
    assert "4h" in provider.INTERVAL_MAP


@pytest.mark.skipif(
    not (os.getenv("ETORO_API_KEY") and os.getenv("ETORO_USER_KEY")),
    reason="eToro credentials not set",
)
def test_etoro_live_quote():
    """Live test – only runs when credentials are present."""
    provider = EtoroProvider()
    quote = provider.get_live_quote("GOLD")
    assert quote is not None
    assert "ask" in quote
    assert "bid" in quote
    assert float(quote["ask"]) > 0


@pytest.mark.skipif(
    not (os.getenv("ETORO_API_KEY") and os.getenv("ETORO_USER_KEY")),
    reason="eToro credentials not set",
)
def test_etoro_historical():
    """Live historical test – only runs when credentials are present."""
    provider = EtoroProvider()
    bars = provider.get_historical(timeframe="1h", limit=5)
    assert len(bars) > 0
    assert isinstance(bars[0], Bar)
    assert bars[0].symbol == "GOLD"
    assert bars[0].close > 0


def test_yahoo_provider_exists():
    provider = YahooFinanceProvider()
    assert provider is not None
