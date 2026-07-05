"""通义千问 LLM 服务（OpenAI 兼容模式）。

封装 langchain-openai 的 ChatOpenAI，提供：
- invoke：同步调用，返回文本
- invoke_structured：结构化输出（Pydantic schema，用于 Router/Collector）
- stream：流式输出，逐 token yield（用于 Explainer + SSE）
"""

from collections.abc import AsyncGenerator

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

import os

from app.core.config import get_settings
from app.core.exceptions import LLMError
from app.core.logging import get_logger

# LangSmith tracing：有 key 启用，无 key 禁用（避免 401 噪音）
_settings = get_settings()
if _settings.langsmith_api_key:
    os.environ.setdefault("LANGSMITH_TRACING", "true")
else:
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ.pop("LANGSMITH_API_KEY", None)

logger = get_logger("llm")


def get_chat_model(
    streaming: bool = False,
    temperature: float = 0.7,
    model: str | None = None,
) -> ChatOpenAI:
    """获取 ChatOpenAI 实例（通义千问 OpenAI 兼容）。"""
    settings = get_settings()
    if not settings.llm_configured:
        raise LLMError("LLM API Key 未配置")
    return ChatOpenAI(
        model=model or settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        streaming=streaming,
        temperature=temperature,
    )


class LLMService:
    """LLM 服务封装。每个 Agent 可持有一个实例。"""

    def __init__(
        self,
        streaming: bool = False,
        temperature: float = 0.7,
        model: str | None = None,
    ):
        self.llm: BaseChatModel = get_chat_model(
            streaming=streaming, temperature=temperature, model=model
        )

    async def invoke(self, messages: list[BaseMessage]) -> str:
        """同步调用，返回文本。"""
        try:
            resp = await self.llm.ainvoke(messages)
            return resp.content if isinstance(resp.content, str) else str(resp.content)
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            raise LLMError(details={"error": str(e)}) from e

    async def invoke_structured(self, messages: list[BaseMessage], schema: type[BaseModel]):
        """结构化输出：LLM 返回 Pydantic schema 实例。

        用于 Router（意图识别）、Collector（需求收集）等需要结构化结果的场景。
        """
        try:
            # 用 function_calling（tool calling），通义千问兼容；
            # 不用 json_mode（通义千问要求 messages 含 "json" 词，兼容性差）
            structured = self.llm.with_structured_output(schema, method="function_calling")
            return await structured.ainvoke(messages)
        except Exception as e:
            logger.error(f"LLM 结构化输出失败: {e}")
            raise LLMError(details={"error": str(e)}) from e

    async def stream(self, messages: list[BaseMessage]) -> AsyncGenerator[str, None]:
        """流式输出，逐 token yield。用于 Explainer + SSE token 事件。"""
        try:
            async for chunk in self.llm.astream(messages):
                content = chunk.content
                if isinstance(content, str) and content:
                    yield content
        except Exception as e:
            logger.error(f"LLM 流式输出失败: {e}")
            raise LLMError(details={"error": str(e)}) from e
