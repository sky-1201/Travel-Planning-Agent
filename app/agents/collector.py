"""Collector Agent：多轮对话收集旅行需求，槽位填充。"""

from langchain_core.messages import SystemMessage

from app.agents.state import AgentState
from app.schemas.agent import TravelRequirement
from app.services.llm_service import LLMService

COLLECTOR_PROMPT = """你是旅行规划的需求收集助手。从对话中提取旅行需求，填充字段：
- destination: 目的地
- start_date / end_date: 日期 YYYY-MM-DD
- adults / children / seniors: 人数
- budget_yuan: 预算（元）
- style: 偏好风格（人文/自然/美食/休闲/拍照等）
- pace: 节奏 tight/moderate/relaxed
- must_see: 必去景点名称

规则：
1. 信息齐全（至少有 destination、start_date、end_date、adults、budget_yuan）时 complete=true，reply 写一句确认语
2. 信息不足时 complete=false，missing 列缺失字段，reply 主动追问（一次最多问 1-2 个，语气自然）
3. 用户没说的字段留空，不要编造
4. 增量更新：基于已有需求更新，不重置已填字段"""


async def collector_agent(state: AgentState) -> AgentState:
    """收集需求，返回 requirement + reply。"""
    svc = LLMService(temperature=0.3)
    messages = state.get("messages", [])
    existing = state.get("requirement")
    context = ""
    if existing:
        context = f"\n\n已有需求（在此基础上增量更新，不要重置已填字段）：{existing.model_dump_json()}"

    result = await svc.invoke_structured(
        [SystemMessage(content=COLLECTOR_PROMPT + context)] + messages,
        TravelRequirement,
    )
    return {
        "requirement": result,
        "reply": result.reply,
        "current_step": "collector",
    }
