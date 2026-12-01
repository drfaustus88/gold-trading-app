"""Confirm the Exness terminal is logged in. Does not send an order."""

from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker


def main() -> None:
    broker = ExnessMT5Broker(ExnessConfig.from_env())
    print(f"balance {broker.get_balance():.2f}")
    print(f"open positions {len(broker.get_positions())}")


if __name__ == "__main__":
    main()
