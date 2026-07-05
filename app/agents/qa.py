"""QA Agent：简化版，直接 LLM 回答旅游追问/闲聊。

RAG 检索留 M5，M3 的 QA 就是普通 LLM 对话。
"""

from langchain_core.messages import SystemMessage

from app.agents.state import AgentState
from app.services.llm_service import LLMService

QA_PROMPT = "你是旅行规划助手，友好简洁地回答用户的旅游问题。"


async def qa_agent(state: AgentState) -> AgentState:
    svc = LLMService(temperature=0.7)
    messages = state.get("messages", [])
    reply = await svc.invoke([SystemMessage(content=QA_PROMPT)] + messages)
    return {"reply": reply, "current_step": "qa"}
