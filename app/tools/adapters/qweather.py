"""和风天气适配器：城市查询、天气、预警。

文档：https://dev.qweather.com/docs/api/
请求格式：https://{API_HOST}/{endpoint}?location=...&key=...
location 可为 LocationID 或 'lng,lat'。
"""

from app.core.config import get_settings
from app.core.exceptions import QweatherAPIError
from app.core.logging import get_logger
from .base import BaseAdapter

logger = get_logger("qweather")


class QweatherAdapter(BaseAdapter):
    def __init__(self):
        settings = get_settings()
        host = settings.qweather_api_host or "devapi.qweatherapi.com"
        super().__init__(f"https://{host}")
        self.api_key = settings.qweather_api_key

    async def get_location_id(self, city: str) -> str | None:
        """城市名查 LocationID（和风多数接口需要 LocationID 或经纬度）。"""
        data = await self._get(
            "/geo/v2/city/lookup",
            {"location": city, "key": self.api_key},
            QweatherAPIError,
        )
        self._check_code(data)
        locations = data.get("location") or []
        return locations[0]["id"] if locations else None

    async def get_weather_7d(self, location: str) -> list[dict]:
        """7 天天气预报。返回每日天气列表。"""
        data = await self._get(
            "/v7/weather/7d",
            {"location": location, "key": self.api_key},
            QweatherAPIError,
        )
        self._check_code(data)
        return data.get("daily") or []

    async def get_weather_30d(self, location: str) -> list[dict]:
        """30 天天气预报（需付费订阅）。返回每日天气列表。"""
        data = await self._get(
            "/v7/weather/30d",
            {"location": location, "key": self.api_key},
            QweatherAPIError,
        )
        self._check_code(data)
        return data.get("daily") or []

    async def get_weather_now(self, location: str) -> dict:
        """实时天气。"""
        data = await self._get(
            "/v7/weather/now",
            {"location": location, "key": self.api_key},
            QweatherAPIError,
        )
        self._check_code(data)
        return data.get("now") or {}

    async def get_weather_alert(self, location: str) -> list[dict]:
        """天气灾害预警（动态重排的触发源之一）。"""
        data = await self._get(
            "/v7/warning/now",
            {"location": location, "key": self.api_key},
            QweatherAPIError,
        )
        self._check_code(data)
        return data.get("warning") or []

    @staticmethod
    def _check_code(data: dict) -> None:
        # 和风成功 code 为 "200"
        if str(data.get("code", "200")) != "200":
            raise QweatherAPIError(
                message=f"和风业务错误: code={data.get('code')}",
                details={"code": data.get("code")},
            )
