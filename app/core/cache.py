"""Redis 缓存封装。

用于距离矩阵、景点查询等，减少外部 API 调用。
"""

import json
from functools import lru_cache

from redis.asyncio import Redis

from app.core.config import get_settings


@lru_cache
def get_redis() -> Redis:
    """全局 Redis 客户端（单例，与 rate_limiter 共享）。"""
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


class Cache:
    """简单的 get/set Redis 缓存。"""

    def __init__(self, redis: Redis | None = None):
        self.redis = redis or get_redis()

    async def get(self, key: str):
        """取缓存，返回反序列化值；无则 None。"""
        v = await self.redis.get(key)
        if v is None:
            return None
        try:
            return json.loads(v)
        except (json.JSONDecodeError, TypeError):
            return None

    async def set(self, key: str, value, ttl: int = 3600) -> None:
        """写缓存，ttl 秒过期。"""
        await self.redis.set(key, json.dumps(value, default=str), ex=ttl)

    async def delete(self, key: str) -> None:
        await self.redis.delete(key)

    async def exists(self, key: str) -> bool:
        return bool(await self.redis.exists(key))
