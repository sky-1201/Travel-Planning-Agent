"""LangGraph 图组装：Router → Collector → Planner → END。

M3 实现 plan 流程；reschedule 留 M4（暂当 qa 处理）。
Checkpointer 用 MemorySaver（M3），跨轮保留 requirement；M6 换 PostgresSaver。
"""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from app.agents.collector import collector_agent
from app.agents.planner import planner_agent
from app.agents.qa import qa_agent
from app.agents.router import router_agent
from app.agents.state import AgentState


def route_by_intent(state: AgentState) -> str:
    """Router 后的路由：plan → collector，其他 → qa。"""
    if state.get("intent") == "plan":
        return "collector"
    # reschedule 暂当 qa（M4 实现）
    return "qa"


def should_collect_or_plan(state: AgentState) -> str:
    """Collector 后：需求完整 → planner，否则结束（reply 含追问）。"""
    req = state.get("requirement")
    if req and req.complete:
        return "planner"
    return END


def build_graph():
    """构建并编译 LangGraph 图。"""
    graph = StateGraph(AgentState)
    graph.add_node("router", router_agent)
    graph.add_node("collector", collector_agent)
    graph.add_node("planner", planner_agent)
    graph.add_node("qa", qa_agent)

    graph.set_entry_point("router")
    graph.add_conditional_edges(
        "router", route_by_intent, {"collector": "collector", "qa": "qa"}
    )
    graph.add_conditional_edges(
        "collector", should_collect_or_plan, {"planner": "planner", END: END}
    )
    graph.add_edge("planner", END)
    graph.add_edge("qa", END)

    return graph.compile(checkpointer=MemorySaver())
