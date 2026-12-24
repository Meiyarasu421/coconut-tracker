import json, os, re
from datetime import datetime
from zoneinfo import ZoneInfo
import requests

IST = ZoneInfo("Asia/Kolkata")
URL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
MARKETS = {"Kangayam": r"kang[ae]+yam", "Anthiyur": r"an[dt]h?iyur"}
SOURCE = "Agmarknet via data.gov.in"
COLS = ["date","market","category","variety","min_q","max_q","modal_q","min_p","max_p","modal_p","source","fetched"]
FILE = "site/data.json"

def category(commodity, text):
    if "tender" in commodity.lower(): return "tender"
    t = text.lower()
    if "tender" in t: return "tender"
    if "green" in t: return "green"
    if re.search(r"black|mature", t): return "black"
    return "unspecified"

def fetch():
    key = os.getenv("DATA_GOV_API_KEY")
    if not key: raise RuntimeError("DATA_GOV_API_KEY is not set")
    rows = []
    for commodity in ("Coconut", "Tender Coconut"):
        r = requests.get(URL, timeout=40, params={"api-key": key, "format": "json", "limit": 1000,
            "filters[state.keyword]": "Tamil Nadu", "filters[commodity]": commodity})
        r.raise_for_status()
        for x in r.json()["records"]:
            x = {k.lower(): v for k, v in x.items()}
            if x.get("state") != "Tamil Nadu" or x.get("commodity") != commodity: continue
            market = next((m for m, p in MARKETS.items() if re.search(p, x.get("market", ""), re.I)), None)
            if not market: continue
            try:
                lo, hi, mode = (float(x[k]) for k in ("min_price", "max_price", "modal_price"))
                date = datetime.strptime(x["arrival_date"], "%d/%m/%Y").date().isoformat()
            except (KeyError, ValueError): continue
            if not 0 < lo <= mode <= hi: continue
            variety = f"{x.get('variety','')} {x.get('grade','')}".strip()
            rows.append([date, market, category(commodity, variety), variety, lo, hi, mode,
                         None, None, None, SOURCE, datetime.now(IST).isoformat(timespec="seconds")])
    return rows

def main():
    try: data = json.load(open(FILE, encoding="utf-8"))
    except FileNotFoundError: data = {"rows": [], "log": None}
    saved = {tuple(r[k] for k in COLS[:4]): r for r in data["rows"]}
    now = datetime.now(IST).isoformat(timespec="seconds")
    status, msg, added = "ok", "", 0
    try:
        for row in fetch():
            key = tuple(row[:4])
            added += key not in saved
            saved[key] = dict(zip(COLS, row))
        if not added: status = "no_new"
    except Exception as e:
        status = "error"
        # the request URL holds the API key, so never store it
        msg = str(e) if isinstance(e, RuntimeError) else type(e).__name__
    data = {"rows": sorted(saved.values(), key=lambda r: r["date"], reverse=True),
            "log": {"time": now, "status": status, "added": added, "message": msg}}
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(status, added, msg)

main()
