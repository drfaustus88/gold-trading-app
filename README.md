# Gold Trading App

Professional Python application for gold trading research, backtesting, risk management, and (optional) live execution via **eToro**.

> **Status**: Foundation phase complete. eToro connected. Moving into Data Layer.

**Investor Note**: At the end of every major phase we will publish a **downloadable Android APK** (demo / investor preview) as a GitHub Release.

---

## Project Progress

```
Overall Progress: [██░░░░░░░░░░░░░░░░░░] 12%
```

| Phase | Description | Status | Progress | APK Release |
|-------|-------------|--------|----------|-------------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete | 100% | Pending |
| **2. Data Layer** | eToro price provider (GOLD), storage, cleaning | 🔄 In Progress | 5% | Yes – Live gold price demo APK |
| **3. Strategy Framework** | Base strategy interface, indicators, example strategies | ⏳ Planned | 0% | Yes |
| **4. Risk Management** | Position sizing, max drawdown, stop-loss / take-profit rules | ⏳ Planned | 0% | Yes |
| **5. Backtesting Engine** | Historical simulation, performance metrics, reports | ⏳ Planned | 0% | Yes |
| **6. Execution / Broker** | Paper + live trading via eToro | ⏳ Planned | 0% | Yes – Paper trading APK |
| **7. Mobile / Dashboard** | Full Android app + monitoring UI | ⏳ Planned | 0% | Yes – Primary investor APK |
| **8. Hardening & Polish** | Tests, CI, security, packaging, store-ready | ⏳ Planned | 0% | Yes – Production-ready APK |

---

## Broker: eToro

- **Primary instrument**: `GOLD` (eToro non-expiry gold, instrumentId **18**)
- Also available: `GLD` (SPDR Gold ETF)
- Live quote support confirmed via API
- Full trading scopes available (demo + real)
- Rate limits: 60 reads / min, 20 writes / min (comfortable for our use case)

---

## Strong Project Structure

```
gold-trading-app/
├── README.md
├── LICENSE
├── pyproject.toml
├── requirements.txt
├── .gitignore
├── .env.example
├── config/
│   └── settings.yaml
├── src/
│   └── gold_trader/          # Python core engine
│       ├── core/
│       ├── data/                 # ← Next focus (eToro provider)
│       ├── strategies/
│       ├── risk/
│       ├── execution/
│       ├── backtest/
│       └── utils/
├── mobile/                   # Android / Kivy / Flutter (later)
├── tests/
├── notebooks/
├── scripts/
├── docs/
└── .github/
    └── workflows/
        └── ci.yml
```

---

## Current Focus

**Phase 2 – Data Layer** using the live eToro connection.

We will implement:
1. `EtoroGoldProvider` that fetches live and historical GOLD prices
2. Clean storage layer
3. Simple CLI / script to verify live gold price

Once this is solid we can cut the first investor APK.

---

**Ready to build the Data Layer now.**
