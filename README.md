# Gold Trading App

Professional Python gold trading research and risk management application.

**Broker:** Exness MT5 demo.

**Safety:** Dry-run only. Order submission is locked. Live trading is disabled.

## Project Progress

**Overall Progress: 65% (working estimate)**

| Phase | Status |
|---|---|
| Foundation | Complete |
| Market data and MT5 demo connection | Complete |
| Strategy framework | Complete |
| Backtesting | Existing milestone |
| Risk management | Complete and tested |
| Broker monitoring | Demo monitoring only |
| Android monitor APK | Planned |

## Remaining Work

- Expand integration and failure-mode tests.
- Review daily baseline timezone handling.
- Complete end-to-end monitoring verification.
- Build and test the Android companion application.

## Android Roadmap

Read-only XAUUSDm monitoring, account equity, RSI signals, daily drawdown and MT5 connection status.

**APK status: Demo build available (dashboard preview only).**

### Download the Android monitor (demo build)

[**Download the latest APK**](https://github.com/drfaustus88/gold-trading-app/releases/latest)

Open the link on your Android phone, download `app-debug.apk`, and allow "Install unknown apps" for your browser when Android asks.

- This is a **debug demo build** of a dashboard screen. It is not yet connected to live trading data.
- The trading bot runs on a Windows PC with MetaTrader 5. The phone app does not place trades.
- Trading gold and forex carries a high risk of loss. Nothing here is financial advice, and backtested or past results do not predict future results. Test on a demo account first.

## Safety

- Never commit .env, broker credentials or private account records.
- Keep daily equity records private.
- Live trading remains disabled.
