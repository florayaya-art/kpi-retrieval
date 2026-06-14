"""
KPI retrieval — last 30 days purchase metrics grouped by campaign.

Campaign matching (case-insensitive):
  ED · CA   : name contains \bED\b  + PUR + (CA or Canada) — not EUR
  ED · EUR  : name contains \bED\b  + PUR + (EUR or Europe)
  Aqua · CA : name contains \bAQUA\b + PUR + (CA or Canada) — not EUR
  Aqua · EUR: name contains \bAQUA\b + PUR + (EUR or Europe)
"""

from __future__ import annotations
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / "meta-report" / ".env")

sys.path.insert(0, str(Path(__file__).parent.parent / "meta-report"))

from facebook_business.api import FacebookAdsApi
from facebook_business.adobjects.adaccount import AdAccount

PURCHASE_ACTION_TYPES = {
    "offsite_conversion.fb_pixel_purchase",
    "purchase",
    "omni_purchase",
    "onsite_web_purchase",
}

GROUPS = {
    "ED-CA":    lambda n: re.search(r'\bED\b', n)   and 'PUR' in n and re.search(r'\bCA\b|\bCANADA\b', n) and not re.search(r'\bEUR\b|\bEUROPE\b', n),
    "ED-EUR":   lambda n: re.search(r'\bED\b', n)   and 'PUR' in n and re.search(r'\bEUR\b|\bEUROPE\b', n),
    "Aqua-CA":  lambda n: re.search(r'\bAQUA\b', n) and 'PUR' in n and re.search(r'\bCA\b|\bCANADA\b', n) and not re.search(r'\bEUR\b|\bEUROPE\b', n),
    "Aqua-EUR": lambda n: re.search(r'\bAQUA\b', n) and 'PUR' in n and re.search(r'\bEUR\b|\bEUROPE\b', n),
}


def fetch(progress=None) -> dict:
    def log(msg):
        if progress:
            progress(msg)

    access_token = os.environ.get("META_ACCESS_TOKEN")
    account_id   = os.environ.get("META_AD_ACCOUNT_ID")
    if not access_token or not account_id:
        raise RuntimeError("META_ACCESS_TOKEN or META_AD_ACCOUNT_ID not set in .env")

    FacebookAdsApi.init(access_token=access_token, api_version="v20.0")
    account = AdAccount(account_id)

    today     = date.today()
    yesterday = today - timedelta(days=1)
    since     = (today - timedelta(days=30)).strftime("%Y-%m-%d")
    until     = yesterday.strftime("%Y-%m-%d")
    log(f"Fetching insights {since} → {until}…")

    # Fetch insights for ALL campaigns with spend — no ID pre-filtering needed.
    # Only campaigns that actually spent in this period come back, so it's fast.
    cursor = account.get_insights(
        fields=["campaign_name", "spend", "actions"],
        params={
            "level": "campaign",
            "time_range": {"since": since, "until": until},
        },
    )
    rows = list(cursor)
    log(f"{len(rows)} campaign(s) with spend in the last 30 days")

    totals = {g: {"sales": 0, "spend": 0.0} for g in GROUPS}

    for row in rows:
        name  = (row.get("campaign_name") or "").upper()
        spend = float(row.get("spend") or 0)

        purchases = 0
        for action in (row.get("actions") or []):
            if action.get("action_type") in PURCHASE_ACTION_TYPES:
                try:
                    purchases = int(float(action["value"]))
                except (ValueError, TypeError):
                    pass
                break  # take first match only — Meta reports multiple types for the same event

        for group, matcher in GROUPS.items():
            if matcher(name):
                totals[group]["sales"] += purchases
                totals[group]["spend"] += spend
                break

    result = {}
    for group, data in totals.items():
        cpa = round(data["spend"] / data["sales"], 2) if data["sales"] > 0 else None
        result[group] = {
            "sales": data["sales"],
            "spend": round(data["spend"], 2),
            "cpa":   cpa,
        }
        log(f"{group}: {data['sales']} sales · ${data['spend']:.0f} spend · CPA ${cpa or '—'}")

    return result


if __name__ == "__main__":
    import json
    data = fetch(progress=print)
    print("\n── Result ──")
    print(json.dumps(data, indent=2))
