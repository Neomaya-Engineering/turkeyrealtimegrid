"""Poll the EPİAŞ Transparency Platform and write data.json for the dashboard.

pip install "eptr2[allextras]"
export EPTR_USER="you@example.com" EPTR_PASS="..."
Run every ~5 minutes (cron / systemd timer), then serve data.json beside the page.

NOTE: untested against the live API. Print the DataFrames once and adjust the
column names below to match what EPİAŞ actually returns.
"""
import json, os
from datetime import datetime, timedelta, timezone
from eptr2 import EPTR2

TR = timezone(timedelta(hours=3))
today = datetime.now(TR).strftime("%Y-%m-%d")

eptr = EPTR2(username=os.environ["EPTR_USER"], password=os.environ["EPTR_PASS"])

gen = eptr.call("rt-gen", start_date=today, end_date=today)   # generation by source
cons = eptr.call("rt-cons", start_date=today, end_date=today)  # real-time consumption
ptf = eptr.call("mcp", start_date=today, end_date=today)       # wholesale price (PTF)

print(gen.tail(1).T)   # inspect columns, then map them in KEYMAP
print(cons.tail(1).T)
print(ptf.tail(1).T)

# Map EPİAŞ column names (left) to the dashboard keys (right) -- adjust after inspecting.
KEYMAP = {
    "naturalGas": "gas", "importCoal": "impcoal", "lignite": "lignite",
    "dammedHydro": "hydro", "river": "ror", "wind": "wind", "sun": "solar",
    "geothermal": "geo", "biomass": "bio",
}
last = gen.iloc[-1]
g = {v: float(last.get(k, 0)) for k, v in KEYMAP.items()}
g["other"] = max(float(last.get("total", sum(g.values()))) - sum(g.values()), 0)

out = {
    "updated": datetime.now(TR).isoformat(timespec="seconds"),
    "demandMW": float(cons.iloc[-1]["consumption"]),
    "ptfTL": float(ptf.iloc[-1]["price"]),
    "gen": g,
    "curve": [round(float(v) / 1000, 1) for v in cons["consumption"].tolist()],
}
with open("data.json", "w") as f:
    json.dump(out, f)
