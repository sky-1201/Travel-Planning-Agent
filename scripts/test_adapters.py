"""适配器真实 API 连通性测试。

验证 .env 里的高德/和风 Key 配置正确，能真实调通。
不依赖数据库，只调外部 API。

用法：python scripts/test_adapters.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings  # noqa: E402
from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.tools.adapters.amap import AmapAdapter  # noqa: E402
from app.tools.adapters.qweather import QweatherAdapter  # noqa: E402


async def test_amap(logger):
    settings = get_settings()
    if not settings.amap_configured:
        logger.warning("⚠️  高德 Key 未配置，跳过")
        return
    async with AmapAdapter() as amap:
        logger.info("—— 高德 POI 搜索 ——")
        pois = await amap.search_poi("鼓浪屿", "厦门")
        logger.info(f"  找到 {len(pois)} 个 POI")
        if pois:
            logger.info(f"  示例: {pois[0].get('name')} @ {pois[0].get('location')}")

        logger.info("—— 高德距离矩阵（鼓浪屿→南普陀，驾车）——")
        results = await amap.get_distance_matrix(
            ["118.0672,24.4478"], "118.0894,24.4374", "driving"
        )
        if results:
            r = results[0]
            logger.info(f"  距离 {r['distance_m']}m，耗时 {r['duration_s']}s")

        logger.info("✓ 高德适配器正常")


async def test_qweather(logger):
    settings = get_settings()
    if not settings.qweather_configured:
        logger.warning("⚠️  和风 Key 未配置，跳过")
        return
    async with QweatherAdapter() as qw:
        logger.info("—— 和风城市查询 ——")
        loc_id = await qw.get_location_id("厦门")
        logger.info(f"  厦门 LocationID: {loc_id}")
        if not loc_id:
            logger.error("✗ 未查到厦门 LocationID，检查 Key/Host")
            return

        logger.info("—— 和风 7 天天气 ——")
        daily = await qw.get_weather_7d(loc_id)
        if daily:
            today = daily[0]
            logger.info(
                f"  今天: {today.get('textDay')}，"
                f"{today.get('tempMax')}°/{today.get('tempMin')}°"
            )

        logger.info("—— 和风实时天气 ——")
        now = await qw.get_weather_now(loc_id)
        if now:
            logger.info(f"  实时: {now.get('text')} {now.get('temp')}°")

        logger.info("✓ 和风适配器正常")


async def main():
    setup_logging()
    logger = get_logger("test_adapters")
    logger.info("===== 适配器真实 API 连通性测试 =====")
    await test_amap(logger)
    await test_qweather(logger)
    logger.info("===== 测试结束 =====")


if __name__ == "__main__":
    asyncio.run(main())
