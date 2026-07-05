"""pytest 公共 fixtures。"""

import pytest

from app.core.config import Settings


@pytest.fixture
def test_settings():
    """独立测试配置，不读真实 .env。"""
    return Settings(
        _env_file=None,
        env="test",
        amap_api_key="test-amap-key",
        qweather_api_key="test-qw-key",
        qweather_api_host="test.qweatherapi.com",
        llm_api_key="test-llm-key",
        postgres_dsn="postgresql+asyncpg://test:test@localhost/test",
    )


@pytest.fixture(autouse=True)
def patch_settings(monkeypatch, test_settings):
    """所有测试自动注入 test_settings，避免适配器读真实 .env。"""
    monkeypatch.setattr("app.core.config.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.tools.adapters.amap.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.tools.adapters.qweather.get_settings", lambda: test_settings)
