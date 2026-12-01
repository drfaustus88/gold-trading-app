# Gold Trading App

Professional Python application for gold trading research, backtesting, risk management, and (optional) live execution via **eToro**.

> **Status**: Data Layer in progress. eToro connected & live GOLD quotes working.

**Investor Note**: At the end of every major phase we publish a downloadable Android APK as a GitHub Release.

---

## Project Progress

```
Overall Progress: [███░░░░░░░░░░░░░░░░░] 18%
```

| Phase | Description | Status | Progress | APK Release |
|-------|-------------|--------|----------|-------------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete | 100% | Pending |
| **2. Data Layer** | eToro GOLD provider, live quotes, storage | 🔄 In Progress | 40% | Yes – Live gold price demo APK |
| **3. Strategy Framework** | Base strategy + indicators | ⏳ Planned | 0% | Yes |
| **4. Risk Management** | Position sizing & limits | ⏳ Planned | 0% | Yes |
| **5. Backtesting Engine** | Historical simulation | ⏳ Planned | 0% | Yes |
| **6. Execution / Broker** | Paper + live via eToro | ⏳ Planned | 0% | Yes |
| **7. Mobile / Dashboard** | Android app | ⏳ Planned | 0% | Yes |
| **8. Hardening** | Tests, CI, polish | ⏳ Planned | 0% | Yes |

---

## Broker: eToro

- **Primary instrument**: `GOLD` (instrumentId **18**) – non-expiring gold
- Live bid/ask confirmed working
- Also supports `GLD` (SPDR Gold ETF)
- Full demo + real trading scopes available

### Quick live price check

```bash
# Set your keys first
export ETORO_API_KEY="your_key"
export ETORO_USER_KEY="your_user_key"

python scripts/live_gold_price.py
```

---

## Current Focus

Finishing the Data Layer:
- [x] EtoroProvider with live quotes
- [x] Basic storage
- [ ] Historical candles (next)
- [ ] Clean integration tests

Once historical data is solid we move to strategies and cut the first investor APK
