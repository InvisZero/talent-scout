"""One-off test that your Adzuna key works and shows what the data looks like."""
import os

import requests
from dotenv import load_dotenv

load_dotenv()

response = requests.get(
    "https://api.adzuna.com/v1/api/jobs/in/search/1",   # "in" = India
    params={
        "app_id": os.environ["ADZUNA_APP_ID"],
        "app_key": os.environ["ADZUNA_APP_KEY"],
        "what": "data analyst",
        "where": "Bangalore",
        "results_per_page": 20,
    },
    timeout=20,
)
# Not raise_for_status(): its error message would print the URL, including your key.
if not response.ok:
    raise SystemExit(f"Adzuna returned HTTP {response.status_code}. Check your ID and key.")

data = response.json()
jobs = data.get("results", [])
print("Total matching jobs:", data.get("count"))
print("Fetched:", len(jobs))
print("With salary:", sum(1 for j in jobs if j.get("salary_min")))
if jobs:
    first = jobs[0]
    print("Title:", first.get("title"))
    print("Description length:", len(first.get("description", "")))
    print("Description:", first.get("description"))
