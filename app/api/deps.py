"""FastAPI 依赖注入。"""

from app.core.config import Settings, get_settings


def get_app_settings() -> Settings:
    """注入全局配置。"""
    return get_settings()
