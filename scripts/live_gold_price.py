#!/usr/bin/env python3
"""Quick script to fetch live gold price + recent bars from eToro."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gold_trader.data.providers import EtoroProvider
from gold_trader.utils.logging import setup_logging


def main() -> None:
    setup_logging()
    provider = EtoroProvider()

    print("\n" + "=" * 45)
    print("  GOLD Live Price (eToro)")
    print("=" * 45)

    quote = provider.get_live_quote("GOLD")

    if quote:
        ask = float(quote.get("ask") or 0)
        bid = float(quote.get("bid") or 0)
        mid = (ask + bid) / 2
        spread = ask - bid

        print(f"  Symbol     : GOLD")
        print(f"  Ask        : {ask:,.2f}")
        print(f"  Bid        : {bid:,.2f}")
        print(f"  Mid        : {mid:,.2f}")
        print(f"  Spread     : {spread:.2f}")
        print(f"  As of      : {quote.get('asOf')}")
    else:
        print("  Could not fetch live quote.")
        print("  → Make sure ETORO_API_KEY and ETORO_USER_KEY are set.")
        return

    print("\n" + "-" * 45)
    print("  Recent 1h candles")
    print("-" * 45)

    bars = provider.get_historical(timeframe="1h", limit=5)
    if bars:
        for bar in bars[-5:]:
            ts = bar.timestamp.strftime("%Y-%m-%d %H:%M")
            print(f"  {ts}  O:{bar.open:.2f}  H:{bar.high:.2f}  L:{bar.low:.2f}  C:{bar.close:.2f}")
    else:
        print("  No historical bars returned.")

    print()


if __name__ == "__main__":
    main()
