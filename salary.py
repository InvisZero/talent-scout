"""Salary figures, calculated by code from pay stated in the ads."""
import statistics

import requests

CURRENCY = {
    "at": "EUR", "au": "AUD", "be": "EUR", "br": "BRL", "ca": "CAD", "ch": "CHF",
    "de": "EUR", "es": "EUR", "fr": "EUR", "gb": "GBP", "in": "INR", "it": "EUR",
    "mx": "MXN", "nl": "EUR", "nz": "NZD", "pl": "PLN", "sg": "SGD", "us": "USD",
    "za": "ZAR",
}
# Lowest believable yearly pay. Smaller numbers are probably hourly or monthly.
ANNUAL_FLOOR = {"INR": 100_000, "MXN": 50_000, "ZAR": 40_000, "BRL": 15_000, "PLN": 30_000}
DEFAULT_FLOOR = 12_000
HOURS_PER_YEAR = 2080


def to_annual(amount, currency):
    """Return a yearly figure, or None if the number makes no sense."""
    floor = ANNUAL_FLOOR.get(currency, DEFAULT_FLOOR)
    if not amount or amount <= 0:
        return None
    if amount < floor / 100:            # looks hourly
        amount *= HOURS_PER_YEAR
    elif amount < floor:                # looks monthly
        amount *= 12
    return amount if floor <= amount <= floor * 200 else None


def exchange_rate(source, target):
    try:
        reply = requests.get(
            "https://api.frankfurter.app/latest",
            params={"from": source, "to": target},
            timeout=10,
        )
        return float(reply.json()["rates"][target])
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


def salary_stats(postings, country, wanted_currency):
    """Median and middle 50% of the midpoint of each ad's stated range."""
    local = CURRENCY.get(country, "")
    values, excluded, notes = [], 0, []
    for job in postings:
        if job["salary_is_predicted"]:
            continue                    # Adzuna's estimate, not the employer's figure
        stated = [a for a in (job["salary_min"], job["salary_max"]) if a]
        if not stated:
            continue
        annual = [v for v in (to_annual(a, local) for a in stated) if v]
        if annual:
            values.append(sum(annual) / len(annual))
        else:
            excluded += 1

    currency = local
    if values and wanted_currency and wanted_currency != local:
        rate = exchange_rate(local, wanted_currency)
        if rate:
            values = [v * rate for v in values]
            currency = wanted_currency
            notes.append(f"Converted {local} to {currency} at {rate:.5f}.")
        else:
            notes.append(f"Could not convert to {wanted_currency}; salaries are in {local}.")
    if excluded:
        notes.append(f"Excluded {excluded} ads with implausible salary figures.")

    stats = {
        "currency": currency,
        "period": "year",
        "ads_with_salary": len(values),
        "disclosure_share": round(len(values) / len(postings), 2) if postings else 0,
        "p25": None,
        "median": None,
        "p75": None,
    }
    if values:
        quartiles = (
            statistics.quantiles(values, n=4, method="inclusive")
            if len(values) > 1 else values * 3
        )
        stats.update(zip(("p25", "median", "p75"), (round(q) for q in quartiles)))
    return stats, notes
