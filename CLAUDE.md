# KPI Retrieval

## What this does
Fetches the last 30 days of purchase campaign data from Meta Ads and groups it by product + market. Used by the Marketing Dashboard to populate the Monthly KPI Report tab.

## How to run (standalone test)
```bash
cd ~/Claude/Kpi\ retrieval
python3 fetch_kpi.py
```
Prints per-group results to the terminal.

## Key file
- `fetch_kpi.py` — the only file; called by `../marketing-dashboard/dashboard.py` via import

## Credentials
Loads from `../meta-report/.env` — no separate `.env` needed here.
Required variables: `META_ACCESS_TOKEN`, `META_AD_ACCOUNT_ID`.

---

## How it works

### 1. Fetch insights
Calls the Meta Ads API at **campaign level** for the last 30 days (yesterday = end date).
Only campaigns that had spend in the period are returned — no pre-filtering by ID needed, so it's fast.

Fields fetched: `campaign_name`, `spend`, `actions`

### 2. Match campaigns to groups
Each campaign name is matched against four regex rules (case-insensitive on uppercased name):

| Group | Rule |
|---|---|
| ED-CA | `\bED\b` + `PUR` in name + (`\bCA\b` or `\bCANADA\b`) — NOT (`\bEUR\b` or `\bEUROPE\b`) |
| ED-EUR | `\bED\b` + `PUR` in name + (`\bEUR\b` or `\bEUROPE\b`) |
| Aqua-CA | `\bAQUA\b` + `PUR` in name + (`\bCA\b` or `\bCANADA\b`) — NOT (`\bEUR\b` or `\bEUROPE\b`) |
| Aqua-EUR | `\bAQUA\b` + `PUR` in name + (`\bEUR\b` or `\bEUROPE\b`) |

Word boundaries (`\b`) prevent false matches (e.g. `CA` inside `AQUA`).
Each campaign matches at most one group (first match wins, then `break`).

### 3. Count purchases (important — no double counting)
Meta returns multiple action types for the same purchase event (e.g. `offsite_conversion.fb_pixel_purchase`, `omni_purchase`). To avoid inflating sales counts, **only the first matching action type is taken** (`break` after the first hit).

Recognized purchase action types:
- `offsite_conversion.fb_pixel_purchase`
- `purchase`
- `omni_purchase`
- `onsite_web_purchase`

### 4. Return value
```python
{
  "ED-CA":    {"sales": int, "spend": float, "cpa": float | None},
  "ED-EUR":   {"sales": int, "spend": float, "cpa": float | None},
  "Aqua-CA":  {"sales": int, "spend": float, "cpa": float | None},
  "Aqua-EUR": {"sales": int, "spend": float, "cpa": float | None},
}
```
`cpa` is `None` if sales = 0 (avoids division by zero).
CPA = total spend ÷ total sales across all matching campaigns in the group (weighted average).

---

## Integration with the dashboard
The dashboard calls `fetch(progress=callback)` in a background thread.
The `progress` callback streams log lines to the job status endpoint so the UI can show loading messages.
