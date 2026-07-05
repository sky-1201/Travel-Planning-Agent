"""Redis 令牌桶限流。

滑动窗口算法：窗口内最多 max_requests 次。超限返回 False。
"""

import time
from functools import lru_cache

from redis.asyncio import Redis

from app.core.config import get_settings


@lru_cache
def get_redis() -> Redis:
    """全局 Redis 客户端（单例）。"""
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


class RateLimiter:
    """滑动窗口限流器。"""

    def __init__(self, redis: Redis | None = None):
        self.redis = redis or get_redis()

    async def allow(
        self, key: str, max_requests: int, window_seconds: int = 60
    ) -> bool:
        """检查是否允许请求。key 是限流维度（如 user_id）。"""
        now = time.time()
        pipeline = self.redis.pipeline()
        # 清除窗口外的记录
        pipeline.zremrangebyscore(key, 0, now - window_seconds)
        # 添加当前请求
        pipeline.zadd(key, {str(now): now})
        # 计数
        pipeline.zcard(key)
        # 设置 key 过期（避免内存泄漏）
        pipeline.expire(key, window_seconds)
        _, _, count, _ = await pipeline.execute()
        return count <= max_requests
