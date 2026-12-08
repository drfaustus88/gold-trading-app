from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from gold_trader.execution.exness_mt5 import ExnessConfig, ExnessMT5Broker


def create_baseline(equity: float, path: Path, baseline_date: date | None = None) -> None:
    """Create a private daily baseline once; never overwrite an existing baseline."""
    import math

    if isinstance(equity, bool) or not math.isfinite(float(equity)) or float(equity) <= 0:
        raise ValueError("Equity must be finite and positive.")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "date": (baseline_date or date.today()).isoformat(),
        "equity": float(equity),
    }
    # Exclusive creation prevents accidentally resetting the day's drawdown baseline.
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main() -> None:
    load_dotenv()
    config = ExnessConfig.from_env()
    if config.server != "Exness-MT5Trial9" or config.symbol != "XAUUSDm":
        raise RuntimeError("Baseline creation is restricted to Exness-MT5Trial9 / XAUUSDm.")
    broker = ExnessMT5Broker(config)
    account = broker._mt5.account_info()
    if (
        account is None
        or account.server != "Exness-MT5Trial9"
        or int(getattr(account, "login", -1)) != config.login
        or account.trade_mode != broker._mt5.ACCOUNT_TRADE_MODE_DEMO
        or str(getattr(account, "currency", "")).upper() != "USD"
    ):
        raise RuntimeError("Connected account identity, demo mode, or USD currency check failed.")
    equity = broker.get_equity()
    print("Verified Exness demo account. No orders will be sent.")
    print(f"Current equity: USD {equity:.2f}")
    print(f"Baseline date (local): {date.today().isoformat()}")
    confirmation = input("Type CREATE DAILY BASELINE to save this exact equity: ").strip()
    if confirmation != "CREATE DAILY BASELINE":
        print("Cancelled; no baseline written.")
        return
    create_baseline(equity, Path("data/daily_equity.json"))
    print("Daily baseline created locally. It is excluded from Git.")


if __name__ == "__main__":
    main()
