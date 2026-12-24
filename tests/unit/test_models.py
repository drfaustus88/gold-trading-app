"""Basic tests for core models."""

from datetime import UTC, datetime

from gold_trader.core.models import Bar, Side, Signal


def test_bar_creation():
    bar = Bar(
        timestamp=datetime(2025, 1, 1),
        open=2650.0,
        high=2655.0,
        low=2648.0,
        close=2652.0,
        volume=1000.0,
    )
    assert bar.close == 2652.0
    assert bar.symbol == "GC=F"


def test_signal_creation():
    signal = Signal(
        symbol="GC=F",
        side=Side.BUY,
        strength=0.8,
        timestamp=datetime.now(UTC),
        reason="test",
    )
    assert signal.side == Side.BUY
    assert 0.0 <= signal.strength <= 1.0
