"""How the nodes connect."""
import time

from langgraph.graph import END, START, StateGraph

from analyse import fan_out, make_analyse_batch, merge_analysis
from brief import make_write_brief
from nodes import (clarify, finalize_request, intake, make_check_request,
                   route_after_check, route_country, unsupported_country)
from search import broaden, finish_search, make_fetch, make_plan_search, route_after_fetch
from state import AgentState


def logged(name, node):
    """Print each step as it starts, so a slow run is not a silent one."""
    def run(state):
        start = time.time()
        print(f"[{name}] started", flush=True)
        result = node(state)
        print(f"[{name}] done in {time.time() - start:.1f}s", flush=True)
        return result

    return run


def build_graph(llm, checkpointer):
    builder = StateGraph(AgentState)
    builder.add_node("intake", logged("intake", intake))
    builder.add_node("check_request", logged("check_request", make_check_request(llm)))
    builder.add_node("clarify", logged("clarify", clarify))
    builder.add_node("finalize_request", logged("finalize_request", finalize_request))

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "check_request")
    builder.add_conditional_edges(
        "check_request", route_after_check, ["clarify", "finalize_request"]
    )
    builder.add_edge("clarify", "check_request")   # re-check using the answers
    builder.add_node("unsupported_country", logged("unsupported_country", unsupported_country))
    builder.add_node("plan_search", logged("plan_search", make_plan_search(llm)))
    builder.add_node("fetch", logged("fetch", make_fetch(llm)))
    builder.add_node("broaden", logged("broaden", broaden))
    builder.add_node("finish_search", logged("finish_search", finish_search))

    builder.add_conditional_edges(
        "finalize_request", route_country, ["plan_search", "unsupported_country"]
    )
    builder.add_node("analyse_batch", logged("analyse_batch", make_analyse_batch(llm)))
    builder.add_node("merge_analysis", logged("merge_analysis", merge_analysis))
    builder.add_edge("unsupported_country", "merge_analysis")
    builder.add_edge("plan_search", "fetch")
    builder.add_conditional_edges("fetch", route_after_fetch, ["broaden", "finish_search"])
    builder.add_edge("broaden", "fetch")
    builder.add_conditional_edges(
        "finish_search", fan_out, ["analyse_batch", "merge_analysis"]
    )
    builder.add_edge("analyse_batch", "merge_analysis")
    builder.add_node("write_brief", logged("write_brief", make_write_brief(llm)))
    builder.add_edge("merge_analysis", "write_brief")
    builder.add_edge("write_brief", END)
    return builder.compile(checkpointer=checkpointer)
