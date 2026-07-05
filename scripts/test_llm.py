"""验证通义千问 LLM 调通（OpenAI 兼容模式）。

测试三项：简单调用 / 结构化输出 / 流式输出。
用法：python scripts/test_llm.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_core.messages import HumanMessage  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.services.llm_service import LLMService  # noqa: E402


class IntentResult(BaseModel):
    intent: str
    reason: str


async def main() -> None:
    setup_logging()
    logger = get_logger("test_llm")
    svc = LLMService()

    # 1. 简单调用
    logger.info("=== 1. 简单调用 ===")
    resp = await svc.invoke([HumanMessage(content="你好，用一句话介绍厦门")])
    print(resp)

    # 2. 结构化输出（with_structured_output）
    logger.info("=== 2. 结构化输出 ===")
    result = await svc.invoke_structured(
        [HumanMessage(content="用户说'我想 8 月去厦门玩 4 天'。判断意图：plan/reschedule/qa")],
        IntentResult,
    )
    print(f"intent={result.intent}, reason={result.reason}")

    # 3. 流式输出
    logger.info("=== 3. 流式输出（逐 token）===")
    async for token in svc.stream([HumanMessage(content="用一句话介绍鼓浪屿")]):
        print(token, end="", flush=True)
    print()
    logger.info("=== 测试结束 ===")


if __name__ == "__main__":
    asyncio.run(main())
