# Talent Market Scout Agent: write-up

## Architecture
A LangGraph `StateGraph`: intake, request check (with a clarify pause), search plan, fetch
(with a broaden loop), parallel batch analysis, then the brief.

The typed state holds the request, the request check, questions and answers, the search plan,
postings, the broaden count, batch results, the analysis, run notes and the final brief.
Batch results use an `operator.add` reducer, so parallel `Send` tasks append to one list.

My main rule: **the model handles judgement, code handles what must be consistent.**
Gemini judges clarity and relevance, suggests titles, extracts skills and writes wording.
Code controls the routing, date window and page depth, and calculates every figure and
confidence tag. I fixed the date window and page depth after the same request returned
96, then 44, postings.

## Human-in-the-loop
If the role or location is ambiguous, `clarify` calls `interrupt()` with up to 3 questions.
`MemorySaver` stores the state under a `thread_id`, and `Command(resume=answers)` continues
the run. The LLM check sits in a separate node because a resumed node runs again from its
start. After 2 rounds the agent proceeds with its best guess and records that.

## Failure modes
- **Skills are badly undercounted.** Adzuna returns about 500 characters per description.
  In one run SQL appeared in only 4 of 42 ads, which surely understates real demand.
- **Pay evidence is thin.** In that run only 3 of 42 ads stated pay, so the salary band
  should not be relied on.
- **The outlook is weakly grounded.** It is a model judgement; candidate supply is not measured.
- **Results vary.** Suggested titles change between runs.
- **Filtering is rough.** Seniority is judged from title words, remote is a keyword, and the
  30-posting check runs before irrelevant ads are removed.
- **Speed depends on the model.** One request check took 91 seconds on `gemini-3.8-flash`
  and about 1 second on `gemini-3.5-flash-lite`.

## What's next
1. Get full job descriptions from a second source, to fix skill counts.
2. Let the user approve or edit the search plan (a second pause).
3. Add a small web UI and a persistent checkpointer.
4. Remember preferences such as currency with a LangGraph Store.
5. Add automated tests and a labelled set of ads to measure extraction accuracy.
