"""外部 API 适配器基类：统一 httpx 异步客户端与 HTTP 错误处理。

业务状态码（如高德 status、和风 code）由各子适配器自行检查，
基类只负责 HTTP 层错误。
"""

import httpx

from app.core.exceptions import AppError
from app.core.logging import get_logger

logger = get_logger("adapters")


class BaseAdapter:
    """HTTP 适配器基类。"""

    def __init__(self, base_url: str, timeout: float = 10.0):
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout)

    async def _get(self, path: str, params: dict, error_cls: type[AppError]) -> dict:
        """发起 GET 请求，返回 JSON。HTTP 错误抛对应业务异常。"""
        try:
            resp = await self._client.get(path, params=params)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as e:
            logger.error(f"{error_cls.__name__}: {path} 请求失败: {e}")
            raise error_cls(details={"path": path, "error": str(e)}) from e

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.close()
