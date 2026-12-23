import inspect
from datetime import datetime, timedelta, timezone

import pytest

import scripts.exness_auto as exness_auto
from scripts.exness_auto import (
    ExecutionGuardLimits,
    apply_lot_cap,
    kill_switch_active,
    load_execution_guard_limits,
    pre_submit_block_reason,
)

NOW = datetime(2026, 12, 21, 14, 0, tzinfo=timezone.utc)
LIMITS = ExecutionGuardLimits(max_spread=0.50, max_lots=0.01, max_bar_age=timedelta(minutes=90))


def check(tmp_path, **overrides):
    args = dict(
        stamp=NOW - timedelta(minutes=61),  # H1 bar that just closed
        now=NOW,
        bid=4000.00,
        ask=4000.20,
        limits=LIMITS,
        stop_file=tmp_path / "STOP",
    )
    args.update(overrides)
    return pre_submit_block_reason(**args)


# --- limits from the environment -------------------------------------------


def test_limits_default_to_strict_values():
    limits = load_execution_guard_limits({})
    assert limits.max_lots == 0.01
    assert limits.max_spread == 0.50
    assert limits.max_bar_age == timedelta(minutes=90)


def test_limits_can_be_overridden_from_environment():
    limits = load_execution_guard_limits({"EXNESS_MAX_LOTS": "0.05", "EXNESS_MAX_SPREAD": "0.8"})
    assert limits.max_lots == 0.05
    assert limits.max_spread == 0.8


@pytest.mark.parametrize("name", ["EXNESS_MAX_LOTS", "EXNESS_MAX_SPREAD"])
@pytest.mark.parametrize("value", ["0", "-1", "nan", "inf", "abc"])
def test_invalid_limit_values_stop_startup(name, value):
    with pytest.raises(RuntimeError, match=name):
        load_execution_guard_limits({name: value})


def test_blank_limit_value_uses_default():
    assert load_execution_guard_limits({"EXNESS_MAX_LOTS": "  "}).max_lots == 0.01


# --- guards -----------------------------------------------------------------


def test_all_guards_pass_for_fresh_bar_and_tight_spread(tmp_path):
    assert check(tmp_path) is None


def test_kill_switch_file_blocks_orders(tmp_path):
    (tmp_path / "STOP").write_text("stop", encoding="utf-8")
    assert kill_switch_active(tmp_path / "STOP") is True
    assert "kill switch" in check(tmp_path)


def test_kill_switch_absent_does_not_block(tmp_path):
    assert kill_switch_active(tmp_path / "STOP") is False


def test_kill_switch_missing_parent_directory_fails_closed(tmp_path):
    stop_file = tmp_path / "missing-data" / "STOP"
    assert kill_switch_active(stop_file) is True


def test_kill_switch_filesystem_error_fails_closed(monkeypatch, tmp_path):
    from pathlib import Path

    stop_file = tmp_path / "STOP"
    original_stat = Path.stat

    def failing_stat(self, *args, **kwargs):
        if self == stop_file:
            raise PermissionError("STOP inspection denied")
        return original_stat(self, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", failing_stat)
    assert kill_switch_active(stop_file) is True
    assert "kill switch" in check(tmp_path)


def test_kill_switch_is_checked_before_every_other_guard(tmp_path):
    (tmp_path / "STOP").write_text("stop", encoding="utf-8")
    reason = check(tmp_path, stamp=NOW - timedelta(days=3), bid=float("nan"))
    assert "kill switch" in reason


def test_bar_exactly_at_age_limit_is_allowed(tmp_path):
    assert check(tmp_path, stamp=NOW - timedelta(minutes=90)) is None


def test_stale_bar_blocks_orders(tmp_path):
    assert "stale" in check(tmp_path, stamp=NOW - timedelta(minutes=91))


def test_weekend_old_bar_blocks_orders(tmp_path):
    assert "stale" in check(tmp_path, stamp=NOW - timedelta(days=2, hours=3))


def test_naive_bar_timestamp_blocks_orders(tmp_path):
    assert "timezone" in check(tmp_path, stamp=datetime(2026, 12, 21, 13, 0))


def test_missing_bar_timestamp_blocks_orders(tmp_path):
    assert "timezone" in check(tmp_path, stamp=None)


def test_future_bar_timestamp_blocks_orders(tmp_path):
    assert "future" in check(tmp_path, stamp=NOW + timedelta(minutes=5))


def test_spread_at_limit_is_allowed(tmp_path):
    assert check(tmp_path, bid=4000.00, ask=4000.50) is None


def test_wide_spread_blocks_orders(tmp_path):
    assert "spread" in check(tmp_path, bid=4000.00, ask=4001.25)


def test_crossed_quote_blocks_orders(tmp_path):
    assert "crossed" in check(tmp_path, bid=4000.20, ask=4000.00)


@pytest.mark.parametrize("bid,ask", [
    (float("nan"), 4000.2), (4000.0, float("inf")), (0, 4000.2),
    (-1.0, 4000.2), (None, 4000.2), (4000.0, None), (True, 4000.2), ("4000", "4000.2"),
])
def test_invalid_quotes_block_orders(tmp_path, bid, ask):
    assert "invalid" in check(tmp_path, bid=bid, ask=ask)


# --- lot cap ----------------------------------------------------------------


def test_lot_cap_reduces_oversized_orders():
    assert apply_lot_cap(0.50, LIMITS, volume_min=0.01, volume_step=0.01) == 0.01


def test_lot_cap_keeps_smaller_orders():
    assert apply_lot_cap(
        0.01, ExecutionGuardLimits(max_lots=0.05),
        volume_min=0.01, volume_step=0.01
    ) == 0.01
    assert apply_lot_cap(
        0.03, ExecutionGuardLimits(max_lots=0.05),
        volume_min=0.01, volume_step=0.01
    ) == 0.03


@pytest.mark.parametrize("lots", [0, -0.01, float("nan"), float("inf"), None, True, "0.01"])
def test_lot_cap_turns_unusable_volume_into_zero(lots):
    assert apply_lot_cap(
        lots, LIMITS, volume_min=0.01, volume_step=0.01
    ) == 0.0


def test_lot_cap_floors_to_broker_volume_step():
    limits = ExecutionGuardLimits(max_lots=0.025)
    assert apply_lot_cap(
        0.50, limits, volume_min=0.01, volume_step=0.01
    ) == 0.02


def test_lot_cap_below_broker_minimum_returns_zero():
    limits = ExecutionGuardLimits(max_lots=0.005)
    assert apply_lot_cap(
        0.03, limits, volume_min=0.01, volume_step=0.01
    ) == 0.0


@pytest.mark.parametrize(
    "volume_min,volume_step",
    [(0, 0.01), (-0.01, 0.01), (0.01, 0), (0.01, float("nan")), (True, 0.01)],
)
def test_lot_cap_rejects_invalid_broker_volume_specs(volume_min, volume_step):
    assert apply_lot_cap(
        0.03, LIMITS, volume_min=volume_min, volume_step=volume_step
    ) == 0.0


# --- wiring -----------------------------------------------------------------


def test_runner_applies_guards_before_the_journaled_submission():
    """run_session is not directly unit-testable, so protect the wiring itself."""
    source = inspect.getsource(exness_auto._main_locked)
    assert "load_execution_guard_limits(" in source
    cap = source.index("apply_lot_cap(")
    guard = source.index("pre_submit_block_reason(")
    has_attempt = source.index("has_submission_attempt(")
    submit = source.index("submit_order_after_journal(")
    assert cap < guard < has_attempt < submit
