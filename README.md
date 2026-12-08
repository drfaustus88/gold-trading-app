# Gold Trading App

Professional Python gold trading research and risk management application.

**Broker:** Exness MT5 demo.

**Safety:** Dry-run only. Order submission is permanently hard-locked in the Exness broker adapter and covered by a regression test. Live trading is disabled.

## Project Progress

**Overall Progress: 68% (working estimate)**

| Phase | Status |
|---|---|
| Foundation | Complete |
| Market data and MT5 demo connection | Complete |
| Strategy framework | Complete |
| Backtesting | Existing milestone |
| Risk management | Complete and tested |
| Broker monitoring | Demo monitoring only; order submission permanently hard-locked and regression-tested |
| Android monitor APK | Build successful; Samsung A14 installation test pending |

## Remaining Work

- Expand integration and failure-mode tests beyond the new broker order-lock regression test.
- Review daily baseline timezone handling.
- Complete end-to-end monitoring verification.
- Install and verify the updated Android APK on a Samsung A14.
- Connect the Android monitor to a secure, authenticated, read-only MT5 data bridge.
- Publish the verified Android APK as a GitHub Release.

## Android Roadmap

Read-only XAUUSDm monitoring, account equity, RSI signals, daily drawdown and MT5 connection status.

**APK status: Debug APK build successful (5 Dec 2026).** The Android dashboard scrolling fix was committed on `feature/android-monitor-v1` (`75e8f8704e6872da9ef2ca166ad6c7d8343249d2`). The build artifact was generated successfully; device installation and public release are still pending.

## Safety

- Never commit .env, broker credentials or private account records.
- Keep daily equity records private.
- Live trading remains disabled.
