"""和风天气适配器单测（respx mock）。"""

import re

import pytest
import respx
from httpx import Response

from app.core.exceptions import QweatherAPIError
from app.tools.adapters.qweather import QweatherAdapter

# test_settings 里 qweather_api_host="test.qweatherapi.com"
GEO_URL = re.compile(r"https://test\.qweatherapi\.com/geo/v2/city/lookup")
WEATHER_7D_URL = re.compile(r"https://test\.qweatherapi\.com/v7/weather/7d")
WARNING_URL = re.compile(r"https://test\.qweatherapi\.com/v7/warning/now")


@pytest.mark.asyncio
async def test_get_location_id(test_settings):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(GEO_URL).mock(
            return_value=Response(
                200,
                json={
                    "code": "200",
                    "location": [{"id": "101230201", "name": "厦门"}],
                },
            )
        )
        async with QweatherAdapter() as qw:
            loc_id = await qw.get_location_id("厦门")
            assert loc_id == "101230201"


@pytest.mark.asyncio
async def test_get_weather_7d(test_settings):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(WEATHER_7D_URL).mock(
            return_value=Response(
                200,
                json={
                    "code": "200",
                    "daily": [
                        {
                            "fxDate": "2026-07-05",
                            "textDay": "小雨",
                            "tempMax": "32",
                            "tempMin": "26",
                        }
                    ],
                },
            )
        )
        async with QweatherAdapter() as qw:
            daily = await qw.get_weather_7d("101230201")
            assert len(daily) == 1
            assert daily[0]["textDay"] == "小雨"


@pytest.mark.asyncio
async def test_get_weather_alert(test_settings):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(WARNING_URL).mock(
            return_value=Response(
                200,
                json={"code": "200", "warning": [{"title": "暴雨橙色预警"}]},
            )
        )
        async with QweatherAdapter() as qw:
            alerts = await qw.get_weather_alert("101230201")
            assert len(alerts) == 1
            assert "暴雨" in alerts[0]["title"]


@pytest.mark.asyncio
async def test_business_error(test_settings):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(GEO_URL).mock(
            return_value=Response(200, json={"code": "401"})
        )
        async with QweatherAdapter() as qw:
            with pytest.raises(QweatherAPIError):
                await qw.get_location_id("厦门")
