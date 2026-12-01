# Gold Trading App

Professional Python application for gold trading research, backtesting, risk management, and (optional) live execution via **eToro**.

> **Status**: Strategy Framework + Backtester ready. Long & Short supported.

**Investor Note**: At the end of every major phase we publish a downloadable Android APK as a GitHub Release.

---

## Project Progress

```
Overall Progress: [███████░░░░░░░░░░░░░] 45%
```

| Phase | Description | Status | Progress | APK Release |
|-------|-------------|--------|----------|-------------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete | 100% | Pending |
| **2. Data Layer** | eToro GOLD provider (live + historical), storage | ✅ Complete | 100% | Pending |
| **3. Strategy Framework** | Base strategy + indicators + RSI & MA strategies | ✅ Complete | 100% | Pending |
| **4. Backtesting** | Full long/short engine + comparison tools | ✅ Complete | 100% | Pending |
| **5. Risk Management** | Position sizing & limits | ⏳ Next | 0% | Yes |
| **6. Execution / Broker** | Paper + live via eToro | ⏳ Planned | 0% | Yes |
| **7. Mobile / Dashboard** | Android app | ⏳ Planned | 0% | Yes |
| **8. Hardening** | Tests, CI, polish | ⏳ Planned | 0% | Yes |

---

## Quick Backtest Comparison

```bash
export ETORO_API_KEY="your_key"
export ETORO_USER_KEY="your_user_key"

python scripts/compare_strategies.py
```

This runs:
- RSI Mean Reversion (25/75 and classic 30/70)
- Moving Average Crossover (12/26 and 8/21)

on the same GOLD 1h data and prints a side-by-side comparison.

---

## Current Capabilities

- Live + historical GOLD data from eToro
- RSI Mean Reversion strategy (tunable)
- Moving Average Crossover strategy
- Full long **and** short backtesting
- Win rate, max drawdown, equity tracking

**Next up**: Risk Management module → then first investor APK.
