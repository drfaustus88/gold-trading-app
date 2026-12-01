"""Technical indicators used by strategies."""

from __future__ import annotations

from typing import List, Sequence

from gold_trader.core.models import Bar


def sma(values: Sequence[float], period: int) -> List[float]:
    """Simple Moving Average. Returns list aligned to input (NaN-style None for warm-up)."""
    if period <= 0:
        raise ValueError("period must be > 0")
    result: List[float] = []
    for i in range(len(values)):
        if i + 1 < period:
            result.append(float("nan"))
        else:
            window = values[i + 1 - period : i + 1]
            result.append(sum(window) / period)
    return result


def ema(values: Sequence[float], period: int) -> List[float]:
    """Exponential Moving Average."""
    if period <= 0:
        raise ValueError("period must be > 0")
    result: List[float] = []
    multiplier = 2 / (period + 1)
    ema_prev = None
    for i, v in enumerate(values):
        if i + 1 < period:
            result.append(float("nan"))
            continue
        if ema_prev is None:
            # seed with SMA
            ema_prev = sum(values[i + 1 - period : i + 1]) / period
        else:
            ema_prev = (v - ema_prev) * multiplier + ema_prev
        result.append(ema_prev)
    return result


def rsi(closes: Sequence[float], period: int = 14) -> List[float]:
    """Relative Strength Index (Wilder)."""
    if period <= 0:
        raise ValueError("period must be > 0")
    result: List[float] = [float("nan")] * len(closes)
    if len(closes) < period + 1:
        return result

    gains = []
    losses = []
    for i in range(1, len(closes)):
        change = closes[i] - closes[i - 1]
        gains.append(max(change, 0.0))
        losses.append(max(-change, 0.0))

    # First average
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    if avg_loss == 0:
        result[period] = 100.0
    else:
        rs = avg_gain / avg_loss
        result[period] = 100 - (100 / (1 + rs))

    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        if avg_loss == 0:
            result[i + 1] = 100.0
        else:
            rs = avg_gain / avg_loss
            result[i + 1] = 100 - (100 / (1 + rs))

    return result


def atr(bars: Sequence[Bar], period: int = 14) -> List[float]:
    """Average True Range."""
    if period <= 0:
        raise ValueError("period must be > 0")
    if len(bars) < 2:
        return [float("nan")] * len(bars)

    trs: List[float] = [float("nan")]
    for i in range(1, len(bars)):
        high = bars[i].high
        low = bars[i].low
        prev_close = bars[i - 1].close
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        trs.append(tr)

    return sma(trs, period)


def closes_from_bars(bars: Sequence[Bar]) -> List[float]:
    return [b.close for b in bars]
