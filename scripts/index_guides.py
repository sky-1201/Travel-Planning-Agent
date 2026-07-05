"""攻略索引脚本：读 data/guides/*.md → GuideIndexer 入库 ChromaDB。

用法：python scripts/index_guides.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.rag.indexer import GuideIndexer  # noqa: E402

GUIDES_DIR = Path(__file__).resolve().parent.parent / "data" / "guides"


async def main() -> None:
    setup_logging()
    logger = get_logger("index_guides")
    indexer = GuideIndexer()

    if not GUIDES_DIR.exists():
        logger.error(f"攻略目录不存在: {GUIDES_DIR}")
        return

    files = list(GUIDES_DIR.glob("*.md")) + list(GUIDES_DIR.glob("*.txt"))
    if not files:
        logger.warning(f"无攻略文档（.md/.txt）在 {GUIDES_DIR}，请先放入攻略文档")
        return

    total = 0
    for f in files:
        text = f.read_text(encoding="utf-8")
        count = indexer.index(text, source=f.stem)
        total += count
        logger.info(f"  {f.name}: {count} 片段")
    logger.info(f"完成：共 {total} 片段，集合总数 {indexer.count()}")


if __name__ == "__main__":
    asyncio.run(main())
