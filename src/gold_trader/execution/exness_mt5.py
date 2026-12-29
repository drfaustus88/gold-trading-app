"""Exness MT5 market-data adapter with strictly opt-in demo-only execution.

This only works on Windows, on the same machine where MT5 is installed
and already able to log in. The official MetaTrader5 package talks to
that terminal. Order submission is opt-in and restricted to the approved demo account.
"""

from __future__ import annotations

import math
import os
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from dataclasses import dataclass
from datetime import datetime, timezone
from collections.abc import Callable

from gold_trader.core.models import Bar, Order, OrderStatus, Position, Side
from gold_trader.execution.broker import Broker


@dataclass(frozen=True)
class ExnessConfig:
    login: int
    password: str
    server: str
    symbol: str = "XAUUSD"
    terminal_path: str = ""
    enable_demo_trading: bool = False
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
            "1", "true", "yes",
        }
        if allow_live:
            raise RuntimeError("Live trading is not supported by this application.")
        enable_demo_trading = os.environ.get("EXNESS_ENABLE_DEMO_TRADING", "").strip().lower() in {
            "1", "true", "yes",
        }
        if enable_demo_trading and server != "Exness-MT5Trial9":
            raise RuntimeError(
                "Demo execution is restricted to the approved Exness-MT5Trial9 server."
            )
        return cls(
            login=int(login),
            password=password,
            server=server,
            symbol=os.environ.get("EXNESS_MT5_SYMBOL", "XAUUSD").strip() or "XAUUSD",
            terminal_path=os.environ.get("EXNESS_MT5_PATH", "").strip(),
            enable_demo_trading=enable_demo_trading,
        )


class ExnessMT5Broker(Broker):
    """Read market/account data and support explicitly enabled demo-only orders."""

    def __init__(
        self,
        config: ExnessConfig,
        pre_submit_guard: Callable[[], bool] | None = None,
    ) -> None:
        self.config = config
        self._pre_submit_guard = pre_submit_guard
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

    def get_tick(self) -> tuple[float, float]:
        """Return the current (bid, ask) for the configured symbol."""
        self._prepare_symbol(self.config.symbol)
        tick = self._mt5.symbol_info_tick(self.config.symbol)
        if tick is None:
            raise RuntimeError("MT5 did not return a current market tick.")
        bid, ask = float(tick.bid), float(tick.ask)
        if not all(math.isfinite(value) and value > 0 for value in (bid, ask)) or ask < bid:
            raise RuntimeError("MT5 returned an invalid bid/ask quote.")
        return bid, ask

    def place_order(self, order: Order) -> Order:
        """Submit a market order only to the explicitly enabled demo account.

        Any uncertain result after order_send() is UNKNOWN. It must be
        reconciled before another submission is permitted.
        """
        if not self.config.enable_demo_trading:
            order.status = OrderStatus.REJECTED
            return order
        if self.config.server != "Exness-MT5Trial9":
            order.status = OrderStatus.REJECTED
            return order
        if order.symbol != self.config.symbol or order.symbol != "XAUUSDm":
            order.status = OrderStatus.REJECTED
            return order
        if getattr(order.order_type, "value", None) != "market":
            order.status = OrderStatus.REJECTED
            return order
        try:
            requested_quantity = float(order.quantity)
        except (TypeError, ValueError, OverflowError):
            order.status = OrderStatus.REJECTED
            return order
        if isinstance(order.quantity, bool) or not math.isfinite(requested_quantity) or requested_quantity <= 0:
            order.status = OrderStatus.REJECTED
            return order
        if order.stop_price is None or order.limit_price is None:
            order.status = OrderStatus.REJECTED
            return order

        mt5 = self._mt5
        try:
            account = mt5.account_info()
            if (
                account is None
                or account.server != "Exness-MT5Trial9"
                or int(getattr(account, "login", -1)) != self.config.login
                or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO
            ):
                order.status = OrderStatus.REJECTED
                return order

            self._prepare_symbol(order.symbol)
            lots = self._lots_for(order.symbol, requested_quantity)
            if lots <= 0 or not math.isclose(lots, requested_quantity, rel_tol=0, abs_tol=1e-9):
                order.status = OrderStatus.REJECTED
                return order
            tick = mt5.symbol_info_tick(order.symbol)
            if tick is None:
                order.status = OrderStatus.REJECTED
                return order
            if order.side not in (Side.BUY, Side.SELL):
                order.status = OrderStatus.REJECTED
                return order
            is_buy = order.side == Side.BUY
            price = float(tick.ask if is_buy else tick.bid)
            stop = float(order.stop_price)
            target = float(order.limit_price)
            if not all(math.isfinite(value) and value > 0 for value in (price, stop, target)):
                order.status = OrderStatus.REJECTED
                return order
            if is_buy and not (stop < price < target):
                order.status = OrderStatus.REJECTED
                return order
            if not is_buy and not (target < price < stop):
                order.status = OrderStatus.REJECTED
                return order

            client_order_id = str(order.id)
            comment = "gdr-" + client_order_id[-24:]
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": order.symbol,
                "volume": lots,
                "type": mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL,
                "price": price,
                "sl": stop,
                "tp": target,
                "deviation": self.config.deviation_points,
                "magic": self.config.magic,
                "comment": comment,
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": self._filling(order.symbol),
            }
            check = mt5.order_check(request)
            if check is None or int(getattr(check, "retcode", -1)) != 0:
                order.status = OrderStatus.REJECTED
                return order
        except Exception:
            # Everything above order_send is preflight: no broker submission
            # has been attempted, so this is a definite local rejection.
            order.status = OrderStatus.REJECTED
            return order

        # Final kill-switch check immediately before the broker boundary.
        guard = getattr(self, "_pre_submit_guard", None)
        if guard is None:
            order.status = OrderStatus.REJECTED
            return order
        try:
            if guard():
                order.status = OrderStatus.REJECTED
                return order
        except Exception:
            order.status = OrderStatus.REJECTED
            return order

        # From this exact point onward, an exception or malformed response
        # cannot prove that the broker did not accept the request.
        order.status = OrderStatus.UNKNOWN
        order.submission_attempted = True
        try:
            result = mt5.order_send(request)
        except Exception:
            return order
        if result is None:
            return order

        try:
            retcode = int(result.retcode)
            done = getattr(mt5, "TRADE_RETCODE_DONE", 10009)
            partial = getattr(mt5, "TRADE_RETCODE_DONE_PARTIAL", 10010)
            if retcode not in (done, partial):
                # Only explicit server rejection codes are definitive.
                definite_reject_codes = {
                    getattr(mt5, name, object())
                    for name in (
                        "TRADE_RETCODE_REJECT", "TRADE_RETCODE_INVALID",
                        "TRADE_RETCODE_INVALID_VOLUME", "TRADE_RETCODE_INVALID_PRICE",
                        "TRADE_RETCODE_INVALID_STOPS", "TRADE_RETCODE_TRADE_DISABLED",
                        "TRADE_RETCODE_MARKET_CLOSED", "TRADE_RETCODE_NO_MONEY",
                        "TRADE_RETCODE_INVALID_FILL", "TRADE_RETCODE_ONLY_REAL",
                        "TRADE_RETCODE_LIMIT_ORDERS", "TRADE_RETCODE_LIMIT_VOLUME",
                        "TRADE_RETCODE_INVALID_ORDER", "TRADE_RETCODE_LONG_ONLY",
                        "TRADE_RETCODE_SHORT_ONLY", "TRADE_RETCODE_CLOSE_ONLY",
                        "TRADE_RETCODE_FIFO_CLOSE", "TRADE_RETCODE_HEDGE_PROHIBITED",
                    )
                }
                if retcode in definite_reject_codes:
                    order.status = OrderStatus.REJECTED
                return order

            result_volume = float(result.volume)
            result_price = float(result.price)
            mt5_order = getattr(result, "order", None)
            mt5_deal = getattr(result, "deal", None)
            mt5_position = getattr(result, "position", None)
            if (
                not math.isfinite(result_volume)
                or result_volume <= 0
                or result_volume > lots
                or not math.isfinite(result_price)
                or result_price <= 0
                or not mt5_order
                or not mt5_deal
            ):
                return order

            order.status = OrderStatus.FILLED if retcode == done else OrderStatus.PARTIALLY_FILLED
            order.filled_price = result_price
            order.quantity = result_volume
            order.filled_at = datetime.now(timezone.utc)
            if mt5_order:
                order.id = str(mt5_order)
            if mt5_deal:
                order.deal_id = str(mt5_deal)
            if mt5_position:
                order.position_id = str(mt5_position)
            return order
        except Exception:
            # Parsing a response after order_send is also ambiguous.
            order.status = OrderStatus.UNKNOWN
            return order

    def cancel_order(self, order_id: str) -> bool:
        return False

    def get_positions(self) -> list[Position]:
        mt5 = self._mt5
        rows = mt5.positions_get()
        if rows is None:
            raise RuntimeError(f"MT5 positions query unavailable: {mt5.last_error()}")

        def finite_number(value, field: str, *, positive: bool = False, non_negative: bool = False) -> float:
            if isinstance(value, bool):
                raise RuntimeError(f"MT5 returned an invalid position {field}.")
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise RuntimeError(f"MT5 returned an invalid position {field}.") from exc
            if not math.isfinite(number) or (positive and number <= 0) or (non_negative and number < 0):
                raise RuntimeError(f"MT5 returned an invalid position {field}.")
            return number

        def optional_identifier(value, field: str) -> str | None:
            if value is None or value == 0 or value == "":
                return None
            if isinstance(value, bool):
                raise RuntimeError(f"MT5 returned an invalid position {field}.")
            try:
                identifier_value = int(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise RuntimeError(f"MT5 returned an invalid position {field}.") from exc
            if identifier_value <= 0 or str(value).strip() not in {str(identifier_value), f"{identifier_value}.0"}:
                raise RuntimeError(f"MT5 returned an invalid position {field}.")
            return str(identifier_value)

        positions: list[Position] = []
        for row in rows:
            try:
                if not isinstance(row.symbol, str) or not row.symbol.strip():
                    raise RuntimeError("MT5 returned an invalid position symbol.")

                if row.type == mt5.POSITION_TYPE_BUY:
                    side = Side.BUY
                elif row.type == mt5.POSITION_TYPE_SELL:
                    side = Side.SELL
                else:
                    raise RuntimeError("MT5 returned an unknown position type.")

                quantity = finite_number(row.volume, "volume", positive=True)
                entry_price = finite_number(row.price_open, "entry price", positive=True)
                timestamp = finite_number(row.time, "timestamp", positive=True)
                if timestamp > datetime.now(timezone.utc).timestamp() + 30:
                    raise RuntimeError("MT5 returned an invalid position timestamp: future-dated position timestamp.")
                try:
                    entry_time = datetime.fromtimestamp(timestamp, tz=timezone.utc)
                except (OverflowError, OSError, ValueError) as exc:
                    raise RuntimeError("MT5 returned an invalid position timestamp.") from exc

                stop_loss = finite_number(row.sl, "stop-loss", non_negative=True)
                take_profit = finite_number(row.tp, "take-profit", non_negative=True)
                unrealized_pnl = finite_number(row.profit, "unrealized PnL")
                ticket = optional_identifier(getattr(row, "ticket", None), "ticket")
                identifier = optional_identifier(getattr(row, "identifier", None), "identifier")

                raw_magic = getattr(row, "magic", 0)
                if isinstance(raw_magic, bool):
                    raise RuntimeError("MT5 returned an invalid position magic number.")
                try:
                    magic = int(raw_magic)
                except (TypeError, ValueError, OverflowError) as exc:
                    raise RuntimeError("MT5 returned an invalid position magic number.") from exc
                if magic < 0 or str(raw_magic).strip() not in {str(magic), f"{magic}.0"}:
                    raise RuntimeError("MT5 returned an invalid position magic number.")

                positions.append(
                    Position(
                        symbol=row.symbol.strip(),
                        side=side,
                        quantity=quantity,
                        entry_price=entry_price,
                        entry_time=entry_time,
                        stop_loss=stop_loss or None,
                        take_profit=take_profit or None,
                        unrealized_pnl=unrealized_pnl,
                        ticket=ticket,
                        identifier=identifier,
                        magic=magic,
                    )
                )
            except RuntimeError:
                raise
            except (AttributeError, TypeError, ValueError, OverflowError) as exc:
                raise RuntimeError("MT5 returned an incomplete or malformed position record.") from exc

        return positions

    def get_submission_snapshot(self, since: datetime) -> dict:
        """Read MT5 order/deal/position evidence for manual submission reconciliation."""
        if since.tzinfo is None:
            raise ValueError("Reconciliation start time must be timezone-aware.")
        mt5 = self._mt5
        account = mt5.account_info()
        if (
            account is None
            or account.server != self.config.server
            or int(getattr(account, "login", -1)) != self.config.login
            or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO
        ):
            raise RuntimeError("Reconciliation blocked: MT5 account identity could not be verified.")

        now = datetime.now(timezone.utc)
        positions = mt5.positions_get()
        active_orders = mt5.orders_get()
        deals = mt5.history_deals_get(since, now)
        orders = mt5.history_orders_get(since, now)
        if positions is None:
            raise RuntimeError(f"MT5 positions unavailable during reconciliation: {mt5.last_error()}")
        if active_orders is None:
            raise RuntimeError(f"MT5 active orders unavailable during reconciliation: {mt5.last_error()}")
        if deals is None:
            raise RuntimeError(f"MT5 deal history unavailable during reconciliation: {mt5.last_error()}")
        if orders is None:
            raise RuntimeError(f"MT5 order history unavailable during reconciliation: {mt5.last_error()}")

        def matches(row) -> bool:
            return (
                getattr(row, "symbol", None) == self.config.symbol
                and int(getattr(row, "magic", -1)) == self.config.magic
            )

        def value(row, name, default=None):
            raw = getattr(row, name, default)
            if isinstance(raw, datetime):
                return raw.isoformat()
            return raw

        return {
            "account": {
                "login": int(account.login),
                "server": account.server,
                "trade_mode": int(account.trade_mode),
            },
            "checked_at": now.isoformat(),
            "active_orders": [
                {key: value(row, key) for key in (
                    "ticket", "position_id", "type", "state", "volume_initial",
                    "volume_current", "price_open", "sl", "tp", "time_setup",
                    "magic", "comment", "symbol",
                )}
                for row in active_orders if matches(row)
            ],
            "positions": [
                {key: value(row, key) for key in (
                    "ticket", "identifier", "symbol", "type", "volume",
                    "price_open", "sl", "tp", "time", "magic", "comment",
                )}
                for row in positions if matches(row)
            ],
            "opening_deals": [
                {key: value(row, key) for key in (
                    "ticket", "order", "position_id", "entry", "type", "volume",
                    "price", "time", "magic", "comment", "symbol",
                )}
                for row in deals
                if matches(row) and getattr(row, "entry", None) in {
                    getattr(mt5, "DEAL_ENTRY_IN", 0),
                    getattr(mt5, "DEAL_ENTRY_INOUT", 2),
                }
            ],
            "orders": [
                {key: value(row, key) for key in (
                    "ticket", "position_id", "type", "state", "volume_initial",
                    "volume_current", "price_open", "sl", "tp", "time_setup",
                    "magic", "comment", "symbol",
                )}
                for row in orders if matches(row)
            ],
        }

    def get_closed_deals(self, since: datetime) -> list[dict]:
        """Return confirmed closing deals from MT5 history; never submits orders."""
        mt5 = self._mt5
        if since.tzinfo is None:
            raise ValueError("Deal-history start time must be timezone-aware.")
        rows = mt5.history_deals_get(since, datetime.now(timezone.utc))
        if rows is None:
            raise RuntimeError(f"MT5 deal history unavailable: {mt5.last_error()}")

        closing_entries = {
            getattr(mt5, "DEAL_ENTRY_OUT", 1),
            getattr(mt5, "DEAL_ENTRY_OUT_BY", 3),
        }
        deals = []
        for row in rows:
            if getattr(row, "entry", None) not in closing_entries:
                continue
            if getattr(row, "symbol", None) != self.config.symbol:
                continue
            if int(getattr(row, "magic", -1)) != self.config.magic:
                continue
            deal_type = getattr(row, "type", None)
            if deal_type == getattr(mt5, "DEAL_TYPE_SELL", 1):
                closed_side = Side.BUY
            elif deal_type == getattr(mt5, "DEAL_TYPE_BUY", 0):
                closed_side = Side.SELL
            else:
                continue

            timestamp = datetime.fromtimestamp(int(row.time), tz=timezone.utc)
            components = (
                float(getattr(row, "profit", 0.0)),
                float(getattr(row, "commission", 0.0)),
                float(getattr(row, "swap", 0.0)),
                float(getattr(row, "fee", 0.0)),
            )
            if not all(math.isfinite(value) for value in components):
                continue
            price = float(getattr(row, "price", 0.0))
            volume = float(getattr(row, "volume", 0.0))
            if not math.isfinite(price) or price <= 0 or not math.isfinite(volume) or volume <= 0:
                continue

            deals.append({
                "deal_id": str(getattr(row, "ticket", "")),
                "position_id": str(getattr(row, "position_id", "")),
                "timestamp": timestamp.isoformat(),
                "symbol": row.symbol,
                "side": closed_side.value,
                "price": price,
                "lots": volume,
                "realized_pnl": sum(components),
                "profit": components[0],
                "commission": components[1],
                "swap": components[2],
                "fee": components[3],
            })
        return deals

    def _verified_account_value(self, field: str) -> float:
        import math
        info = self._mt5.account_info()
        if info is None:
            raise RuntimeError("MT5 did not return the account.")
        login = getattr(info, "login", None)
        mode = getattr(info, "trade_mode", None)
        if (
            type(login) is not int
            or login != self.config.login
            or getattr(info, "server", None) != self.config.server
            or type(mode) is not int
            or mode != self._mt5.ACCOUNT_TRADE_MODE_DEMO
        ):
            raise RuntimeError("Account value read blocked: demo account identity could not be verified.")
        value = getattr(info, field, None)
        if type(value) not in (int, float):
            raise RuntimeError(f"Invalid account {field}.")
        try:
            value = float(value)
        except (OverflowError, ValueError) as exc:
            raise RuntimeError(f"Invalid account {field}.") from exc
        if not math.isfinite(value) or value < 0:
            raise RuntimeError(f"Invalid account {field}.")
        return value

    def get_balance(self) -> float:
        return self._verified_account_value("balance")

    def get_equity(self) -> float:
        return self._verified_account_value("equity")

    def _connect(self) -> None:
        mt5 = self._mt5
        path = self.config.terminal_path or None
        try:
            ok = mt5.initialize(path) if path else mt5.initialize()
            if not ok:
                raise RuntimeError("MT5 did not start: " + str(mt5.last_error()))
            account = mt5.account_info()

            if account is None:
                raise RuntimeError(
                    "No authenticated MT5 session. Open Exness MT5 and log in manually."
                )

            if account.server != self.config.server:
                raise RuntimeError(
                    "Wrong MT5 server: expected " + self.config.server + ", got " + account.server + "."
                )

            if int(getattr(account, "login", -1)) != self.config.login:
                raise RuntimeError("Wrong MT5 login: connected account does not match configured login.")

            if account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
                raise RuntimeError("Safety check failed: this is not a demo account.")
        except BaseException:
            try:
                mt5.shutdown()
            except Exception:
                pass
            raise

    def _prepare_symbol(self, symbol: str) -> None:
        info = self._mt5.symbol_info(symbol)
        if info is None or not self._mt5.symbol_select(symbol, True):
            raise RuntimeError(f"{symbol} is not on this Exness account. Show it in Market Watch.")

    def get_volume_specs(self, symbol: str) -> tuple[float, float, float]:
        self._prepare_symbol(symbol)
        info = self._mt5.symbol_info(symbol)
        if info is None:
            raise RuntimeError()
        values = (float(info.volume_min), float(info.volume_max), float(info.volume_step))
        if not all(math.isfinite(x) and x > 0 for x in values):
            raise RuntimeError()
        minimum, maximum, step = values
        if maximum < minimum:
            raise RuntimeError()
        return values

    def calculate_loss_per_lot(self, symbol: str, side: Side, entry_price: float, stop_loss: float) -> float:
        import math

        mt5 = self._mt5
        self._prepare_symbol(symbol)

        if side not in (Side.BUY, Side.SELL):
            raise ValueError("Invalid trade side.")
        if not all(math.isfinite(float(x)) and float(x) > 0 for x in (entry_price, stop_loss)):
            raise ValueError("Prices must be finite and positive.")
        if side == Side.BUY and stop_loss >= entry_price:
            raise ValueError("BUY stop-loss must be below entry.")
        if side == Side.SELL and stop_loss <= entry_price:
            raise ValueError("SELL stop-loss must be above entry.")

        order_type = mt5.ORDER_TYPE_BUY if side == Side.BUY else mt5.ORDER_TYPE_SELL
        result = mt5.order_calc_profit(
            order_type, symbol, 1.0, float(entry_price), float(stop_loss)
        )
        if result is None or not math.isfinite(float(result)) or float(result) >= 0:
            raise RuntimeError("MT5 could not calculate a valid one-lot loss.")

        return abs(float(result))

    def _lots_for(self, symbol: str, lots: float) -> float:
        info = self._mt5.symbol_info(symbol)
        if info is None or isinstance(lots, bool):
            return 0.0
        try:
            value = float(lots)
            minimum = Decimal(str(info.volume_min))
            maximum = Decimal(str(info.volume_max))
            step = Decimal(str(info.volume_step))
            if not math.isfinite(value) or value <= 0:
                return 0.0
            if not all(math.isfinite(float(x)) for x in (minimum, maximum, step)):
                return 0.0
            if minimum <= 0 or maximum < minimum or step <= 0:
                return 0.0
            steps = (Decimal(str(value)) / step).to_integral_value(rounding=ROUND_FLOOR)
            normalized = steps * step
            if normalized > maximum:
                normalized = (maximum / step).to_integral_value(rounding=ROUND_FLOOR) * step
            if normalized < minimum:
                return 0.0
            return float(normalized)
        except (TypeError, ValueError, InvalidOperation, ZeroDivisionError, OverflowError):
            return 0.0

    def _filling(self, symbol: str) -> int:
        mt5 = self._mt5
        info = mt5.symbol_info(symbol)
        mode = int(info.filling_mode)
        if mode & 1:
            return mt5.ORDER_FILLING_FOK
        if mode & 2:
            return mt5.ORDER_FILLING_IOC
        return mt5.ORDER_FILLING_RETURN

    def disconnect(self) -> None:
        self._mt5.shutdown()

    @staticmethod
    def _load_package():
        try:
            import MetaTrader5 as mt5
        except ImportError as exc:
            raise RuntimeError(
                "Install MetaTrader5 on Windows: pip install MetaTrader5"
            ) from exc
        return mt5
