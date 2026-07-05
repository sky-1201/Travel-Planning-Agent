"""FastAPI 应用入口。

启动：uvicorn app.main:app --reload
文档：http://localhost:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.v1.chat import router as chat_router
from app.api.v1.trips import router as trips_router
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging

logger = get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动初始化、停止清理。"""
    setup_logging()
    settings = get_settings()
    logger.info(f"启动 travel-planner [env={settings.env}]")
    logger.info(
        f"依赖配置: amap={settings.amap_configured}, "
        f"qweather={settings.qweather_configured}, llm={settings.llm_configured}"
    )
    yield
    logger.info("停止 travel-planner")


app = FastAPI(
    title="智能旅行规划一站式平台",
    description="多Agent协作 + OR-Tools 约束求解 + 动态重排",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router, prefix="/api/v1", tags=["health"])
app.include_router(chat_router, prefix="/api/v1", tags=["chat"])
app.include_router(trips_router, prefix="/api/v1", tags=["trips"])


@app.get("/", tags=["root"])
async def root():
    return {"name": "travel-planner", "version": "0.1.0", "docs": "/docs"}
