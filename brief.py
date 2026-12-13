"""Step 5: build the market brief.

Code writes every number and confidence tag. The LLM only writes the wording.
"""
import json
import re
from pathlib import Path

from schemas import BriefText
from state import AgentState

# (minimum ads for High, minimum ads for Medium); anything below is Low.
THRESHOLDS = {"demand": (50, 20), "salary": (30, 10), "skill": (20, 8), "employer": (10, 5)}
MIN_DISCLOSURE_FOR_HIGH = 0.3
MIN_SKILL_SHARE_FOR_HIGH = 0.3


def confidence(kind, ads):
    high, medium = THRESHOLDS[kind]
    return "High" if ads >= high else "Medium" if ads >= medium else "Low"


def skill_confidence(count, checked):
    """High also needs the skill to be in a good share of the ads."""
    level = confidence("skill", count)
    if level == "High" and count / checked < MIN_SKILL_SHARE_FOR_HIGH:
        return "Medium"
    return level


def money(salary):
    if salary["median"] is None:
        return "Not enough salary data"
    return f"{salary['currency']} {salary['p25']:,} to {salary['p75']:,} per year"


def build_insights(analysis):
    demand, salary, skills = analysis["demand"], analysis["salary"], analysis["skills"]
    total = demand["relevant_postings"]
    insights = []

    def add(finding, level, ads):
        insights.append({"finding": finding, "confidence": level, "postings_behind": ads})

    add(f"{total} relevant postings found; {demand['posted_last_7_days']} were posted "
        "in the last 7 days.", confidence("demand", total), total)

    if demand["top_employers"]:
        names = ", ".join(f"{name} ({count})" for name, count in demand["top_employers"])
        ads = sum(count for _, count in demand["top_employers"])
        # Judged by the leading employer: many one-off employers show no pattern.
        add(f"Top employers: {names}.",
            confidence("employer", demand["top_employers"][0][1]), ads)

    ads = salary["ads_with_salary"]
    if ads:
        level = confidence("salary", ads)
        if level == "High" and salary["disclosure_share"] < MIN_DISCLOSURE_FOR_HIGH:
            level = "Medium"
        add(f"Median stated pay is {salary['currency']} {salary['median']:,} per year "
            f"(middle 50%: {money(salary)}). "
            f"{salary['disclosure_share']:.0%} of ads "
            "state pay.", level, ads)
    else:
        add("No ads stated a usable salary.", "Low", 0)

    for name, count in skills["top"][:5]:
        add(f"{name} is named in {count} of {skills['postings_checked']} ads checked.",
            skill_confidence(count, skills["postings_checked"]), count)
    return insights


def to_markdown(brief):
    rec, outlook, notes = brief["recommendations"], brief["outlook"], brief["run_notes"]
    lines = [f"# Talent market brief: {brief['role']}, {brief['location']}", "",
             "## Summary", brief["summary"], "",
             "## Insights", "| Finding | Confidence | Postings |", "|---|---|---|"]
    lines += [f"| {i['finding'].replace('|', '/')} | {i['confidence']} | {i['postings_behind']} |"
              for i in brief["insights"]]
    lines += ["", "## Recommendations",
              f"- **Job title:** {rec['job_title']}",
              f"- **Salary band:** {rec['salary_band']} (confidence: {rec['salary_confidence']})",
              f"- **Lead with these skills:** {', '.join(rec['top_skills']) or 'Not enough data'}",
              "", "## Hiring outlook", f"**{outlook['rating']}**: {outlook['reason']}",
              "", "## Run notes", f"- Postings analysed: {notes['postings_analysed']}"]
    lines += [f"- Asked: {qa['question']} Answer: {qa['answer']}"
              for qa in notes["questions_and_answers"]] or ["- No questions were needed."]
    lines += [f"- {note}" for note in notes["assumptions"]]
    return "\n".join(lines) + "\n"


def save(brief, markdown):
    slug = re.sub(r"[^a-z0-9]+", "-", f"{brief['role']} {brief['location']}".lower()).strip("-")
    folder = Path("samples") / (slug or "brief")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "brief.json").write_text(json.dumps(brief, indent=2), encoding="utf-8")
    (folder / "brief.md").write_text(markdown, encoding="utf-8")
    return str(folder)


def make_write_brief(llm):
    writer = llm.with_structured_output(BriefText).with_retry(stop_after_attempt=3)

    def write_brief(state: AgentState) -> dict:
        analysis, check = state["analysis"], state["check"]
        total = analysis["demand"]["relevant_postings"]
        location = state["request"]["location"]
        notes = list(state["run_notes"])
        # Name the area that was really searched, which may be wider than requested.
        searched = state.get("plan", {}).get("where", check["where"])
        if searched:
            location = searched
        elif check["where"]:
            location = f"{check['country_code'].upper()} (nationwide)"
        if check["where"] and searched.lower() != check["where"].lower():
            notes.append(f"Figures cover {location}, not only {check['where']}.")

        text = BriefText(
            summary=f"Very little evidence was found for {check['role']} in {location}.",
            job_title=check["role"],
            outlook="Hard to fill",
            outlook_reason="No matching ads were found, so treat this as a niche search.",
        )
        if total:
            prompt = (
                "Write the wording of a hiring market brief for a client, using only these "
                "facts. Do not write any numbers.\n"
                "Outlook: Favourable = plenty of talent relative to demand; Competitive = many "
                "employers want the same profile; Hard to fill = scarce talent or high demand. "
                "Talent supply is not measured, so say the outlook is a judgement.\n"
                f"Role: {check['role']}\nSeniority: {state['request']['seniority'] or 'any'}\n"
                f"Location: {location}\nFacts: {json.dumps(analysis)}"
            )
            try:
                reply = writer.invoke(prompt)
                if re.search(r"\d", reply.summary + reply.outlook_reason):
                    reply = writer.invoke(prompt + "\nYour last reply had digits. Remove them.")
                if re.search(r"\d", reply.summary + reply.outlook_reason):
                    raise ValueError("numbers in text")
                text = reply
            except Exception as error:      # the brief must still be produced
                text.summary = f"Figures for {check['role']} in {location} are listed below."
                text.outlook = "Competitive"
                text.outlook_reason = "Default rating: the written assessment was unavailable."
                notes.append(f"Summary and outlook are defaults ({type(error).__name__}).")

        salary = analysis["salary"]
        brief = {
            "role": check["role"],
            "location": location,
            "summary": text.summary,
            "insights": build_insights(analysis),
            "recommendations": {
                "job_title": text.job_title,
                "salary_band": money(salary),
                "salary_confidence": confidence("salary", salary["ads_with_salary"]),
                # A skill seen in only one ad is not worth leading an advert with.
                "top_skills": [n for n, count in analysis["skills"]["top"] if count > 1][:5],
            },
            "outlook": {"rating": text.outlook, "reason": text.outlook_reason},
            "run_notes": {
                "questions_and_answers": state["qa"],
                "postings_analysed": total,
                "assumptions": notes,
            },
        }
        markdown = to_markdown(brief)
        return {"brief": brief, "brief_markdown": markdown,
                "brief_folder": save(brief, markdown), "run_notes": notes}

    return write_brief
