# Gold Trading App

Professional Python application for gold trading research, backtesting, risk management, and (optional) live execution via **eToro**.

> **Status**: ✅ **Phase 2 (Data Layer) Complete**. Ready for Strategy Framework + first investor APK.

**Investor Note**: At the end of every major phase we publish a downloadable Android APK as a GitHub Release.

---

## Project Progress

```
Overall Progress: [█████░░░░░░░░░░░░░░░] 30%
```

| Phase | Description | Status | Progress | APK Release |
|-------|-------------|--------|----------|-------------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete | 100% | Pending |
| **2. Data Layer** | eToro GOLD provider (live + historical), storage, tests | ✅ Complete | 100% | Next |
| **3. Strategy Framework** | Base strategy + indicators | ⏳ Next | 0% | Yes |
| **4. Risk Management** | Position sizing & limits | ⏳ Planned | 0% | Yes |
| **5. Backtesting Engine** | Historical simulation | ⏳ Planned | 0% | Yes |
| **6. Execution / Broker** | Paper + live via eToro | ⏳ Planned | 0% | Yes |
| **7. Mobile / Dashboard** | Android app | ⏳ Planned | 0% | Yes |
| **8. Hardening** | Tests, CI, polish | ⏳ Planned | 0% | Yes |

---

## Broker: eToro

- **Primary instrument**: `GOLD` (instrumentId **18**)
- Live bid/ask + full historical candles (1m → 1w) fully working
- Clean provider + unit tests included

### Quick live price check

```bash
export ETORO_API_KEY="your_key"
export ETORO_USER_KEY="your_user_key"

python scripts/live_gold_price.py
```

---

## What’s done

### Phase 1 – Foundation ✅
Strong src-layout, core models, config, logging, CI skeleton.

### Phase 2 – Data Layer ✅
- `EtoroProvider` with live quotes + historical OHLC
- File-based storage
- Unit tests (live tests skip cleanly without credentials)
- Improved CLI script

---

## Next Up

1. Strategy Framework (base strategy + a couple of gold-friendly indicators)
2. First investor APK (live gold price + basic dashboard)

Ready when you are.
