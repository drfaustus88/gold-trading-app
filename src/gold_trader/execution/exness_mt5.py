"""Send gold orders through the Exness MetaTrader 5 terminal.

This only works on Windows, on the same machine where MT5 is installed
and already able to log in. The official MetaTrader5 package talks to
that terminal. It is not a website API.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone

from gold_trader.core.models import Bar, Order, OrderStatus, OrderType, Position, Side
from gold_trader.execution.broker import Broker


@dataclass(frozen=True)
class ExnessConfig:
    login: int
    password: str
    server: str
    symbol: str = "XAUUSD"
    terminal_path: str = ""
    allow_live: bool = False
    magic: int = 88001
    deviation_points: int = 30

    @classmethod
    def from_env(cls) -> "ExnessConfig":
        login = os.environ.get("EXNESS_MT5_LOGIN", "").strip()
        password = os.environ.get("EXNESS_MT5_PASSWORD", "").strip()
        server = os.environ.get("EXNESS_MT5_SERVER", "").strip()
        if not login.isdigit() or not password or not server:
            raise RuntimeError(
                "Set EXNESS_MT5_LOGIN, EXNESS_MT5_PASSWORD and EXNESS_MT5_SERVER."
            )
        allow_live = os.environ.get("EXNESS_ALLOW_LIVE", "").strip().lower() in {
            "1",
            "true",
            "yes",
        }
        if "Real" in server and not allow_live:
            raise RuntimeError(
                "Server looks live. Trial first, or set EXNESS_ALLOW_LIVE=true on purpose."
            )
        return cls(
            login=int(login),
            password=password,
            server=server,
            symbol=os.environ.get("EXNESS_MT5_SYMBOL", "XAUUSD").strip() or "XAUUSD",
            terminal_path=os.environ.get("EXNESS_MT5_PATH", "").strip(),
            allow_live=allow_live,
        )


class ExnessMT5Broker(Broker):
    """Market orders on XAUUSD, with stop and target attached."""

    def __init__(self, config: ExnessConfig) -> None:
        self.config = config
        self._mt5 = self._load_package()
        self._connect()

    def copy_bars(self, count: int = 200) -> list[Bar]:
        mt5 = self._mt5
        self._prepare_symbol(self.config.symbol)
        rates = mt5.copy_rates_from_pos(self.config.symbol, mt5.TIMEFRAME_H1, 0, count)
        if rates is None or len(rates) == 0:
            raise RuntimeError(f"No {self.config.symbol} bars: {mt5.last_error()}")
        bars: list[Bar] = []
        for row in rates:
            bars.append(
                Bar(
                    timestamp=datetime.fromtimestamp(int(row["time"]), tz=timezone.utc),
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row["tick_volume"]),
                    symbol=self.config.symbol,
                )
            )
        return bars

    def place_order(self, order: Order) -> Order:
        mt5 = self._mt5
        symbol = order.symbol or self.config.symbol
        self._prepare_symbol(symbol)
        volume = self._lots_for(symbol, order.quantity)
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            order.status = OrderStatus.REJECTED
            return order

        is_buy = order.side == Side.BUY
        price = tick.ask if is_buy else tick.bid
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL,
            "price": price,
            "deviation": self.config.deviation_points,
            "magic": self.config.magic,
            "comment": "aureum",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self._filling(symbol),
        }
        if order.stop_price:
            request["sl"] = float(order.stop_price)
        if order.limit_price and order.order_type != OrderType.LIMIT:
            request["tp"] = float(order.limit_price)

        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            order.status = OrderStatus.REJECTED
            return order
        order.status = OrderStatus.FILLED
        order.filled_price = float(result.price)
        order.filled_at = datetime.now(timezone.utc)
        order.id = str(result.order)
        return order

    def cancel_order(self, order_id: str) -> bool:
        return False

    def get_positions(self) -> list[Position]:
        mt5 = self._mt5
        rows = mt5.positions_get(symbol=self.config.symbol) or []
        positions: list[Position] = []
        for row in rows:
            side = Side.BUY if row.type == mt5.POSITION_TYPE_BUY else Side.SELL
            positions.append(
                Position(
                    symbol=row.symbol,
                    side=side,
                    quantity=float(row.volume),
                    entry_price=float(row.price_open),
                    entry_time=datetime.fromtimestamp(row.time, tz=timezone.utc),
                    stop_loss=float(row.sl) or None,
                    take_profit=float(row.tp) or None,
                    unrealized_pnl=float(row.profit),
                )
            )
        return positions

    def get_balance(self) -> float:
        info = self._mt5.account_info()
        if info is None:
            raise RuntimeError("MT5 did not return the account.")
        return float(info.balance)

    def _connect(self) -> None:
        mt5 = self._mt5
        path = self.config.terminal_path or None
        ok = mt5.initialize(path) if path else mt5.initialize()
        if not ok:
            raise RuntimeError(f"MT5 did not start: {mt5.last_error()}")
        if not mt5.login(self.config.login, password=self.config.password, server=self.config.server):
            raise RuntimeError(f"Exness login failed: {mt5.last_error()}")

    def _prepare_symbol(self, symbol: str) -> None:
        info = self._mt5.symbol_info(symbol)
        if info is None or not self._mt5.symbol_select(symbol, True):
            raise RuntimeError(f"{symbol} is not on this Exness account. Show it in Market Watch.")

    def _lots_for(self, symbol: str, ounces: float) -> float:
        info = self._mt5.symbol_info(symbol)
        contract = float(info.trade_contract_size) or 100.0
        lots = ounces / contract
        step = float(info.volume_step) or 0.01
        minimum = float(info.volume_min) or step
        lots = max(minimum, round(lots / step) * step)
        return float(f"{lots:.2f}")

    def _filling(self, symbol: str) -> int:
        mt5 = self._mt5
        info = mt5.symbol_info(symbol)
        mode = int(info.filling_mode)
        if mode & 1:
            return mt5.ORDER_FILLING_FOK
        if mode & 2:
            return mt5.ORDER_FILLING_IOC
        return mt5.ORDER_FILLING_RETURN

    @staticmethod
    def _load_package():
        try:
            import MetaTrader5 as mt5
        except ImportError as exc:
            raise RuntimeError(
                "Install MetaTrader5 on Windows: pip install MetaTrader5"
            ) from exc
        return mt5
