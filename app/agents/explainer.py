"""Explainer：把 Itinerary 转可读行程说明（流式，含天气 + 住宿 + 攻略 RAG + 预算明细）。"""

from collections.abc import AsyncGenerator

from langchain_core.messages import HumanMessage, SystemMessage

from app.engine.models import Itinerary
from app.services.llm_service import LLMService

EXPLAINER_PROMPT = """你是旅行规划助手。把结构化行程转成给用户的可读说明：

格式：
1. 简短开头（1 句，体现行程特色）
2. 按天列出：第X天（天气：XX temp°）- 景点1（时间）/ 景点2（时间）...，每景点附一句亮点或注意事项（参考攻略参考）
3. 住宿建议：基于候选酒店 + 行程区域，推荐 1-2 家
4. 预算明细：列出门票/交通/住宿/餐饮预估 + 总计，说明哪些是真实哪些是预估
5. 结尾总结（节奏、天气提醒、实用小贴士）

要求：
- 语气自然、简洁，用餐时段可省略
- 融入攻略参考的实用信息（如预约提醒、最佳时间、注意事项）
- 如果某天天气不适合室外，明确提醒
- 控制在 400 字内"""


def _format_itinerary(itinerary: Itinerary) -> str:
    lines = []
    for day in itinerary.days:
        lines.append(f"第{day.day_index}天 {day.date}：")
        for seg in day.segments:
            if seg.type == "attraction":
                lines.append(f"  {seg.start_time}-{seg.end_time} {seg.note}")
    return "\n".join(lines)


def _format_weather(weather: list | None) -> str:
    if not weather:
        return "无天气数据"
    lines = []
    for w in weather:
        flag = "" if w.get("is_outdoor_friendly") else "（不适合室外）"
        lines.append(f"{w['date']} {w['text']} {w['temp_min']}~{w['temp_max']}°{flag}")
    return "\n".join(lines)


def _format_accommodations(accommodations: list | None) -> str:
    if not accommodations:
        return "无住宿候选"
    return "\n".join(f"- {a['name']}（{a.get('address', '')}）" for a in accommodations)


def _format_budget(budget: dict | None) -> str:
    if not budget:
        return "无预算明细"
    return (
        f"门票：{budget['ticket_yuan']} 元（真实）\n"
        f"交通：{budget['transport_yuan']} 元（预估）\n"
        f"住宿：{budget['accommodation_yuan']} 元（预估，{budget.get('note','')}）\n"
        f"餐饮：{budget['meal_yuan']} 元（预估）\n"
        f"总计：约 {budget['total_yuan']} 元"
    )


def _retrieve_guides(itinerary: Itinerary) -> str:
    """检索行程景点的相关攻略片段（RAG）。"""
    try:
        from app.rag.retriever import GuideRetriever

        retriever = GuideRetriever()
        names = [
            seg.note
            for day in itinerary.days
            for seg in day.segments
            if seg.type == "attraction" and seg.note
        ]
        guides = []
        for name in names[:6]:
            chunks = retriever.search_for_attraction(name)
            if chunks:
                guides.append(f"【{name}】{chunks[0][:200]}")
        return "\n".join(guides) if guides else "无攻略"
    except Exception:
        return "无攻略"


async def explain_itinerary_stream(
    itinerary: Itinerary,
    weather: list | None = None,
    accommodations: list | None = None,
    travelers_total: int = 2,
) -> AsyncGenerator[str, None]:
    """流式生成行程解释（含天气 + 住宿 + 攻略 + 预算明细），逐 token yield。"""
    from app.services.budget_service import BudgetService

    svc = LLMService(streaming=True, temperature=0.7)
    itinerary_text = _format_itinerary(itinerary)
    weather_text = _format_weather(weather)
    acc_text = _format_accommodations(accommodations)
    guide_text = _retrieve_guides(itinerary)
    budget = BudgetService().estimate(itinerary, travelers_total)
    budget_text = _format_budget(budget)

    messages = [
        SystemMessage(content=EXPLAINER_PROMPT),
        HumanMessage(content=(
            f"请用中文解释这个行程：\n{itinerary_text}\n\n"
            f"天气：\n{weather_text}\n\n"
            f"住宿候选：\n{acc_text}\n\n"
            f"攻略参考：\n{guide_text}\n\n"
            f"预算明细：\n{budget_text}"
        )),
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
