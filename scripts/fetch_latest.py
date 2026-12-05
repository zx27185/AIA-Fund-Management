"""Fetch recent daily prices from Yahoo Finance and write latest.json.
Run by GitHub Actions every weekday morning (Singapore time)."""
import json, time, datetime as dt, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
START = "2026-11-24"  # must overlap the history built into index.html
SYMS = json.loads((ROOT / "scripts" / "symbols.json").read_text())
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 Chrome/124 Safari/537.36"}

def chart(sym):
    p1 = int(dt.datetime.fromisoformat(START).timestamp())
    p2 = int(time.time()) + 86400
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={p1}&period2={p2}&interval=1d&events=div"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        res = json.load(r)["chart"]["result"][0]
    tz = res["meta"].get("gmtoffset", 0)
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]["close"]
    a = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose") or q
    rows, today = [], dt.datetime.utcnow().date()
    for t, c, ac in zip(ts, q, a):
        d = dt.datetime.utcfromtimestamp(t + tz).date()
        if c is None or d >= today and sym != "SGD=X":  # skip today's unfinished bar
            continue
        rows.append([d.isoformat(), round(c, 6), round(ac if ac is not None else c, 6)])
    return rows

old = {}
try:
    old = json.loads((ROOT / "latest.json").read_text())
except Exception:
    pass

out = {"series": {}, "fx": old.get("fx", [])}
ok = fail = 0
for s in SYMS:
    try:
        rows = chart(s)
        if rows:
            out["series"][s] = rows; ok += 1
        else:
            raise ValueError("no rows")
    except Exception as e:
        print("FAILED", s, e); fail += 1
        if s in old.get("series", {}):
            out["series"][s] = old["series"][s]  # keep yesterday's data
    time.sleep(0.4)
try:
    out["fx"] = [[r[0], r[1]] for r in chart("SGD=X")]
except Exception as e:
    print("FAILED SGD=X", e)

sgt = dt.datetime.utcnow() + dt.timedelta(hours=8)
out["asof"] = sgt.strftime("%Y-%m-%d %H:%M SGT")
(ROOT / "latest.json").write_text(json.dumps(out))
print(f"updated {ok}, failed {fail}")
if ok == 0:
    raise SystemExit("Yahoo blocked every request")
