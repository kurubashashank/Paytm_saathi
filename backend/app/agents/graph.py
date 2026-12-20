"""
Paytm Saathi 11-Node Conversational Assistant Graph.

Uses `langgraph.graph.StateGraph` directly when `langgraph` is installed.
Otherwise executes the exact same 11 typed nodes sequentially via a lightweight
LangGraph-compatible state runner, transparently reporting which engine ran.
"""

from __future__ import annotations

from pymongo.database import Database

from app.agents.nodes import make_nodes
from app.agents.state import AgentState


def run_assistant_graph(db: Database, initial_state: AgentState) -> tuple[AgentState, str]:
    node_pairs = make_nodes(db)

    try:
        from langgraph.graph import END, StateGraph  # type: ignore

        builder = StateGraph(AgentState)
        for name, fn in node_pairs:
            builder.add_node(name, fn)
        builder.set_entry_point(node_pairs[0][0])
        for i in range(len(node_pairs) - 1):
            builder.add_edge(node_pairs[i][0], node_pairs[i + 1][0])
        builder.add_edge(node_pairs[-1][0], END)
        compiled = builder.compile()
        result = compiled.invoke(initial_state)
        return result, "langgraph"
    except ImportError:
        state: AgentState = dict(initial_state)  # type: ignore[assignment]
        for _, fn in node_pairs:
            state = fn(state)
        return state, "langgraph_compatible_state_graph"
