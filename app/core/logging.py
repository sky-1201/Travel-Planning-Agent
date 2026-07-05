"""结构化日志：Loguru，统一格式，含 trace_id 钩子。"""

import sys

from loguru import logger

from app.core.config import get_settings


def setup_logging() -> None:
    """初始化日志配置，应用启动时调用。"""
    settings = get_settings()
    logger.remove()  # 移除默认 handler

    logger.add(
        sys.stdout,
        level=settings.log_level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        backtrace=True,
        diagnose=settings.env != "prod",  # 生产环境关闭诊断避免泄露
    )

    # 文件日志（按天轮转）
    logger.add(
        "logs/app_{time:YYYY-MM-DD}.log",
        level=settings.log_level,
        rotation="00:00",
        retention="30 days",
        compression="zip",
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
            "{name}:{function}:{line} | {message}"
        ),
    )


def get_logger(name: str = __name__):
    """获取带模块名的 logger。"""
    return logger.bind(module=name)
