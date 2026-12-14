# Talent Market Scout Agent

A human-in-the-loop agent built with LangGraph and LangChain. It turns a hiring request
(role, location) into a short market brief: relevant postings, stated pay, requested skills
and a hiring outlook.

## How it works

```mermaid
flowchart TD
    intake --> check_request
    check_request -- unclear --> clarify["clarify (interrupt)"]
    clarify --> check_request
    check_request -- clear --> finalize_request
    finalize_request -- country not covered --> unsupported_country
    finalize_request --> plan_search --> fetch
    fetch -- "fewer than 30, max 2 retries" --> broaden --> fetch
    fetch -- enough --> finish_search
    finish_search -- "batches of 50 (Send)" --> analyse_batch --> merge_analysis
    finish_search -- no postings --> merge_analysis
    unsupported_country --> merge_analysis
    merge_analysis --> write_brief
```

| File | Contents |
|---|---|
| `graph.py` | Nodes, edges and progress logging |
| `state.py` | Typed state |
| `schemas.py` | Pydantic models for every structured LLM reply |
| `nodes.py` | Intake and clarification |
| `search.py`, `tools.py` | Search plan, broadening, Adzuna `@tool`, deduplication |
| `analyse.py`, `salary.py` | Batched skill extraction, counts and pay figures |
| `brief.py` | Brief, confidence tags, JSON and Markdown output |

Code calculates every figure. The LLM judges clarity and relevance, suggests titles,
extracts skills and writes the wording.

## Setup

You need Python, a free [Adzuna key](https://developer.adzuna.com/) and a
[Gemini API key](https://aistudio.google.com/apikey).

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # Windows: copy .env.example .env
```

Fill in `.env`. You can also set `GEMINI_MODEL` (default `gemini-3.8-flash`);
`gemini-3.5-flash-lite` was much faster in testing.

## Run

```bash
python main.py
```

Answer the prompts. If the request is unclear, the agent asks up to 3 questions per round,
for at most 2 rounds. Each brief is saved to `samples/<role-location>/`.

On Python 3.14, LangChain prints a Pydantic V1 warning; runs still complete.

## Confidence thresholds

Judgement calls, not statistical tests. Below "Medium" is "Low".

| Insight | Counted | High | Medium |
|---|---|---|---|
| Demand | relevant postings | 50 | 20 |
| Pay | postings stating pay (High also needs 30% disclosure) | 30 | 10 |
| Skill | postings naming it (High also needs 30% of ads checked) | 20 | 8 |
| Employers | postings from the top employer | 10 | 5 |

**Why these thresholds:** a figure from only a few ads can change a lot when one ad is
added or removed, so small counts are Low. Pay needs 30% disclosure for High, because ads
that state pay may not represent the rest. Skills need 30% of ads for High, because a count
of 20 is weak evidence in a large sample. The cut-offs are judgement calls and have not been
validated statistically.

## Known limitations

- Job boards such as Indeed can appear as employers.
- Adzuna returns only about 500 characters of each description, so skills are undercounted.
- Few ads state pay, so salary bands often rest on very few postings.
- The hiring outlook is an LLM judgement. Candidate supply is not measured.
- Title search can miss unusual titles. Suggested titles vary between runs.
- Seniority filtering uses title words only; "remote" is only a keyword filter.
- The "enough postings" check runs before irrelevant and wrong-level ads are removed.
- Pay thresholds for spotting hourly or monthly figures are rough.
- `MemorySaver` keeps paused runs in memory only, so they are lost when the program stops.
