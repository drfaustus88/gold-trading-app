from datetime import datetime, timezone

from gold_trader.core.models import Order, OrderStatus, OrderType, Side
from gold_trader.execution.exness_mt5 import ExnessMT5Broker


def test_exness_place_order_always_rejects_without_mt5_access():
    # Bypass __init__: the hard lock must not need an MT5 session or API object.
    broker = ExnessMT5Broker.__new__(ExnessMT5Broker)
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
