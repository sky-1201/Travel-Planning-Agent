"""验证景点服务：ORM → Pydantic 转换 + DB 查询。"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.data.db import AsyncSessionLocal  # noqa: E402
from app.services.attraction_service import AttractionService  # noqa: E402


async def main() -> None:
    setup_logging()
    logger = get_logger("test_attraction_service")
    async with AsyncSessionLocal() as session:
        svc = AttractionService(session)

        # 列出厦门景点
        attractions = await svc.list_by_city("厦门")
        logger.info(f"查询到 {len(attractions)} 个厦门景点")
        for a in attractions[:3]:
            print(
                f"  {a.id} {a.name} ({a.category}/{a.indoor_outdoor}) "
                f"open_hours={len(a.open_hours)} 时长{a.recommended_duration_min}min"
            )

        # 查鼓浪屿
        gulangyu = await svc.get_by_code("XM-001")
        if gulangyu:
            print(
                f"\n鼓浪屿: 时长{gulangyu.recommended_duration_min}min, "
                f"门票{gulangyu.ticket_price_cents}分, tags={gulangyu.tags}"
            )
            print(f"  周一开放: {gulangyu.open_hours[0]}")


if __name__ == "__main__":
    asyncio.run(main())
