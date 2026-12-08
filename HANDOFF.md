# Gold Trading App — AI Handoff

Last updated: 2026-12-08
Repository: https://github.com/drfaustus88/gold-trading-app

## Start here

Read this file and `README.md` before changing code. The README's 68% figure is a working estimate, not a measured completion metric.

## Current repository state

Latest safety commits on `main` (8 Dec 2026):
- `601dde9` — Remove unreachable Exness order-submission code.
- `4b3f703` — Test that Exness order submission remains hard-locked.
- The unreachable legacy `mt5.order_send()` block has been removed from `src/gold_trader/execution/exness_mt5.py`.
- `place_order()` now only marks the requested order `REJECTED` and returns; it does not access an MT5 session or call the MT5 API.
- New test: `tests/unit/test_exness_order_lock.py`, which verifies rejection without an MT5 connection.
- GitHub Actions CI passed for both safety commits: [broker cleanup run](https://github.com/drfaustus88/gold-trading-app/actions/runs/47965673784) and [order-lock regression test run](https://github.com/drfaustus88/gold-trading-app/actions/runs/47965699699).
- These CI successes verify the configured automated test workflow; they do not replace physical Android testing or a fresh local Windows/MT5 integration test.


- Default branch: `main`
- Android implementation branch: `feature/android-monitor-v1`
- Latest README progress update commit on `main`: `4f5b779f9751959600d5b764b5f7047fd7bf784d` (8 Dec 2026).
  - Message: `Update project progress after successful Android APK build`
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

- Keep the project read-only / dry-run by default.
- Exness account target is the demo server `Exness-MT5Trial9`, symbol `XAUUSDm`.
- `EXNESS_ALLOW_LIVE=false`.
- The Python runner `scripts/exness_auto.py` is a read-only signal monitor with fail-closed checks and no order-submission pathway.
- `ExnessMT5Broker.place_order()` is hard-locked to reject orders; unreachable legacy order-sending code was removed on 8 Dec 2026 and a regression test was added.
- Never add order placement, automatic execution, or a live-trading switch as part of Android work.
- Never put MT5 credentials, `.env`, or private account/equity records in the APK, repository, logs, or a public service.

Any future phone data connection must be a separately designed, authenticated, encrypted, **read-only** bridge. A sensible design is a local Windows Python service reading MT5 data and exposing only explicitly allowlisted read endpoints; do not expose the terminal or credentials directly to the internet. Threat-model and approve the design before implementation.

## Python project baseline

Previously verified local test result: `23 passed, 2 skipped, 1 warning`. The warning was from existing `datetime.utcnow()` usage in `tests/unit/test_models.py`; skipped tests depended on eToro credentials. Re-run the current test suite before relying on this baseline.

The risk manager is intended to fail closed. Existing defaults previously checked include 1% max risk per trade, 3% max daily drawdown, and 3 maximum open positions. Verify current source before changing these values.

The daily equity baseline file `data/daily_equity.json` is private/local and ignored by Git. Do not commit it. Do not stage unrelated repair scripts, backups, local data, secrets, or virtual environments.

## Next work — in order

1. Re-check current GitHub branch heads, workflow run, artifact availability/expiry, and release state before acting; do not infer a release from a successful Actions run.
2. Reconcile the divergent Android branch with `main` carefully; inspect ancestry and file-level differences first, and do not merge blindly.
3. Have the user install the latest Android debug APK on the Samsung A14 when practical; verify scrolling and capture remaining UI defects. A successful CI build is not proof of device installation/runtime success.
4. Inspect the Android app's current networking, permissions, and UI state before designing integration. The earlier inspection found no configured backend/API client and no Android internet permission.
5. Design a secure, authenticated, read-only MT5 data bridge. Keep all broker credentials on the Windows MT5 host. Expose only required market/account/indicator/status fields; no order endpoints.
6. Add tests for bridge authentication, authorization, stale data, disconnection, timeouts, and fail-closed behavior; add Android loading/error/offline states.
7. Build and test again. Only then prepare a properly signed, versioned public APK release. Clearly distinguish debug artifacts from signed release APKs.

## Working with the owner

The owner prefers concrete progress updates with a visible checklist/progress bar. Explain actions in simple steps and avoid asking for details already recorded here. The owner uses Windows PowerShell and has a Samsung Galaxy A14. The owner has said Notepad is unavailable on their machine.

## Verification links

- Repository: https://github.com/drfaustus88/gold-trading-app
- README: https://github.com/drfaustus88/gold-trading-app/blob/main/README.md
- Android branch: https://github.com/drfaustus88/gold-trading-app/tree/feature/android-monitor-v1
- Android Actions workflow: https://github.com/drfaustus88/gold-trading-app/actions/workflows/android-apk.yml
- Scroll-fix commit: https://github.com/drfaustus88/gold-trading-app/commit/75e8f8704e6872da9ef2ca166ad6c7d8343249d2
- README progress commit: https://github.com/drfaustus88/gold-trading-app/commit/85250c7679e238fc16d0c857235aa771e626099a
