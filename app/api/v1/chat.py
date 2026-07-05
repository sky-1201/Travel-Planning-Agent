"""SSE chat 接口：多轮对话，流式返回。

事件类型（对齐 API接口文档.md 第四节）：
- progress：步骤切换
- itinerary：行程生成
- token：LLM 流式输出（Explainer 逐 token）
- done：流结束
"""

import json

from fastapi import APIRouter
from langchain_core.messages import HumanMessage
from sse_starlette.sse import EventSourceResponse

from app.agents.explainer import explain_itinerary_stream, explain_no_solution_stream
from app.agents.graph import build_graph
from app.core.logging import get_logger
from app.core.rate_limiter import RateLimiter
from app.schemas.chat import ChatRequest

router = APIRouter()
logger = get_logger("chat")

# 图单例（MemorySaver 在图内，跨请求保留会话状态）
_graph = None


def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


def _sse(event: str, data: dict) -> dict:
    return {"event": event, "data": json.dumps(data, ensure_ascii=False, default=str)}


@router.post("/chat")
async def chat(req: ChatRequest):
    async def event_generator():
        # 限流：每用户 30 次/分钟
        limiter = RateLimiter()
        allowed = await limiter.allow(f"chat:{req.user_id}", max_requests=30)
        if not allowed:
            yield _sse("error", {"code": 1004, "message": "请求过于频繁，请稍后再试"})
            yield _sse("done", {"trace_id": ""})
            return

        graph = get_graph()
        session_id = req.session_id or f"{req.user_id}-session"

        yield _sse("progress", {"step": "processing", "message": "正在理解你的需求..."})

        # 跑图（ainvoke 一次性执行；token 级流式在 Explainer 后置）
        input_state: dict = {
            "messages": [HumanMessage(content=req.message)],
            "user_id": req.user_id,
        }
        try:
            state = await graph.ainvoke(
                input_state,
                config={"configurable": {"thread_id": session_id}},
            )
        except Exception as e:
            logger.exception("图执行失败")
            yield _sse("error", {"code": 4003, "message": f"处理失败: {e}"})
            yield _sse("done", {"trace_id": session_id})
            return

        itinerary = state.get("itinerary")
        no_solution = state.get("no_solution_reason")
        reply = state.get("reply")

        if itinerary:
            # 推行程
            yield _sse("itinerary", itinerary.model_dump(mode="json"))
            yield _sse("progress", {"step": "explaining", "message": "正在生成行程说明..."})
            # 流式解释（token 级，含天气 + 住宿 + 攻略 + 预算）
            weather = state.get("weather_info") or []
            accommodations = state.get("accommodations") or []
            requirement = state.get("requirement")
            travelers = (
                (requirement.adults + requirement.children + requirement.seniors)
                if requirement
                else 2
            )
            async for token in explain_itinerary_stream(
                itinerary, weather, accommodations, travelers
            ):
                yield _sse("token", {"content": token})
        elif no_solution:
            async for token in explain_no_solution_stream(no_solution, []):
                yield _sse("token", {"content": token})
        elif reply:
            # Collector 追问 / QA 回答：一次性推送
            yield _sse("token", {"content": reply})

        yield _sse("done", {"trace_id": session_id})

    return EventSourceResponse(event_generator())
