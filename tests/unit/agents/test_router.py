"""Router Agent 测试（mock LLM，不调真实通义千问）。"""

import pytest
from langchain_core.messages import HumanMessage

from app.agents.router import router_agent
from app.schemas.agent import IntentResult


@pytest.mark.asyncio
async def test_router_plan(monkeypatch):
    """识别 plan 意图。"""
    async def fake_invoke_structured(self, messages, schema):
        return IntentResult(intent="plan", reason="用户想规划行程")

    monkeypatch.setattr(
        "app.agents.router.LLMService.invoke_structured", fake_invoke_structured
    )

    state = {"messages": [HumanMessage(content="我想去厦门玩3天")]}
    result = await router_agent(state)
    assert result["intent"] == "plan"


@pytest.mark.asyncio
async def test_router_qa(monkeypatch):
    """识别 qa 意图。"""
    async def fake_invoke_structured(self, messages, schema):
        return IntentResult(intent="qa", reason="用户问旅游问题")

    monkeypatch.setattr(
        "app.agents.router.LLMService.invoke_structured", fake_invoke_structured
    )

    state = {"messages": [HumanMessage(content="鼓浪屿有什么好玩的")]}
    result = await router_agent(state)
    assert result["intent"] == "qa"


@pytest.mark.asyncio
async def test_router_reschedule(monkeypatch):
    """识别 reschedule 意图。"""
    async def fake_invoke_structured(self, messages, schema):
        return IntentResult(intent="reschedule", reason="用户想改行程")

    monkeypatch.setattr(
        "app.agents.router.LLMService.invoke_structured", fake_invoke_structured
    )

    state = {"messages": [HumanMessage(content="明天下雨，改室内景点")]}
    result = await router_agent(state)
    assert result["intent"] == "reschedule"
