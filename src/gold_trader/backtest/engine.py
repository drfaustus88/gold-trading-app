"""Simple but solid event-driven backtesting engine."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from gold_trader.core.models import Bar, Side, Signal
from gold_trader.strategies.base import Strategy

logger = logging.getLogger(__name__)


@dataclass
class Trade:
    entry_time: datetime
    exit_time: Optional[datetime]
    side: Side
    entry_price: float
    exit_price: Optional[float]
    size: float  # in units / ounces
    pnl: float = 0.0
    reason_entry: str = ""
    reason_exit: str = ""


@dataclass
class BacktestResult:
    strategy_name: str
    symbol: str
    initial_capital: float
    final_capital: float
    total_return_pct: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    max_drawdown_pct: float
    trades: List[Trade] = field(default_factory=list)
    equity_curve: List[float] = field(default_factory=list)

    def summary(self) -> str:
        return (
            f"\n{'='*50}\n"
            f"  Backtest Result: {self.strategy_name}\n"
            f"{'='*50}\n"
            f"  Symbol              : {self.symbol}\n"
            f"  Initial Capital     : ${self.initial_capital:,.2f}\n"
            f"  Final Capital       : ${self.final_capital:,.2f}\n"
            f"  Total Return        : {self.total_return_pct:+.2f}%\n"
            f"  Total Trades        : {self.total_trades}\n"
            f"  Win Rate            : {self.win_rate:.1f}%\n"
            f"  Max Drawdown        : {self.max_drawdown_pct:.2f}%\n"
            f"{'='*50}\n"
        )


class BacktestEngine:
    """
    Simple long-only event-driven backtester.

    - Uses full position sizing based on available capital
    - Enters on BUY signal, exits on SELL signal (or opposite signal)
    - Tracks equity curve and max drawdown
    """

    def __init__(
        self,
        initial_capital: float = 10_000.0,
        position_size_pct: float = 0.95,  # use 95% of capital
        commission_pct: float = 0.0005,  # 0.05% per side (approx eToro)
    ) -> None:
        self.initial_capital = initial_capital
        self.position_size_pct = position_size_pct
        self.commission_pct = commission_pct

    def run(self, strategy: Strategy, bars: List[Bar]) -> BacktestResult:
        if len(bars) < 50:
            logger.warning("Not enough bars for meaningful backtest")

        capital = self.initial_capital
        position: Optional[Trade] = None
        trades: List[Trade] = []
        equity_curve = [capital]
        peak = capital
        max_dd = 0.0

        for i in range(1, len(bars)):
            history = bars[:i]
            current_bar = bars[i]

            signal = strategy.generate_signal(history)

            # Exit logic
            if position is not None and signal is not None:
                if signal.side == Side.SELL:
                    # Close long
                    exit_price = current_bar.close
                    gross_pnl = (exit_price - position.entry_price) * position.size
                    commission = (position.entry_price + exit_price) * position.size * self.commission_pct
                    net_pnl = gross_pnl - commission

                    position.exit_time = current_bar.timestamp
                    position.exit_price = exit_price
                    position.pnl = net_pnl
                    position.reason_exit = signal.reason

                    capital += net_pnl
                    trades.append(position)
                    position = None

            # Entry logic (long only for now)
            if position is None and signal is not None and signal.side == Side.BUY:
                entry_price = current_bar.close
                size = (capital * self.position_size_pct) / entry_price
                position = Trade(
                    entry_time=current_bar.timestamp,
                    exit_time=None,
                    side=Side.BUY,
                    entry_price=entry_price,
                    exit_price=None,
                    size=size,
                    reason_entry=signal.reason,
                )

            # Mark-to-market equity
            if position is not None:
                unrealized = (current_bar.close - position.entry_price) * position.size
                equity = capital + unrealized
            else:
                equity = capital

            equity_curve.append(equity)
            peak = max(peak, equity)
            dd = (peak - equity) / peak * 100
            max_dd = max(max_dd, dd)

        # Close any open position at the end
        if position is not None:
            last_bar = bars[-1]
            exit_price = last_bar.close
            gross_pnl = (exit_price - position.entry_price) * position.size
            commission = (position.entry_price + exit_price) * position.size * self.commission_pct
            net_pnl = gross_pnl - commission

            position.exit_time = last_bar.timestamp
            position.exit_price = exit_price
            position.pnl = net_pnl
            position.reason_exit = "End of backtest"
            capital += net_pnl
            trades.append(position)

        winning = [t for t in trades if t.pnl > 0]
        losing = [t for t in trades if t.pnl <= 0]

        result = BacktestResult(
            strategy_name=strategy.name,
            symbol=strategy.symbol,
            initial_capital=self.initial_capital,
            final_capital=capital,
            total_return_pct=(capital - self.initial_capital) / self.initial_capital * 100,
            total_trades=len(trades),
            winning_trades=len(winning),
            losing_trades=len(losing),
            win_rate=(len(winning) / len(trades) * 100) if trades else 0.0,
            max_drawdown_pct=max_dd,
            trades=trades,
            equity_curve=equity_curve,
        )

        logger.info("Backtest finished: %s | Return: %.2f%% | Trades: %d", strategy.name, result.total_return_pct, result.total_trades)
        return result
