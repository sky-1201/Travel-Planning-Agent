"""全局配置：Pydantic Settings 从 .env 读取，类型安全。"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # 环境与日志
    env: str = Field(default="dev", description="运行环境 dev/prod")
    log_level: str = Field(default="INFO")

    # LLM（阿里云百炼 / 通义千问）
    llm_api_key: str = Field(default="")
    llm_model: str = Field(default="qwen-max")
    llm_base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1"
    )
    embedding_model: str = Field(default="text-embedding-v3")

    # 高德开放平台
    amap_api_key: str = Field(default="")

    # 和风天气
    qweather_api_key: str = Field(default="")
    qweather_api_host: str = Field(default="")

    # LangSmith
    langsmith_api_key: str = Field(default="")
    langsmith_tracing: bool = Field(default=False)

    # 基础设施
    postgres_dsn: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/travel"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")
    chroma_url: str = Field(default="http://localhost:8000")

    # 业务默认值
    default_city: str = Field(default="厦门")
    solver_time_limit_seconds: float = Field(default=10.0)
    max_reschedule_iterations: int = Field(default=3)

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_key)

    @property
    def amap_configured(self) -> bool:
        return bool(self.amap_api_key)

    @property
    def qweather_configured(self) -> bool:
        return bool(self.qweather_api_key)


@lru_cache
def get_settings() -> Settings:
    """单例配置，避免重复读取 .env。"""
    return Settings()
