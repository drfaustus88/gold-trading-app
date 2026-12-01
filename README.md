# Gold Trading App (XAUUSD)

Professional Python application for gold (XAUUSD / GC) trading research, backtesting, risk management, and (optional) live execution.

> **Status**: Foundation phase complete. Building solid architecture first.

---

## Project Progress

```
Overall Progress: [██░░░░░░░░░░░░░░░░░░] 10%
```

| Phase | Description | Status | Progress |
|-------|-------------|--------|----------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete | 100% |
| **2. Data Layer** | Gold price providers (Yahoo, broker APIs), storage, cleaning | 🔄 Next | 0% |
| **3. Strategy Framework** | Base strategy interface, indicators, example strategies | ⏳ Planned | 0% |
| **4. Risk Management** | Position sizing, max drawdown, stop-loss / take-profit rules | ⏳ Planned | 0% |
| **5. Backtesting Engine** | Historical simulation, performance metrics, reports | ⏳ Planned | 0% |
| **6. Execution / Broker** | Paper trading + live broker integration (optional) | ⏳ Planned | 0% |
| **7. Dashboard / CLI** | Monitoring, alerts, simple UI | ⏳ Planned | 0% |
| **8. Hardening** | Tests, CI, docs, security, packaging | ⏳ Planned | 0% |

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
│   └── gold_trader/
│       ├── __init__.py
│       ├── main.py
│       ├── core/                 # Core engine & domain models
│       │   ├── __init__.py
│       │   ├── engine.py
│       │   └── models.py
│       ├── data/                 # Market data providers & storage
│       │   ├── __init__.py
│       │   ├── providers.py
│       │   └── storage.py
│       ├── strategies/           # Trading strategies
│       │   ├── __init__.py
│       │   ├── base.py
│       │   └── examples/
│       ├── risk/                 # Risk & money management
│       │   ├── __init__.py
│       │   └── manager.py
│       ├── execution/            # Order execution / brokers
│       │   ├── __init__.py
│       │   └── broker.py
│       ├── backtest/             # Backtesting engine
│       │   ├── __init__.py
│       │   └── engine.py
│       └── utils/
│           ├── __init__.py
│           └── logging.py
├── tests/
│   ├── unit/
│   └── integration/
├── notebooks/                    # Research & exploration
├── scripts/                      # Utility scripts
├── docs/
└── .github/
    └── workflows/
        └── ci.yml
```

This structure follows modern Python best practices (src layout), clean separation of concerns, and is ready to scale from research → paper → live.

---

## Quick Start (once dependencies are ready)

```bash
git clone https://github.com/drfaustus88/gold-trading-app.git
cd gold-trading-app
python -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"
```

---

## Roadmap Highlights

1. **Data Layer first** – reliable, high-quality gold price data is non-negotiable.
2. **Risk before alpha** – position sizing and drawdown control come before fancy strategies.
3. **Backtest rigorously** – no live money until metrics look solid.
4. **Paper trade** – then consider live with small size.

---

## Contributing / Building Together

This is a collaborative build. We will work phase by phase.
Open issues or discuss next steps. Progress will be updated in this README after each major milestone.

**Current focus**: Finalize foundation → start Data Layer.
