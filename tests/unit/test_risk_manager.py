from datetime import datetime, timezone

import pytest

from gold_trader.core.models import Signal, Side
from gold_trader.risk.manager import RiskManager


def sig(side=Side.BUY, strength=0.8, stop=2300.0):
    return Signal(
        symbol="XAUUSDm",
        side=side,
        strength=strength,
        timestamp=datetime.now(timezone.utc),
        stop_loss=stop,
    )


@pytest.mark.parametrize("side,stop", [(Side.BUY, 2300), (Side.SELL, 2320)])
def test_valid_signal(side, stop):
    assert RiskManager().approve_signal(
        sig(side, stop=stop), 0, 10000,
        entry_price=2310, daily_start_equity=10000
    )


@pytest.mark.parametrize("equity", [0, -1, float("nan"), float("inf")])
def test_invalid_equity(equity):
    assert not RiskManager().approve_signal(
        sig(), 0, equity, entry_price=2310, daily_start_equity=10000
    )


def test_position_limit():
    assert not RiskManager(max_open_positions=1).approve_signal(
        sig(), 1, 10000, entry_price=2310, daily_start_equity=10000
    )


@pytest.mark.parametrize("side,stop", [(Side.BUY, 2320), (Side.SELL, 2300)])
def test_wrong_side_stop(side, stop):
    assert not RiskManager().approve_signal(
        sig(side, stop=stop), 0, 10000,
        entry_price=2310, daily_start_equity=10000
    )


def test_missing_daily_baseline():
    assert not RiskManager().approve_signal(
        sig(), 0, 10000, entry_price=2310
    )


def test_daily_drawdown():
    assert not RiskManager(max_daily_drawdown=0.03).approve_signal(
        sig(), 0, 9600, entry_price=2310, daily_start_equity=10000
    )


@pytest.mark.parametrize("strength", [0, -0.1, 1.1, float("nan")])
def test_invalid_strength(strength):
    assert not RiskManager().approve_signal(
        sig(strength=strength), 0, 10000,
        entry_price=2310, daily_start_equity=10000
    )


def test_volume_size_rounds_down():
    lots = RiskManager(max_risk_per_trade=0.01).calculate_position_size(
        equity=10000, loss_per_lot=250,
        volume_min=0.01, volume_max=200, volume_step=0.01
    )
    assert lots == pytest.approx(0.4)


def test_volume_below_minimum_is_zero():
    lots = RiskManager(max_risk_per_trade=0.001).calculate_position_size(
        equity=100, loss_per_lot=1000,
        volume_min=0.01, volume_max=200, volume_step=0.01
    )
    assert lots == 0.0


def test_invalid_loss_is_zero():
    assert RiskManager().calculate_position_size(
        10000, 0, 0.01, 200, 0.01
    ) == 0.0
