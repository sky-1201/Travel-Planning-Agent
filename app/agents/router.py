"""Router Agent：意图识别，分发到对应 Agent。"""

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.state import AgentState
from app.schemas.agent import IntentResult
from app.services.llm_service import LLMService

ROUTER_PROMPT = """你是旅行规划系统的意图识别器。根据用户最新消息判断意图：

- plan：开始或继续规划行程（如"我想去厦门玩4天"）
- reschedule：旅途变更需调整已有行程（触发词：天气/闭馆/改/取消/延误/下雨）
- qa：追问、闲聊、咨询旅游知识（如"鼓浪屿有什么好玩的"）

只输出 intent 和 reason。"""


async def router_agent(state: AgentState) -> AgentState:
    """识别意图，返回 intent。"""
    svc = LLMService(temperature=0)
    messages = state.get("messages", [])
    result = await svc.invoke_structured(
        [SystemMessage(content=ROUTER_PROMPT)] + messages,
        IntentResult,
    )
    return {"intent": result.intent, "current_step": "router"}
