"""How the nodes connect."""
from langgraph.graph import END, START, StateGraph

from nodes import (clarify, finalize_request, intake, make_check_request,
                   route_after_check, route_country, unsupported_country)
from search import broaden, finish_search, make_fetch, make_plan_search, route_after_fetch
from state import AgentState


def build_graph(llm, checkpointer):
    builder = StateGraph(AgentState)
    builder.add_node("intake", intake)
    builder.add_node("check_request", make_check_request(llm))
    builder.add_node("clarify", clarify)
    builder.add_node("finalize_request", finalize_request)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "check_request")
    builder.add_conditional_edges(
        "check_request", route_after_check, ["clarify", "finalize_request"]
    )
    builder.add_edge("clarify", "check_request")   # re-check using the answers
    builder.add_node("unsupported_country", unsupported_country)
    builder.add_node("plan_search", make_plan_search(llm))
    builder.add_node("fetch", make_fetch(llm))
    builder.add_node("broaden", broaden)
    builder.add_node("finish_search", finish_search)

    builder.add_conditional_edges(
        "finalize_request", route_country, ["plan_search", "unsupported_country"]
    )
    builder.add_edge("unsupported_country", END)
    builder.add_edge("plan_search", "fetch")
    builder.add_conditional_edges("fetch", route_after_fetch, ["broaden", "finish_search"])
    builder.add_edge("broaden", "fetch")
    builder.add_edge("finish_search", END)
    return builder.compile(checkpointer=checkpointer)
