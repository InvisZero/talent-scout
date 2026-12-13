"""The jobs API, wrapped as a LangChain tool the model can call."""
import os
import time

import requests
from langchain_core.tools import tool

PAGE_SIZE = 50
MAX_PAGES = 3


class JobsAPIError(Exception):
    pass


def _get(url, params, attempts=3):
    """GET with retries for timeouts, rate limits (429) and server errors.

    Error messages never include the URL, because it contains the API key.
    """
    problem = "unknown error"
    for attempt in range(attempts):
        try:
            response = requests.get(url, params=params, timeout=20)
            if response.status_code in (401, 403):
                raise RuntimeError("Adzuna rejected the ID or key. Check your .env file.")
            if response.ok:
                return response.json()
            problem = f"HTTP {response.status_code}"
            if response.status_code != 429 and response.status_code < 500:
                break                                   # retrying will not help
        except requests.RequestException as error:
            problem = type(error).__name__
        except ValueError:
            problem = "reply was not valid JSON"
        if attempt < attempts - 1:
            print(f"   Adzuna problem ({problem}), retrying...", flush=True)
            time.sleep(2 ** (attempt + 1))              # wait 2s, then 4s
    raise JobsAPIError(problem)


def _to_posting(job):
    """Keep only the fields we need; any of them may be missing."""
    return {
        "id": str(job.get("id", "")),
        "title": job.get("title") or "",
        "company": (job.get("company") or {}).get("display_name") or "",
        "location": (job.get("location") or {}).get("display_name") or "",
        "description": job.get("description") or "",
        "created": job.get("created") or "",
        "salary_min": job.get("salary_min"),
        "salary_max": job.get("salary_max"),
        "salary_is_predicted": str(job.get("salary_is_predicted", "0")) == "1",
    }


def make_search_tool(country, keywords=""):
    """Country and keywords are fixed by our code; the model chooses the rest."""

    @tool(response_format="content_and_artifact")
    def search_jobs(title: str, where: str = "", max_days_old: int = 30, pages: int = 2):
        """Search job postings by job title.

        Args:
            title: one job title, e.g. "data analyst"
            where: city or state; empty for the whole country
            max_days_old: only postings newer than this many days
            pages: pages of 50 results to fetch (1-3)
        """
        params = {
            "app_id": os.environ["ADZUNA_APP_ID"],
            "app_key": os.environ["ADZUNA_APP_KEY"],
            "title_only": title,
            "max_days_old": max_days_old,
            "results_per_page": PAGE_SIZE,
        }
        if where:
            params["where"] = where
        if keywords:
            params["what"] = keywords

        jobs, error = [], ""
        for page in range(1, max(1, min(pages, MAX_PAGES)) + 1):
            url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
            print(f"   Adzuna: '{title}' page {page}", flush=True)
            try:
                results = _get(url, params).get("results", [])
            except JobsAPIError as exc:
                error = f" Stopped early: {exc}."
                break                                   # keep what we already have
            jobs += [_to_posting(job) for job in results]
            if len(results) < PAGE_SIZE:
                break
        summary = f"'{title}': {len(jobs)} postings.{error}"
        return summary, {"jobs": jobs, "error": error.strip()}

    return search_jobs


def dedupe(postings):
    """Drop repeats: same ID, or same title, company and location."""
    seen, unique = set(), []
    for job in postings:
        text_key = tuple(
            " ".join(job[field].lower().split()) for field in ("title", "company", "location")
        )
        keys = {text_key}
        if job["id"]:
            keys.add(job["id"])
        if not keys & seen:
            unique.append(job)
        seen |= keys
    return unique
