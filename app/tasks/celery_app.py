"""Celery 实例：异步任务 + 定时调度（beat）。

broker/backend 用 Redis。beat 定时触发天气监测。
"""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "travel-planner",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.weather_monitor"],
)

# 定时任务：每小时查天气预警
celery_app.conf.beat_schedule = {
    "weather-monitor-hourly": {
        "task": "app.tasks.weather_monitor.check_weather_alerts",
        "schedule": 3600,  # 每 3600 秒（1 小时）
    },
}
celery_app.conf.timezone = "Asia/Shanghai"
celery_app.conf.task_serializer = "json"
celery_app.conf.result_serializer = "json"
