# Gold Trading App (XAUUSD)

Professional Python application for gold (XAUUSD / GC) trading research, backtesting, risk management, and (optional) live execution.

> **Status**: Foundation phase complete. Building solid architecture first.

**Investor Note**: At the end of every major phase we will publish a **downloadable Android APK** (demo / investor preview) as a GitHub Release so potential buyers can try the product on their phone.

---

## Project Progress

```
Overall Progress: [██░░░░░░░░░░░░░░░░░░] 10%
```

| Phase | Description | Status | Progress | APK Release |
|-------|-------------|--------|----------|-------------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete | 100% | Coming (Phase 1 demo APK) |
| **2. Data Layer** | Gold price providers (Yahoo, broker APIs), storage, cleaning | 🔄 Next | 0% | Yes – Live gold price demo APK |
| **3. Strategy Framework** | Base strategy interface, indicators, example strategies | ⏳ Planned | 0% | Yes |
| **4. Risk Management** | Position sizing, max drawdown, stop-loss / take-profit rules | ⏳ Planned | 0% | Yes |
| **5. Backtesting Engine** | Historical simulation, performance metrics, reports | ⏳ Planned | 0% | Yes – Backtest results viewer APK |
| **6. Execution / Broker** | Paper trading + live broker integration | ⏳ Planned | 0% | Yes – Paper trading APK |
| **7. Mobile / Dashboard** | Full Android app + monitoring UI | ⏳ Planned | 0% | Yes – Primary investor APK |
| **8. Hardening & Polish** | Tests, CI, security, packaging, store-ready | ⏳ Planned | 0% | Yes – Production-ready APK |

---

## Investor APK Releases

Every completed phase will end with a **GitHub Release** that includes:

- A downloadable **.apk** file (Android)
- Short release notes explaining what investors can try in that version
- Version tag matching the phase (e.g. `v0.2.0-data-layer`)

You (and potential investors) will be able to download the APK directly from the **Releases** page of this repository:
https://github.com/drfaustus88/gold-trading-app/releases

### Mobile Strategy
The core engine is pure Python (high quality for research & backtesting).  
For Android APKs we will use one of these approaches (decided during Phase 2–3):

1. **Kivy + Buildozer** (keep everything in Python) – fastest path for early demos
2. **Flutter** or **React Native** frontend talking to the Python backend (better long-term UX)
3. Hybrid: Python core + simple native Android shell for investor previews

Early phase APKs will be functional demos (live gold price, simple signals, paper trading). Later phases become full product previews.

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
│       ├── data/
│       ├── strategies/
│       ├── risk/
│       ├── execution/
│       ├── backtest/
│       └── utils/
├── mobile/                   # Android / Kivy / Flutter code (coming)
├── releases/                 # Optional local APK archives
├── tests/
├── notebooks/
├── scripts/
├── docs/
└── .github/
    └── workflows/
        └── ci.yml
```

---

## Recommended Connectors to Enable

These will make development, trading, and investor outreach much stronger:

### Highest Priority (Trading & Product)
| Connector | Why |
|-----------|-----|
| **Interactive Brokers (IBKR)** | Best-in-class for gold futures / CFDs, paper trading, and real execution |
| **Stripe** or **Paypal** | Accept payments if you sell licenses / subscriptions to the app |
| **Robinhood** / **Webull** / **etoro** | Alternative retail brokers (pick the one you already use) |

### Project & Investor Management
| Connector | Why |
|-----------|-----|
| **Notion** or **Linear** | Clean project tracking, investor updates, roadmap |
| **Google Drive** | Share decks, financial models, and private docs with investors |
| **Gamma** | Beautiful investor presentation decks |
| **HubSpot** | Simple CRM to track interested investors |

### Nice to Have
- **Coinbase** (if you expand to crypto-gold products later)
- **Finary** / **Scalable Capital** (portfolio tracking)
- **Zapier** (automations between tools)

**Action**: Tell me which ones you want connected and I can guide the auth flow (or you can connect them from the Grok interface).

---

## Quick Start

```bash
git clone https://github.com/drfaustus88/gold-trading-app.git
cd gold-trading-app
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

---

## Roadmap Philosophy

1. Solid Python core first (data → risk → backtest)
2. Investor-ready APK at the end of every phase
3. Paper trade before any real capital
4. Clean separation so the mobile app can evolve independently

**Current focus**: Finish any remaining foundation polish → start **Data Layer** (this will power the first real APK).

Let’s keep building. Which connector would you like to connect first, and shall we move into the Data Layer now?
