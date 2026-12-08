# AI Handover — Gold Trading App

Last updated: 8 December 2026

## Repository

- GitHub: https://github.com/drfaustus88/gold-trading-app
- Default branch: main
- Local Windows checkout: C:\Windows\System32\gold-trading-app
- Shell: PowerShell
- Python: use the project virtual environment at .venv\Scripts\python.exe
- User prefers short, single-command PowerShell instructions. Give one command, wait for output, then continue. Do not use Notepad; it is unavailable on the user's machine.

## Current milestone

The local HTML monitor chart was upgraded and regenerated successfully.

Chart path (local/private): data\live_trade_chart.html

Features implemented in scripts/render_trade_chart.py:
- XAUUSDm H1 Japanese candlesticks
- RSI(14) panel with 30/70 guide levels
- South African Standard Time (UTC+2) candle labels
- Confirmed MT5 fill markers
- Stop-loss and take-profit levels
- Exit markers and realized P/L labels
- Balance/equity and daily-drawdown sections
- Auto-refresh every 20 seconds

The user ran:
    python .\scripts\render_trade_chart.py
and it printed:
    C:\Windows\System32\gold-trading-app\data\live_trade_chart.html

The user then pasted the chart's displayed values:
- Latest closed candle: 2026-12-08T04:00:00+00:00
- Close: 3775.537
- RSI(14): 53.43
- Balance: USD 500.00
- Equity: USD 500.00
- Daily drawdown: 0.00%

The pasted text confirms these readings and chart headings. It does NOT prove that equity/drawdown graphs have plotted points; inspect the actual rendered chart and data before claiming that.

## Latest tests

User reported the complete test suite:
    52 passed, 2 skipped, 1 warning in 1.04s

The warning is a DeprecationWarning from tests/unit/test_models.py using datetime.utcnow(). It is non-fatal. Consider replacing it with timezone-aware UTC datetime only after inspecting the surrounding imports and tests.

## Critical trading safety

Treat this project as a read-only monitor. Preserve this state:
- scripts/exness_auto.py is a read-only signal monitor / dry-run runner.
- It has no order-submission pathway.
- ExnessMT5Broker.place_order() is hard-locked to reject orders.
- EXNESS_ENABLE_DEMO_TRADING=false
- EXNESS_ALLOW_LIVE=false
- Live trading is unsupported.
- Never turn on order execution or restore order submission as part of routine continuation.
- Do not place, simulate, or submit orders.
- Preserve fail-closed risk checks.

Earlier verified MT5 demo details:
- Server: Exness-MT5Trial9
- Symbol: XAUUSDm
- Account balance/equity: USD 500.00
- MT5 terminal path: C:\Program Files\MetaTrader 5 EXNESS\terminal64.exe
Do not expose credentials or request that the user paste .env secrets.

## Last local Git status supplied by user

    M scripts/render_trade_chart.py
    ?? data/
    ?? fix_connection.py
    ?? repair_connection.py
    ?? scripts/exness_auto.py.backup
    ?? scripts/render_trade_chart.before_close_only_fix.py
    ?? scripts/render_trade_chart.before_time_axis.py
    ?? scripts/render_trade_chart.py.backup
    ?? src/gold_trader/execution/exness_mt5.py.backup
    ?? src/gold_trader/execution/exness_mt5.py.backup2
    ?? src/gold_trader/execution/exness_mt5.py.backup3
    ?? src/gold_trader/risk/manager.py.backup
    ?? src/gold_trader/utils/__init__.py.backup
    ?? src/gold_trader/utils/daily_baseline.py
    ?? tests/tmp_corrupt.json

Important:
- Only scripts/render_trade_chart.py was shown as modified tracked source.
- Do NOT use git add . or git add -A.
- Keep data/, .env, account records, logs, generated HTML, backups, repair scripts, and tests/tmp_corrupt.json out of commits.
- src/gold_trader/utils/daily_baseline.py may be legitimate source; inspect it before deciding whether to include it.
- Review .gitignore carefully before staging anything.
- Do not delete backup files; they are retained recovery copies.

## README update already made

On 8 December 2026, README.md was updated directly on GitHub with commit:
    659470ff99a6499d776e3ef06248c68cf0c8690e

The README now records the chart milestone, current monitor readings, latest tests, dry-run safety and remaining work. Do not overwrite that update with stale progress information.

## Suggested next actions

1. Have the user inspect the rendered chart visually and confirm whether the equity and drawdown graphs contain plotted points.
2. Review scripts/render_trade_chart.py diff and test coverage; do not stage or commit automatically.
3. Inspect src/gold_trader/utils/daily_baseline.py and check whether it is required and safe to track.
4. Inspect .gitignore and ensure private data, credentials, generated chart, logs, and backups are excluded.
5. Optionally fix the datetime.utcnow() warning, run the complete test suite again.
6. Only stage specifically reviewed files. Before any commit, show the exact staged file list and ask for confirmation.
7. Android status from earlier README: debug APK build reported successful on 5 Dec 2026; Samsung A14 installation and public release still pending. Verify current artifacts before making further claims.
8. Keep the README progress estimate honest; 82% is a working estimate, not a measured completion metric.

## User workflow preferences

- Visual learner; prefers clear, sequential steps.
- Include a visible progress bar/checklist in milestone updates.
- Give expected output for commands.
- Use concise PowerShell commands, one at a time.
- Avoid asking the user to edit files manually in Notepad.
