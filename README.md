# Gold Trading App

Python-based XAUUSDm (gold) monitoring, market-data, charting and risk-management project using Exness MetaTrader 5.

**Broker environment:** Exness MT5 demo (Exness-MT5Trial9).

## Project Progress

**Overall Progress: 82% (working estimate; monitoring/chart milestone validated locally; Android device verification and release remain outstanding).**

| Phase | Status |
|---|---|
| Foundation and project structure | Complete |
| MT5 demo connectivity and market data | Verified locally |
| Strategy framework and RSI signal monitoring | Implemented; signal monitor is read-only |
| Backtesting | Existing milestone; review coverage before extending |
| Risk management | Implemented with fail-closed checks and unit tests |
| Trade lifecycle journal and account snapshots | Implemented; private runtime records stay local |
| HTML trade chart | Implemented and regenerated locally; H1 candlesticks, RSI(14), SAST time labels, confirmed fill/exit markers, SL/TP levels, P/L, equity and drawdown sections |
| Automated tests | Latest reported result: **52 passed, 2 skipped, 1 warning** |
| Android monitor | Debug APK build previously reported successful; Samsung A14 installation and release verification pending |

### Latest chart verification

The user regenerated data/live_trade_chart.html successfully on 8 December 2026. The displayed monitor reported:

- Symbol/timeframe: XAUUSDm H1
- Latest closed candle: 2026-12-08T04:00:00+00:00
- Close: 3775.537
- RSI(14): 53.43
- Balance/equity: USD 500.00 / USD 500.00
- Daily drawdown: 0.00%

The user confirmed the chart's displayed data and headings. Do not claim that every graph has plotted points unless separately inspected.

## Safety — Critical

- **The automated runner is read-only / dry-run. Do not enable order execution.**
- scripts/exness_auto.py is a signal monitor and has no order-submission pathway.
- ExnessMT5Broker.place_order() is hard-locked to reject orders.
- Keep EXNESS_ENABLE_DEMO_TRADING=false and EXNESS_ALLOW_LIVE=false.
- Live trading is unsupported. Never add or restore an order-submission pathway without an explicit, separately reviewed user request.
- Do not place, simulate, or submit trades while performing chart, test, README, CI, or Android work.
- Private runtime data, credentials, daily baselines and generated HTML belong locally and must not be committed.

## Remaining Work

1. Inspect the rendered chart visually, including whether equity and drawdown plots contain actual data points.
2. Review and, if appropriate, fix the existing datetime.utcnow() deprecation warning in tests/unit/test_models.py.
3. Review the untracked src/gold_trader/utils/daily_baseline.py before deciding whether it belongs in source control.
4. Review .gitignore against all private/runtime paths; do not stage broad wildcards or all untracked files.
5. Re-run the full test suite after any source changes.
6. Verify Android APK installation and monitoring behavior on the Samsung A14.
7. Complete secure, authenticated, read-only bridge design and APK release only after review.

## Git Hygiene

The current local working tree has a modified scripts/render_trade_chart.py and untracked local files. Do not use git add . or git add -A.

Keep these out of commits unless individually reviewed and explicitly approved:
- data/ (private account records, market bars, journals, generated chart and baseline)
- .env and all credentials
- fix_connection.py, repair_connection.py (local repair utilities; review before any inclusion)
- *.backup, *.backup2, *.backup3, and *.before_*
- tests/tmp_corrupt.json

Potentially legitimate source file requiring review:
- src/gold_trader/utils/daily_baseline.py

Only stage specifically reviewed source/test/documentation files.

## Local Development Notes

- Windows PowerShell working directory: C:\Windows\System32\gold-trading-app
- Use the project virtual environment: .\.venv\Scripts\python.exe
- User does not have Notepad available; provide concise PowerShell commands and verify each step.
- Avoid large multiline commands pasted into PowerShell. Give one short command at a time and wait for output.

## Latest Known Test Result

    52 passed, 2 skipped, 1 warning

The warning is a DeprecationWarning for datetime.utcnow() in tests/unit/test_models.py; it did not fail the suite.
