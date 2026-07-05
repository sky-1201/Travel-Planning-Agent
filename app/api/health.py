"""健康检查接口。"""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.data.db import check_db

router = APIRouter()


@router.get("/health")
async def health():
    """存活探针：进程存活即 OK。"""
    return {"status": "ok"}


@router.get("/ready")
async def ready(settings: Settings = Depends(get_settings)):
    """就绪探针：检查 DB 连通性与外部 API 配置。"""
    db_ok = await check_db()
    deps = {
        "db": "ok" if db_ok else "fail",
        "amap": "ok" if settings.amap_configured else "not_configured",
        "qweather": "ok" if settings.qweather_configured else "not_configured",
        "llm": "ok" if settings.llm_configured else "not_configured",
    }
    return {"status": "ready" if db_ok else "not_ready", "deps": deps}
