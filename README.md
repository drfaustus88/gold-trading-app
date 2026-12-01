# Gold Trading App

Professional Python application for gold trading research, backtesting, risk management, and live execution.

> **Recommended Broker**: **OANDA** (much easier verification than eToro)

**Investor Note**: At the end of every major phase we publish a downloadable Android APK as a GitHub Release.

---

## Project Progress

```
Overall Progress: [███████░░░░░░░░░░░░░] 48%
```

| Phase | Description | Status |
|-------|-------------|--------|
| **1. Foundation** | Repo structure, packaging, config, logging, core models | ✅ Complete |
| **2. Data Layer** | Multi-broker providers (OANDA + eToro + Yahoo) | ✅ Complete |
| **3. Strategy Framework** | RSI + MA Crossover + indicators | ✅ Complete |
| **4. Backtesting** | Full long/short engine | ✅ Complete |
| **5. Risk Management** | Position sizing & limits | ⏳ Next |
| **6. Execution** | Paper + live | ⏳ Planned |
| **7. Mobile / Dashboard** | Android APK | ⏳ Planned |

---

## Supported Brokers

| Broker     | Gold Symbol | Verification | Status      | Recommendation      |
|------------|-------------|--------------|-------------|---------------------|
| **OANDA**  | `XAU_USD`   | Easier       | Ready       | **Primary choice**  |
| eToro      | `GOLD`      | Harder       | Ready       | Secondary           |
| Yahoo Finance | `GC=F`   | None         | Ready       | Fallback only       |

---

## How to get OANDA API access (Practice account)

1. Go to → [https://www.oanda.com](https://www.oanda.com)
2. Open a **Practice** account (very easy, usually approved quickly)
3. Log in → go to **Manage API Access** (or Account → API)
4. Generate a **Personal Access Token**
5. Copy your **Account ID** and **API Token**

Then set:

```bash
export OANDA_API_TOKEN="your_token_here"
export OANDA_ACCOUNT_ID="your-account-id"
```

---

## Quick test

```bash
python -c "
from gold_trader.data.providers import OandaProvider
p = OandaProvider(practice=True)
print(p.get_live_quote())
"
```

---

**Next**: Risk Management module + first investor APK.
