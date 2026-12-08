import pytest

from gold_trader.execution.exness_mt5 import ExnessConfig


def _set_required_env(monkeypatch, server="Exness-MT5Trial9"):
    monkeypatch.setenv("EXNESS_MT5_LOGIN", "123456")
    monkeypatch.setenv("EXNESS_MT5_PASSWORD", "demo-password")
    monkeypatch.setenv("EXNESS_MT5_SERVER", server)
    monkeypatch.setenv("EXNESS_MT5_SYMBOL", "XAUUSDm")
    monkeypatch.delenv("EXNESS_ALLOW_LIVE", raising=False)
    monkeypatch.delenv("EXNESS_ENABLE_DEMO_TRADING", raising=False)


def test_demo_execution_is_disabled_by_default(monkeypatch):
    _set_required_env(monkeypatch)
    config = ExnessConfig.from_env()
    assert config.enable_demo_trading is False


def test_live_trading_flag_is_always_rejected(monkeypatch):
    _set_required_env(monkeypatch)
    monkeypatch.setenv("EXNESS_ALLOW_LIVE", "true")
    with pytest.raises(RuntimeError, match="Live trading is not supported"):
        ExnessConfig.from_env()


def test_demo_execution_requires_approved_demo_server(monkeypatch):
    _set_required_env(monkeypatch, server="Exness-MT5Real10")
    monkeypatch.setenv("EXNESS_ENABLE_DEMO_TRADING", "true")
    with pytest.raises(RuntimeError, match="restricted to the approved Exness-MT5Trial9"):
        ExnessConfig.from_env()


def test_demo_execution_can_only_be_opted_in_on_approved_server(monkeypatch):
    _set_required_env(monkeypatch)
    monkeypatch.setenv("EXNESS_ENABLE_DEMO_TRADING", "true")
    config = ExnessConfig.from_env()
    assert config.enable_demo_trading is True
    assert config.server == "Exness-MT5Trial9"
