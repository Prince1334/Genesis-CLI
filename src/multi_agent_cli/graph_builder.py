from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .agents import (
    RuntimeContext,
    agent10_node,
    agent1_node,
    agent2_node,
    agent3_node,
    agent4_node,
    agent5_node,
    agent6_node,
    agent7_feedback_node,
    agent7_node,
    agent8_node,
    agent9_node,
    route_after_agent3,
    route_after_agent7,
)
from .state import GraphState


def build_graph(ctx: RuntimeContext):
    graph = StateGraph(GraphState)

    graph.add_node("agent1", lambda s: agent1_node(s, ctx))
    graph.add_node("agent2", lambda s: agent2_node(s, ctx))
    graph.add_node("agent3", lambda s: agent3_node(s, ctx))
    graph.add_node("agent4", lambda s: agent4_node(s, ctx))
    graph.add_node("agent5", lambda s: agent5_node(s, ctx))
    graph.add_node("agent6", lambda s: agent6_node(s, ctx))
    graph.add_node("agent7", lambda s: agent7_node(s, ctx))
    graph.add_node("agent9", lambda s: agent9_node(s, ctx))
    graph.add_node("agent10", lambda s: agent10_node(s, ctx))
    graph.add_node("agent7_feedback", lambda s: agent7_feedback_node(s, ctx))
    graph.add_node("agent8", lambda s: agent8_node(s, ctx))

    graph.add_edge(START, "agent1")
    graph.add_edge("agent1", "agent2")
    graph.add_edge("agent2", "agent3")

    graph.add_conditional_edges(
        "agent3",
        route_after_agent3,
        {
            "agent2": "agent2",
            "agent4": "agent4",
        },
    )

    graph.add_edge("agent4", "agent5")
    graph.add_edge("agent5", "agent6")
    graph.add_edge("agent6", "agent7")

    graph.add_conditional_edges(
        "agent7",
        route_after_agent7,
        {
            "agent6": "agent6",
            "agent9": "agent9",
        },
    )

    graph.add_edge("agent9", "agent10")
    graph.add_edge("agent10", "agent7_feedback")
    graph.add_edge("agent7_feedback", "agent8")
    graph.add_edge("agent8", END)

    return graph.compile()
