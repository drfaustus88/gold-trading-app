#!/usr/bin/env python3
"""Quick script to fetch live gold price from eToro."""

from __future__ import annotations

import sys
from pathlib import Path

# Make sure src is on the path when running as script
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gold_trader.data.providers import EtoroProvider
from gold_trader.utils.logging import setup_logging


def main() -> None:
    setup_logging()
    provider = EtoroProvider()

    print("\n=== Live Gold Price (eToro) ===")
    quote = provider.get_live_quote("GOLD")

    if quote:
        print(f"Symbol     : {quote.get('symbol')}")
        print(f"Ask        : {quote.get('ask')}")
        print(f"Bid        : {quote.get('bid')}")
        print(f"Spread     : {quote.get('spread')}")
        print(f"As of      : {quote.get('asOf')}")
    else:
        print("Could not fetch live quote.")
        print("Make sure ETORO_API_KEY and ETORO_USER_KEY are set in your environment.")

    bar = provider.get_latest("GOLD")
    if bar:
        print(f"\nMid price  : {bar.close:.2f}")
        print(f"Timestamp  : {bar.timestamp}")


if __name__ == "__main__":
    main()
