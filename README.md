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

**APK status: Not yet built or released.**

## Safety

- Never commit .env, broker credentials or private account records.
- Keep daily equity records private.
- Live trading remains disabled.
