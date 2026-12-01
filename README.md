# Gold Trading App

Professional Python application for gold trading research, backtesting, risk management, and (optional) live execution via **eToro**.

> **Status**: Phase 3 (Strategy Framework) in progress.

**Investor Note**: At the end of every major phase we publish a downloadable Android APK as a GitHub Release.

---

## Project Progress

```
Overall Progress: [██████░░░░░░░░░░░░░░] 38%
```

| Phase | Description | Status | Progress | APK Release |
|-------|-------------|--------|----------|-------------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete | 100% | Pending |
| **2. Data Layer** | eToro GOLD provider (live + historical), storage, tests | ✅ Complete | 100% | Pending |
| **3. Strategy Framework** | Base strategy + indicators + example strategies | 🔄 In Progress | 60% | Yes |
| **4. Risk Management** | Position sizing & limits | ⏳ Planned | 0% | Yes |
| **5. Backtesting Engine** | Historical simulation | ⏳ Planned | 0% | Yes |
| **6. Execution / Broker** | Paper + live via eToro | ⏳ Planned | 0% | Yes |
| **7. Mobile / Dashboard** | Android app | ⏳ Planned | 0% | Yes |
| **8. Hardening** | Tests, CI, polish | ⏳ Planned | 0% | Yes |

---

## Strategy Framework (current)

### Indicators
- SMA, EMA
- RSI (Wilder)
- ATR

### Included Strategies
1. **MovingAverageCrossover** – classic EMA cross (12/26)
2. **RSIMeanReversion** – buy oversold / sell overbought (great for gold ranges)

Both strategies output clean `Signal` objects that the rest of the system can consume.

---

## Broker: eToro

- Primary instrument: `GOLD` (instrumentId 18)
- Live + historical data fully working

```bash
python scripts/live_gold_price.py
```

---

**Next**: Finish strategy polish → Risk Management → First investor APK
