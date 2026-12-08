# Gold Trading App

Professional Python gold trading research and risk management application.

**Broker:** Exness MT5 demo.

**Safety:** Automatic execution is opt-in and restricted in code to the approved Exness-MT5Trial9 demo account. Live trading is not supported. With the demo switch off, the runner remains dry-run.

## Project Progress

**Overall Progress: 76% (working estimate; trade lifecycle history, exit/P&L journal, account snapshots and equity/drawdown graph added; CI and live terminal verification pending)**

| Phase | Status |
|---|---|
| Foundation | Complete |
| Market data and MT5 demo connection | Complete |
| Strategy framework | Complete |
| Backtesting | Existing milestone |
| Risk management | Complete and tested |
| RSI demo execution | Automatic execution path added behind EXNESS_ENABLE_DEMO_TRADING; CI passing; real MT5 demo verification pending |
| Trade graph | Local HTML chart includes closed H1 candles, confirmed fills/exits, realized P/L, equity and daily-drawdown graphs; private journals ignored by Git |
| Android monitor APK | Build successful; Samsung A14 installation test pending |

## Remaining Work

- Run the expanded fake-MT5 tests and perform a supervised first run on the actual Exness demo terminal.
- Verify order_check/order_send retcodes, stop/target placement, partial fills, duplicate-signal prevention, and broker rejections (unit tests added; terminal verification pending).
- Validate the local HTML chart on Windows using real recorded MT5 bars, fills, closing deals and equity snapshots.
- Review daily baseline timezone handling and run scripts/set_daily_baseline.py to initialize today's baseline from the verified MT5 demo equity.
- Complete end-to-end monitoring verification, including MT5 closing deal history and account snapshot accuracy.
- Install and verify the updated Android APK on a Samsung A14.
- Connect the Android monitor to a secure, authenticated, read-only MT5 data bridge.
- Publish the verified Android APK as a GitHub Release.

## Android Roadmap

Read-only XAUUSDm monitoring, account equity, RSI signals, daily drawdown and MT5 connection status.

**APK status: Debug APK build successful (5 Dec 2026).** The Android dashboard scrolling fix was committed on `feature/android-monitor-v1` (`75e8f8704e6872da9ef2ca166ad6c7d8343249d2`). The build artifact was generated successfully; device installation and public release are still pending.

## Safety

- Never commit .env, broker credentials or private account records.
- Keep daily equity records private.
- Live trading is not supported; EXNESS_ALLOW_LIVE=true is rejected.
- Automatic demo execution is OFF by default. Only enable EXNESS_ENABLE_DEMO_TRADING=true on the approved Exness-MT5Trial9 demo terminal after verifying the account, daily baseline, symbol, and risk settings.
- The runner limits risk to 0.75% per trade, daily drawdown to 3%, and open positions to one. These are software controls, not a guarantee against losses.
- Private local files data/market_bars.jsonl, data/trade_events.jsonl, and data/live_trade_chart.html are gitignored.
