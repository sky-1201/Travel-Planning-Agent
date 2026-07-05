"""厦门景点种子数据入库脚本。

用法：
    python scripts/seed_attractions.py

特性：
- 幂等，可重复执行（按 code upsert）
- 自动重建开放时间与特殊日期子表
"""
import asyncio
import json
import sys
from pathlib import Path

# 加入项目根目录到 sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.data.db import AsyncSessionLocal  # noqa: E402
from app.data.repositories.attraction_repo import AttractionRepository  # noqa: E402

SEED_FILE = (
    Path(__file__).resolve().parent.parent / "data" / "seed" / "xiamen_attractions.json"
)


async def main() -> None:
    setup_logging()
    logger = get_logger("seed")

    if not SEED_FILE.exists():
        logger.error(f"种子文件不存在: {SEED_FILE}")
        sys.exit(1)

    with open(SEED_FILE, encoding="utf-8") as f:
        attractions = json.load(f)

    logger.info(f"从 {SEED_FILE.name} 加载 {len(attractions)} 个景点")

    async with AsyncSessionLocal() as session:
        repo = AttractionRepository(session)
        success = 0
        for data in attractions:
            try:
                await repo.upsert(data)
                await session.commit()  # 每个景点独立提交，单个失败不影响其他
                logger.info(
                    f"✓ {data['code']} {data['name']} "
                    f"({data['category']}, {data['indoor_outdoor']})"
                )
                success += 1
            except Exception as e:
                await session.rollback()
                logger.error(f"✗ {data.get('code', '?')} {data.get('name', '?')}: {e}")
                continue

    logger.info(f"完成：成功 {success}/{len(attractions)}")


if __name__ == "__main__":
    asyncio.run(main())
