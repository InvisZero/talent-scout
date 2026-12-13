"""Step 3: plan the search, fetch postings, and broaden if there are too few."""
from schemas import SearchPlan
from state import AgentState
from tools import dedupe, make_search_tool

MIN_POSTINGS = 30        # fewer than this is too thin for salary and skill figures
TARGET_POSTINGS = 250
MAX_BROADENS = 2


def make_plan_search(llm):
    planner = llm.with_structured_output(SearchPlan).with_retry(stop_after_attempt=3)

    def plan_search(state: AgentState) -> dict:
        check, request = state["check"], state["request"]
        plan = planner.invoke(
            "Plan a job search. Give 3 different job titles employers use for this work.\n"
            "Do not just add words to the role (Junior, Senior, Lead): a title search for "
            "the role already finds those. If a seniority is given, ignore that rule.\n"
            f"Role: {check['role']}\nSeniority: {request['seniority'] or 'any'}"
        )
        # The role itself is always searched first; repeats are removed.
        titles = {}
        for title in [check["role"], *plan.titles]:
            if title.strip():
                titles.setdefault(title.strip().lower(), title.strip())
        titles = list(titles.values())[:4]
        return {
            "plan": {
                "titles": titles,
                "where": check["where"],
                "max_days_old": 30,
                "keywords": "remote" if request["work_mode"] == "remote" else "",
                "target": TARGET_POSTINGS,
            },
            "postings": [],
            "attempt": 0,
        }

    return plan_search


def make_fetch(llm):
    def fetch(state: AgentState) -> dict:
        plan, country = state["plan"], state["check"]["country_code"]
        search_jobs = make_search_tool(country, plan["keywords"])

        # The model decides which calls to make; the tool runs them.
        model = llm.bind_tools([search_jobs], tool_choice="any")
        reply = model.invoke(
            "Call search_jobs once for each title worth searching (at most 4 calls).\n"
            f"Plan: {plan}\nPostings so far: {len(state['postings'])}"
        )
        calls = reply.tool_calls[:4]
        # Make sure every planned title is searched, even if the model skipped one.
        asked = {str(call["args"].get("title", "")).lower() for call in calls}
        calls += [
            {"name": "search_jobs", "args": {"title": title}, "id": f"c{i}", "type": "tool_call"}
            for i, title in enumerate(plan["titles"])
            if title.lower() not in asked
        ]

        postings, notes = list(state["postings"]), list(state["run_notes"])
        for call in calls:
            # Area, dates and depth are fixed in code, so results are consistent.
            args = {**call["args"], "where": plan["where"], "max_days_old": plan["max_days_old"],
                    "pages": 3}
            try:
                result = search_jobs.invoke({**call, "args": args})
            except ValueError:                          # badly formed arguments
                notes.append("Skipped a search call with invalid arguments.")
                continue
            postings += result.artifact["jobs"]
            if result.artifact["error"]:
                notes.append(f"Jobs API problem. {result.content}")

        return {"postings": dedupe(postings), "run_notes": notes}

    return fetch


def broaden(state: AgentState) -> dict:
    """Widen the search using fixed, explainable rules."""
    plan = dict(state["plan"])
    attempt = state["attempt"] + 1
    if attempt == 1:
        plan["max_days_old"] = 90
        change = "included postings up to 90 days old"
    else:
        # Widen one level at a time: city to its state, otherwise to the country.
        region = state["check"].get("state", "")
        city = plan["where"]
        plan["where"] = region if city and region.lower() not in ("", city.lower()) else ""
        plan["max_days_old"] = 180
        plan["keywords"] = ""
        area = plan["where"] or "the whole country"
        change = f"searched {area}, up to 180 days old, without the remote filter"
    note = f"Too few postings ({len(state['postings'])}), so {change}."
    return {"plan": plan, "attempt": attempt, "run_notes": state["run_notes"] + [note]}


def finish_search(state: AgentState) -> dict:
    count = len(state["postings"])
    if count >= MIN_POSTINGS:
        return {}
    note = f"Only {count} postings found after broadening; treat results as directional."
    return {"run_notes": state["run_notes"] + [note]}


def route_after_fetch(state: AgentState) -> str:
    """Routing decision 2: enough postings, or broaden and fetch again."""
    if len(state["postings"]) >= MIN_POSTINGS or state["attempt"] >= MAX_BROADENS:
        return "finish_search"
    return "broaden"
