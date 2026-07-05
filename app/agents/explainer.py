"""Explainer：把 Itinerary 转可读行程说明（流式）。

作为 chat 接口调用的流式解释函数（非图节点），用 LLMService.stream 逐 token 输出，
chat 接口转 SSE token 事件。
"""

from collections.abc import AsyncGenerator

from langchain_core.messages import HumanMessage, SystemMessage

from app.engine.models import Itinerary
from app.services.llm_service import LLMService

EXPLAINER_PROMPT = """你是旅行规划助手。把结构化行程转成给用户的可读说明：

格式：
1. 简短开头（1 句，体现行程特色）
2. 按天列出：第X天 - 景点1（时间）/ 景点2（时间）...，每景点附一句亮点
3. 结尾一句总结（预算、整体节奏）

要求：语气自然、简洁，不要重复罗列所有时段，用餐时段可省略。控制在 200 字以内。"""


def _format_itinerary(itinerary: Itinerary) -> str:
    """把 Itinerary 转文本给 LLM。"""
    lines = []
    for day in itinerary.days:
        lines.append(f"第{day.day_index}天 {day.date}：")
        for seg in day.segments:
            if seg.type == "attraction":
                lines.append(f"  {seg.start_time}-{seg.end_time} {seg.note}")
    lines.append(f"总花费：{itinerary.total_cost_cents / 100} 元")
    return "\n".join(lines)


async def explain_itinerary_stream(itinerary: Itinerary) -> AsyncGenerator[str, None]:
    """流式生成行程解释，逐 token yield。"""
    svc = LLMService(streaming=True, temperature=0.7)
    itinerary_text = _format_itinerary(itinerary)
    messages = [
        SystemMessage(content=EXPLAINER_PROMPT),
        HumanMessage(content=f"请用中文解释这个行程：\n{itinerary_text}"),
    ]
    async for token in svc.stream(messages):
        yield token


async def explain_no_solution_stream(reason: str, suggestions: list[str]) -> AsyncGenerator[str, None]:
    """无解时流式生成解释。"""
    svc = LLMService(streaming=True, temperature=0.5)
    text = f"无法生成行程，原因：{reason}。建议：{';'.join(suggestions)}"
    messages = [
        SystemMessage(content="你是旅行规划助手，用自然语气向用户解释为何无法规划并给建议，100 字内。"),
        HumanMessage(content=text),
    ]
    async for token in svc.stream(messages):
        yield token
