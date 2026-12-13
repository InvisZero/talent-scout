"""Run from the terminal: python main.py"""
import os
import uuid

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from graph import build_graph


def main():
    load_dotenv()
    llm = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"))
    graph = build_graph(llm, MemorySaver())
    # The thread_id is how the checkpointer finds the paused run again.
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    request = {
        "role": input("Role: "),
        "location": input("Location: "),
        "seniority": input("Seniority (optional): "),
        "work_mode": input("Remote / onsite / hybrid (optional): "),
        "currency": input("Currency (optional): "),
    }
    result = graph.invoke({"request": request}, config)

    while "__interrupt__" in result:
        questions = result["__interrupt__"][0].value["questions"]
        answers = [input(f"\n{q}\n> ") for q in questions]
        result = graph.invoke(Command(resume=answers), config)

    check = result["check"]
    print("\nRole:", check["role"])
    print("Country:", check["country_code"], "| Area:", check["where"] or "whole country")
    postings = result["postings"]
    print("\nPostings found:", len(postings))
    print("With stated salary:",
          sum(1 for p in postings if p["salary_min"] and not p["salary_is_predicted"]))
    for p in postings[:5]:
        print(f"  - {p['title']} | {p['company']} | {p['location']}")
    print("Notes:")
    for note in result["run_notes"]:
        print("  -", note)

if __name__ == "__main__":
    main()
