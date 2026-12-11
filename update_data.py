"""Poll the EPİAŞ Transparency Platform and write data.json for the dashboard.

Runs on GitHub Actions (see update.yml) with secrets EPTR_USER / EPTR_PASS.
Untested against the live API: the first log shows the real column names.
"""
import json, os
from datetime import datetime, timedelta, timezone
from eptr2 import EPTR2

TR = timezone(timedelta(hours=3))
now = datetime.now(TR)
d0 = now.strftime("%Y-%m-%d")
d1 = (now - timedelta(days=1)).strftime("%Y-%m-%d")  # yesterday, so today's early hours are never empty

eptr = EPTR2(username=os.environ["EPTR_USER"], password=os.environ["EPTR_PASS"])


def fetch(key):
    df = eptr.call(key, start_date=d1, end_date=d0)
    print(f"--- {key} {d1}..{d0}: shape={df.shape}")
    print("columns:", list(df.columns))
    print(df.tail(3).to_string())
    return df


def last_row(df, name):
    df = df.dropna(how="all")
    if len(df) == 0:
        raise SystemExit(f"ERROR: {name} returned no rows")
    return df.iloc[-1]


def pick(columns, candidates, name):
    for c in candidates:
        if c in columns:
            return c
    raise SystemExit(f"ERROR: no {name} column found. Columns are: {list(columns)}")


def price_now(df):
    """MCP (PTF) is day-ahead: the table holds the whole day, so pick the current hour's row."""
    if {"date", "hour"} <= set(df.columns):
        m = df[(df["hour"] == now.strftime("%H:00")) & (df["date"].astype(str).str.startswith(d0))]
        if len(m):
            return m.iloc[-1]
    return last_row(df, "mcp")


gen = fetch("rt-gen")
cons = fetch("rt-cons")
ptf = fetch("mcp")

g_last = last_row(gen, "rt-gen")
cands = ["consumption", "rtc", "value"] + [
    c for c in cons.columns if c not in ("date", "hour") and str(cons[c].dtype) != "object"
]
c_col = pick(cons.columns, cands, "consumption")
p_col = pick(ptf.columns, ["price"], "price (TL)")

# Map EPİAŞ column names (left) to the dashboard keys (right); adjust from the printed columns.
KEYMAP = {
    "naturalGas": "gas", "importCoal": "impcoal", "lignite": "lignite",
    "dammedHydro": "hydro", "river": "ror", "wind": "wind", "sun": "solar",
    "geothermal": "geo", "biomass": "bio",
}
missing = [k for k in KEYMAP if k not in gen.columns]
if len(missing) == len(KEYMAP):
    raise SystemExit(f"ERROR: none of the expected generation columns exist. Columns are: {list(gen.columns)}")
if missing:
    print("WARNING: missing generation columns:", missing)

g = {v: float(g_last.get(k, 0) or 0) for k, v in KEYMAP.items()}
total = float(g_last.get("total", sum(g.values())) or sum(g.values()))
g["other"] = max(total - sum(g.values()), 0)

cons_vals = [float(v) for v in cons[c_col].dropna().tolist()]
out = {
    "updated": now.isoformat(timespec="seconds"),
    "demandMW": cons_vals[-1],
    "ptfTL": float(price_now(ptf)[p_col]),
    "gen": g,
    "curve": [round(v / 1000, 1) for v in cons_vals[-24:]],
}
with open("data.json", "w") as f:
    json.dump(out, f)
print("OK, wrote data.json:", out)
