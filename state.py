"""Shared state: every node reads from this and returns updates to it."""
import operator
from typing import Annotated, Literal, Optional, TypedDict


class HiringRequest(TypedDict):
    role: str
    location: str
    seniority: Optional[str]                              # e.g. "junior", "senior"
    work_mode: Optional[Literal["remote", "onsite", "hybrid"]]
    currency: Optional[str]                               # e.g. "INR", "USD"


class QA(TypedDict):
    question: str
    answer: str


class AgentState(TypedDict, total=False):
    request: HiringRequest      # what the user typed, tidied
    check: dict                 # latest RequestCheck from the LLM (see schemas.py)
    qa: list[QA]                # questions asked and answers given
    clarify_rounds: int         # how many times we have paused
    plan: dict                  # titles, area and date range to search
    postings: list[dict]        # unique job postings found so far
    attempt: int                # how many times the search was broadened
    # Parallel batches append to these lists instead of overwriting each other.
    batch_results: Annotated[list[dict], operator.add]
    batch_errors: Annotated[list[str], operator.add]
    analysis: dict              # demand, salary and skills figures
    brief: dict                 # the final brief (JSON form)
    brief_markdown: str
    brief_folder: str           # where the files were saved
    run_notes: list[str]        # assumptions and events, shown in the final brief
