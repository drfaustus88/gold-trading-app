from datetime import datetime, timezone

from gold_trader.core.models import Order, OrderStatus, OrderType, Side
from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker


def test_exness_place_order_rejects_by_default_without_mt5_access():
    broker = ExnessMT5Broker.__new__(ExnessMT5Broker)
    broker.config = ExnessConfig(
        login=123456,
        password="not-a-real-password",
        server="Exness-MT5Trial9",
        symbol="XAUUSDm",
        enable_demo_trading=False,
    )
    order = Order(
        id="safety-test",
        symbol="XAUUSDm",
        side=Side.BUY,
        quantity=0.01,
        order_type=OrderType.MARKET,
        created_at=datetime.now(timezone.utc),
    )

    rejected = broker.place_order(order)

    assert rejected is order
    assert rejected.status is OrderStatus.REJECTED
    assert not hasattr(broker, "_mt5")
