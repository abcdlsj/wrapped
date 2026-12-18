"""Optional: pull daily WakaTime summaries for the year. Skipped when no token is configured.
Token is read from config wakatime.token_file (or env WAKATIME_TOKEN); never printed or stored.
Resumable: each 7-day chunk is cached in raw/waka/. Usage: python3 etl/wakatime.py"""
import json, os, sys, time, urllib.request
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW, load_config, x

CFG = load_config()
tf = (CFG.get("wakatime") or {}).get("token_file")
T = os.environ.get("WAKATIME_TOKEN") or (open(x(tf)).read().strip() if tf and os.path.exists(x(tf)) else None)
if not T:
    sys.exit("wakatime: no token configured, skipping")
C = os.path.join(RAW, "waka")
os.makedirs(C, exist_ok=True)
KEEP = ("range", "grand_total", "languages", "projects", "editors")


def get(p, tries=6):
    for i in range(tries):
        try:
            r = urllib.request.Request("https://wakatime.com/api/v1/" + p, headers={"Authorization": "Bearer " + T})
            return json.load(urllib.request.urlopen(r, timeout=40))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit(f"wakatime: HTTP {e.code} - the token needs to be an OAuth/personal token, not the plugin api_key")
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(5 * (i + 1))
    sys.exit("wakatime: unreachable, re-run later (finished chunks are cached)")


def cached(name, p):
    f = os.path.join(C, name + ".json")
    if not os.path.exists(f):
        json.dump(get(p)["data"], open(f, "w"))
    return json.load(open(f))


y = CFG["year"]
out = {"stats": cached(f"stats{y}", f"users/current/stats/{y}" if y < date.today().year else "users/current/stats/last_year"),
       "days": []}
d, end = date(y, 1, 1), min(date.today(), date(y, 12, 31))
while d <= end:
    e = min(d + timedelta(days=6), end)
    days = cached(f"s{d}", f"users/current/summaries?start={d}&end={e}&timezone={CFG['timezone']}")
    out["days"] += [{k: v[k] for k in KEEP if k in v} for v in days]
    d = e + timedelta(days=1)
json.dump(out, open(os.path.join(RAW, "wakatime.json"), "w"), ensure_ascii=False)
print(f"  wakatime: {len(out['days'])} days", file=sys.stderr)
