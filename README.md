# Gold Trading App

Professional Python application for gold trading research, backtesting, risk management, and (optional) live execution via **eToro**.

> **Status**: Data Layer nearly complete. Live quotes + historical candles working.

**Investor Note**: At the end of every major phase we publish a downloadable Android APK as a GitHub Release.

---

## Project Progress

```
Overall Progress: [████░░░░░░░░░░░░░░░░] 25%
```

| Phase | Description | Status | Progress | APK Release |
|-------|-------------|--------|----------|-------------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete | 100% | Pending |
| **2. Data Layer** | eToro GOLD provider (live + historical), storage | 🔄 Almost done | 85% | Yes – Live gold price demo APK |
| **3. Strategy Framework** | Base strategy + indicators | ⏳ Planned | 0% | Yes |
| **4. Risk Management** | Position sizing & limits | ⏳ Planned | 0% | Yes |
| **5. Backtesting Engine** | Historical simulation | ⏳ Planned | 0% | Yes |
| **6. Execution / Broker** | Paper + live via eToro | ⏳ Planned | 0% | Yes |
| **7. Mobile / Dashboard** | Android app | ⏳ Planned | 0% | Yes |
| **8. Hardening** | Tests, CI, polish | ⏳ Planned | 0% | Yes |

---

## Broker: eToro

- **Primary instrument**: `GOLD` (instrumentId **18**)
- Live bid/ask + full historical candles (1m → 1w) working
- Also supports `GLD`

### Quick live price check

```bash
export ETORO_API_KEY="your_key"
export ETORO_USER_KEY="your_user_key"

python scripts/live_gold_price.py
```

---

## What’s done in Data Layer

- [x] EtoroProvider with live quotes
- [x] Historical OHLC candles (real endpoint)
- [x] Basic file storage
- [ ] Final polish + simple integration test (next)

Once the last polish is done we freeze Phase 2 and start the first investor APK.
