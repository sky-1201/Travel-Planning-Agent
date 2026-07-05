"""Collector Agent 测试（mock LLM）。"""

import pytest
from langchain_core.messages import HumanMessage

from app.agents.collector import collector_agent
from app.schemas.agent import TravelRequirement


@pytest.mark.asyncio
async def test_collector_complete(monkeypatch):
    """需求完整时 complete=True。"""
    async def fake_invoke_structured(self, messages, schema):
        return TravelRequirement(
            destination="厦门",
            start_date="2026-08-01",
            end_date="2026-08-03",
            adults=2,
            budget_yuan=5000,
            style=["人文"],
            complete=True,
            reply="好的，我来为您规划厦门3天行程",
        )

    monkeypatch.setattr(
        "app.agents.collector.LLMService.invoke_structured", fake_invoke_structured
    )

    state = {"messages": [HumanMessage(content="我想8月1日到3日去厦门，2人，预算5000")]}
    result = await collector_agent(state)
    assert result["requirement"].complete is True
    assert result["requirement"].destination == "厦门"
    assert result["requirement"].budget_yuan == 5000


@pytest.mark.asyncio
async def test_collector_incomplete(monkeypatch):
    """需求不完整时 complete=False + 追问。"""
    async def fake_invoke_structured(self, messages, schema):
        return TravelRequirement(
            destination="厦门",
            complete=False,
            missing=["start_date", "end_date", "adults", "budget_yuan"],
            reply="请问您计划哪几天去？几个人？预算多少？",
        )

    monkeypatch.setattr(
        "app.agents.collector.LLMService.invoke_structured", fake_invoke_structured
    )

    state = {"messages": [HumanMessage(content="我想去厦门玩")]}
    result = await collector_agent(state)
    assert result["requirement"].complete is False
    assert "请问" in result["reply"]
