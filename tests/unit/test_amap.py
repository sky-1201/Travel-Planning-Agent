"""高德适配器单测（respx mock，不调真实 API）。"""

import re

import pytest
import respx
from httpx import Response

from app.core.exceptions import AmapAPIError, ParamError
from app.tools.adapters.amap import AmapAdapter

# 用 regex 匹配 path 前缀，忽略 query string（请求会带 ?key=...&keywords=...）
POI_URL = re.compile(r"https://restapi\.amap\.com/v3/place/text")
DISTANCE_URL = re.compile(r"https://restapi\.amap\.com/v3/distance")
WALKING_URL = re.compile(r"https://restapi\.amap\.com/v3/direction/walking")


@pytest.mark.asyncio
async def test_search_poi_success(test_settings):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(POI_URL).mock(
            return_value=Response(
                200,
                json={
                    "status": "1",
                    "pois": [{"name": "鼓浪屿", "location": "118.067,24.448"}],
                },
            )
        )
        async with AmapAdapter() as amap:
            pois = await amap.search_poi("鼓浪屿", "厦门")
            assert len(pois) == 1
            assert pois[0]["name"] == "鼓浪屿"


@pytest.mark.asyncio
async def test_search_poi_business_error(test_settings):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(POI_URL).mock(
            return_value=Response(
                200,
                json={"status": "0", "info": "INVALID_USER_KEY", "infocode": "10001"},
            )
        )
        async with AmapAdapter() as amap:
            with pytest.raises(AmapAPIError):
                await amap.search_poi("鼓浪屿")


@pytest.mark.asyncio
async def test_get_distance_matrix(test_settings):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(DISTANCE_URL).mock(
            return_value=Response(
                200,
                json={
                    "status": "1",
                    "results": [{"distance": "11934", "duration": "2744"}],
                },
            )
        )
        async with AmapAdapter() as amap:
            results = await amap.get_distance_matrix(
                ["118.067,24.448"], "118.089,24.437", "driving"
            )
            assert results[0]["distance_m"] == 11934
            assert results[0]["duration_s"] == 2744


@pytest.mark.asyncio
async def test_get_route_walking(test_settings):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(WALKING_URL).mock(
            return_value=Response(
                200,
                json={
                    "status": "1",
                    "route": {"paths": [{"distance": "1200", "duration": "900"}]},
                },
            )
        )
        async with AmapAdapter() as amap:
            route = await amap.get_route("118.067,24.448", "118.089,24.437", "walking")
            assert route["distance_m"] == 1200
            assert route["duration_s"] == 900
            assert route["mode"] == "walking"


@pytest.mark.asyncio
async def test_invalid_mode_raises(test_settings):
    async with AmapAdapter() as amap:
        with pytest.raises(ParamError):
            await amap.get_route("0,0", "1,1", "flying")
