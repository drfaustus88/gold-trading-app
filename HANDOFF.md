# Gold Trading App — AI Handoff

Last updated: 2026-12-08 (automatic demo runner and chart)
Repository: https://github.com/drfaustus88/gold-trading-app

## Start here

Read this file and `README.md` before changing code. The README's 76% figure is a working estimate, not a measured completion metric.

## Current repository state

Latest implementation commits on `main` (8 Dec 2026):
- `42a77ab` — Add opt-in Exness demo-only order execution.
- `7213447` — Validate demo orders with MT5 order_check.
- `c373804` — Connect RSI runner to guarded automatic demo execution and journal.
- `38b8ab4` — Add local chart for real demo fills and market bars.
- `4b418d4` — Refresh trade chart from live demo market and fill journal.
- `a5a682e` — Record actual confirmed demo fill volume.
- `9530726` — Ignore private demo trade journals and rendered chart.
- `01ddb06` — Add trade journal/chart tests (this commit's first CI run failed on import; fixed in `21ab91f`).
- `21ab91f` — Make chart import work in tests and direct runner execution; latest CI run passed all Python 3.10/3.11/3.12 test jobs.

Earlier safety-hardening commits on `main` (8 Dec 2026):
- `601dde9` — Remove unreachable Exness order-submission code.
- `4b3f703` — Test that Exness order submission remains hard-locked.
- The unreachable legacy `mt5.order_send()` block has been removed from `src/gold_trader/execution/exness_mt5.py`.
- The old unconditional order path was removed, then replaced with explicitly opt-in demo-only execution. Current `place_order()` rejects by default and verifies configured login, server, demo mode, symbol, side, volume, SL/TP, order_check, and fill details before accepting a fill.
- Added fake-terminal order flow tests in `tests/unit/test_exness_demo_order_flow.py` for successful fills, wrong login, failed order_check, partial fills and invalid fill data.
- Added `scripts/set_daily_baseline.py` and `tests/unit/test_daily_baseline.py`; the utility reads equity from the verified demo terminal, requires explicit typed confirmation, creates the daily file exclusively (never overwrites), and does not send orders.
- Added persistent same-bar submission guard in `scripts/exness_auto.py` with private `data/signal_attempts.jsonl`; tests in `tests/unit/test_signal_attempt_guard.py` check restart duplicate prevention.
- Startup connection now also verifies configured MT5 login; invalid order sides are rejected.
- GitHub Actions CI passed for both safety commits: [broker cleanup run](https://github.com/drfaustus88/gold-trading-app/actions/runs/47965673784) and [order-lock regression test run](https://github.com/drfaustus88/gold-trading-app/actions/runs/47965699699).
- These CI successes verify the configured automated test workflow; they do not replace physical Android testing or a fresh local Windows/MT5 integration test.


- Default branch: `main`
- Android implementation branch: `feature/android-monitor-v1`
- Trade lifecycle added on `main`: MT5 closing deal history filtered by robot magic, deduplicated close journal, account snapshots, and graph panels for exits, realized P/L, equity and daily drawdown. Tests added in `tests/unit/test_exness_closed_deals.py` and `tests/unit/test_trade_lifecycle.py`; chart tests cover the equity/drawdown panels.
- Latest README progress update is the current 76% working estimate; check GitHub commit history for the newest README commit.
  - Message: `Document opt-in automatic demo trading and trade chart`
- Android dashboard scroll fix commit on `feature/android-monitor-v1`:
  `75e8f8704e6872da9ef2ca166ad6c7d8343249d2`
  - Message: `Fix Android dashboard vertical scrolling on small screens`
- Android workflow: `.github/workflows/android-apk.yml`
- Android entry screen: `android/app/src/main/java/com/fast/execute/goldmonitor/MainActivity.kt`

Do not assume the Android branch has been merged into `main`. Inspect current remote branches and commit ancestry before merging or cherry-picking.

## Confirmed Android status

The GitHub Actions Android APK workflow completed successfully for the scroll-fix commit. It builds a **debug APK artifact**. A successful build proves compilation and artifact generation only; it does not prove installation on a physical device, runtime correctness, MT5 connectivity, or a public GitHub Release.

The Android app is currently an offline/read-only monitor shell. Its market/account values are not connected to the Windows MT5 terminal. The previous screen showed unavailable values and a disconnected MT5 status. The scroll fix adds vertical scrolling so content can be reached on smaller screens.

Target test device: Samsung Galaxy A14, Android 13. Physical installation and UI verification remain pending.

## Trading safety — mandatory

- Demo automatic execution is OFF by default. Keep it OFF until the owner intentionally enables it on their own Windows MT5 machine.
- Approved target is Exness demo server `Exness-MT5Trial9`, symbol `XAUUSDm`; broker code also verifies the actual connected account's server and DEMO trade mode before order submission.
- `EXNESS_ALLOW_LIVE=true` is explicitly rejected; live trading is unsupported.
- To opt in on the owner's Windows host only, set `EXNESS_ENABLE_DEMO_TRADING=true` in the private `.env`. Do not add this setting to GitHub, workflows, Android, or deployment secrets.
- Runner automatically submits an approved RSI signal only when the opt-in switch is enabled and all risk checks pass. Limits: 0.75% equity risk per trade, 3% daily drawdown stop, one open position, same-day manually maintained daily equity baseline.
- Broker validates market order, XAUUSDm symbol, volume, correct-side stop-loss/take-profit, actual demo account, and MT5 order_check before order_send. Failed checks reject the order.
- Chart/journal are local only: `data/market_bars.jsonl`, `data/trade_events.jsonl`, `data/signal_attempts.jsonl`, `data/account_snapshots.jsonl`, `data/daily_equity.json`, `data/live_trade_chart.html`. The graph plots closed H1 candle closes, confirmed entry markers, and stop-loss/take-profit levels; it is not tick-by-tick and does not yet show exit/P&L history. All these files must remain gitignored/private.
- Do not put MT5 credentials, `.env`, or private account/equity records in the APK, repository, logs, or a public service.
- CI does not prove broker integration or actual execution. Before first demo run, manually confirm the Exness terminal is logged into the intended demo account, confirm daily baseline date/equity, verify symbol and minimum volume, and supervise the initial run. Stop the runner if any account mismatch, unexpected order, or unexplained rejection occurs.

Any future phone data connection must be a separately designed, authenticated, encrypted, **read-only** bridge. A sensible design is a local Windows Python service reading MT5 data and exposing only explicitly allowlisted read endpoints; do not expose the terminal or credentials directly to the internet. Threat-model and approve the design before implementation.

## Python project baseline

Previously verified local test result: `23 passed, 2 skipped, 1 warning`. The warning was from existing `datetime.utcnow()` usage in `tests/unit/test_models.py`; skipped tests depended on eToro credentials. Re-run the current test suite before relying on this baseline.

The risk manager is intended to fail closed. Existing defaults previously checked include 1% max risk per trade, 3% max daily drawdown, and 3 maximum open positions. Verify current source before changing these values.

The daily equity baseline file `data/daily_equity.json` is private/local and ignored by Git. Do not commit it. Do not stage unrelated repair scripts, backups, local data, secrets, or virtual environments.

## Next work — in order

1. Confirm latest CI for fake-MT5 order flow and duplicate-signal guard is green on Python 3.10/3.11/3.12. Tests use a fake MT5 interface and do not place orders.
2. On the owner's Windows machine, keep demo switch OFF initially; run unit tests, confirm the terminal is the intended Exness-MT5Trial9 DEMO account and configured login, and inspect XAUUSDm volume specs.
3. Run `python scripts/set_daily_baseline.py` from the repository root. It reads actual account equity, checks the configured login/server/demo mode/USD currency, displays the current equity and requires typing `CREATE DAILY BASELINE`. It refuses to overwrite `data/daily_equity.json`. Do not commit that file.
3. Run the robot first in dry-run and inspect `data/live_trade_chart.html`. Only after owner verification, explicitly enable `EXNESS_ENABLE_DEMO_TRADING=true` locally and supervise the first demo session. No live-money switch exists.
4. Verify the new lifecycle journal against a real demo history query and check exit markers, net P/L, balance/equity snapshots and daily drawdown graph. Current chart is closed-H1 based, not tick-by-tick.
5. Reconcile the divergent Android branch with `main` carefully; inspect ancestry and file-level differences first, and do not merge blindly.
6. Install the latest Android debug APK on the Samsung A14 and verify scrolling/runtime. The Android app remains offline/read-only and is not connected to the demo robot.
7. Design a separate secure authenticated read-only bridge for the Android dashboard. Never expose order placement through the phone app.
8. Build and test again; only then prepare a signed, versioned public APK release.

## Working with the owner

The owner prefers concrete progress updates with a visible checklist/progress bar. Explain actions in simple steps and avoid asking for details already recorded here. The owner uses Windows PowerShell and has a Samsung Galaxy A14. The owner has said Notepad is unavailable on their machine.

## Verification links

- Repository: https://github.com/drfaustus88/gold-trading-app
- README: https://github.com/drfaustus88/gold-trading-app/blob/main/README.md
- Trade chart renderer: https://github.com/drfaustus88/gold-trading-app/blob/main/scripts/render_trade_chart.py
- Automatic demo runner: https://github.com/drfaustus88/gold-trading-app/blob/main/scripts/exness_auto.py
- Android branch: https://github.com/drfaustus88/gold-trading-app/tree/feature/android-monitor-v1
- Android Actions workflow: https://github.com/drfaustus88/gold-trading-app/actions/workflows/android-apk.yml
- Scroll-fix commit: https://github.com/drfaustus88/gold-trading-app/commit/75e8f8704e6872da9ef2ca166ad6c7d8343249d2
- README progress commit: https://github.com/drfaustus88/gold-trading-app/commit/85250c7679e238fc16d0c857235aa771e626099a
