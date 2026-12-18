"""Extract raw per-source records for the configured year into raw/*.json.

Read-only against the machine: SQLite DBs are copied into raw/snap/ before reading.
Each source is optional; a missing tool just produces no file.
Usage: python3 etl/extract.py [source ...]   (sources: claude pi codex tools sumi git browser steam shell github)
"""
import glob, json, os, re, sqlite3, subprocess, sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import AGENT_TOOLS, HOME, SHELLS, dump, iso_ts, jsonl, load_config, snap, x, year_bounds

CFG = load_config()
TZ, Y0, Y1 = year_bounds(CFG)
YEAR = CFG["year"]
ME = {e.lower() for e in CFG["git"]["emails"]}
AI = {e.lower() for e in CFG["git"].get("ai_author_emails", [])}
WORK_DOM = tuple("@" + d for d in CFG["work"]["email_domains"])
WORK_HOSTS = set(CFG["work"]["git_hosts"])
AI_TRAILER = re.compile(r"claude|anthropic|codex|openai|copilot|cursor|gemini|devin|aider|\bai\b", re.I)


def in_year(ts):
    return ts is not None and Y0 <= ts < Y1


# ---------- Claude Code ----------
def claude():
    p = x("~/.claude/history.jsonl")
    if not os.path.exists(p):
        return
    rows = []
    for d in jsonl(p):
        ts = (d.get("timestamp") or 0) / 1000
        if in_year(ts):
            rows.append({"ts": ts, "project": d.get("project") or "", "text": d.get("display") or ""})
    dump("claude_prompts", rows)

    sc = x("~/.claude/stats-cache.json")
    if os.path.exists(sc):
        s = json.load(open(sc))
        dump("claude_stats", {k: s.get(k) for k in ("dailyActivity", "dailyModelTokens", "modelUsage", "totalSessions",
                                                    "totalMessages", "longestSession", "hourCounts", "lastComputedDate")})

    seen, rows = set(), []
    for f in glob.glob(x("~/.claude/projects/*/*.jsonl")):
        for d in jsonl(f):
            if d.get("type") != "assistant":
                continue
            m = d.get("message") or {}
            mid, u = m.get("id"), m.get("usage")
            if not u or mid in seen or not d.get("timestamp"):
                continue
            seen.add(mid)
            ts = iso_ts(d["timestamp"])
            if not in_year(ts):
                continue
            tools = [c.get("name") for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"]
            rows.append({"ts": ts, "model": m.get("model"), "cwd": d.get("cwd") or "", "session": d.get("sessionId"),
                         "tok": sum(u.get(k) or 0 for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
                                                            "cache_creation_input_tokens")),
                         "out": u.get("output_tokens") or 0, "tools": tools})
    dump("claude_msgs", rows)


# ---------- Pi ----------
def pi():
    files = glob.glob(x("~/.pi/agent/sessions/*/*.jsonl"))
    if not files:
        return
    rows = []
    for p in files:
        s = {"cwd": "", "start": None, "end": None, "user": 0, "asst": 0, "tok": 0, "cost": 0.0, "models": {}, "prompts": [], "tools": 0}
        for d in jsonl(p):
            t = d.get("type")
            if t == "session":
                s["cwd"] = d.get("cwd") or ""
            ts = d.get("timestamp")
            if isinstance(ts, str):
                ts = iso_ts(ts)
                s["start"] = ts if s["start"] is None else min(s["start"], ts)
                s["end"] = ts if s["end"] is None else max(s["end"], ts)
            if t != "message":
                continue
            m = d["message"]
            if m.get("role") == "user":
                s["user"] += 1
                txt = " ".join(c.get("text", "") for c in m.get("content") or [] if isinstance(c, dict))
                s["prompts"].append({"ts": iso_ts(d["timestamp"]), "text": txt[:500]})
            elif m.get("role") == "assistant":
                s["asst"] += 1
                u = m.get("usage") or {}
                s["tok"] += u.get("totalTokens") or 0
                s["cost"] += (u.get("cost") or {}).get("total") or 0
                k = f'{m.get("provider")}/{m.get("model")}'
                s["models"][k] = s["models"].get(k, 0) + (u.get("totalTokens") or 0)
                s["tools"] += sum(1 for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "toolCall")
        if s["start"] and in_year(s["start"]):
            rows.append(s)
    dump("pi_sessions", rows)


# ---------- Codex ----------
def codex():
    files = glob.glob(x("~/.codex/**/*.jsonl"), recursive=True)
    if not files:
        return
    rows = []
    for p in files:
        meta, prompts = {}, []
        for d in jsonl(p):
            if d.get("type") == "session_meta":
                meta = d.get("payload") or {}
            pl = d.get("payload") or {}
            if pl.get("type") == "user_message" and d.get("timestamp"):
                prompts.append({"ts": iso_ts(d["timestamp"]), "text": str(pl.get("message", ""))[:500]})
        if meta.get("timestamp") and in_year(iso_ts(meta["timestamp"])):
            rows.append({"start": iso_ts(meta["timestamp"]), "cwd": meta.get("cwd", ""), "provider": meta.get("model_provider"),
                         "prompts": prompts})
    dump("codex_sessions", rows)


# ---------- which AI tools are installed, and since when ----------
def tools():
    out = []
    for name, p in AGENT_TOOLS.items():
        p = x(p)
        if not os.path.exists(p):
            continue
        times = []
        for dp, dns, fns in os.walk(p):
            dns[:] = [d for d in dns if d not in ("node_modules", ".git", "objects", "computer", "Cache", "Code Cache")]
            for fn in fns[:200]:
                try:
                    times.append(os.lstat(os.path.join(dp, fn)).st_mtime)
                except OSError:
                    pass
            if len(times) > 5000:
                break
        cands = [t for t in [getattr(os.stat(p), "st_birthtime", 0)] + times if t > 1.4e9]  # ignore bogus 1980s mtimes
        if cands:
            out.append({"name": name, "first": min(cands), "last": max(cands), "files": len(times)})
    dump("agent_tools", out)


# ---------- Sumi (multi-agent workspace) ----------
def sumi():
    p = x("~/.sumi/sumi.db")
    if not os.path.exists(p):
        return
    db = sqlite3.connect(snap(p, "sumi.db"))
    q = lambda s: db.execute(s).fetchall()
    dump("sumi", {
        "agents": q("select m.display_name, a.created_at from agents a join members m on m.id=a.member_id"),
        "msgs": q("select substr(m.created_at,1,10), mb.kind, count(*) from messages m join members mb on mb.id=m.author_member_id "
                  "where m.deleted_at is null and m.kind='text' group by 1,2"),
        "tasks": q("select status, count(*) from tasks group by 1"),
        "artifacts": q("select count(*) from artifacts")[0][0],
        "usage": q("select m.display_name, count(*), sum(input_tokens+cached_input_tokens+cache_write_tokens+output_tokens), "
                   "sum(tool_calls) from agent_turn_usage u join members m on m.id=u.member_id group by 1 order by 3 desc"),
        "spaces": q("select name, created_at from spaces"),
    })


# ---------- Git ----------
def git():
    repos = []
    for root in CFG["git"]["roots"]:
        base = x(root)
        for dp, dns, _ in os.walk(base):
            if ".git" in dns:
                repos.append(dp)
                dns[:] = []
                continue
            if dp[len(base):].count(os.sep) >= CFG["git"].get("max_depth", 5):
                dns[:] = []
            dns[:] = [d for d in dns if d not in ("node_modules", "vendor", ".venv", "venv")]
    gh_meta = gh_repos_by_remote()
    seen, rows, meta = set(), [], []
    for r in sorted(repos):
        url = subprocess.run(["git", "-C", r, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
        m = re.match(r"(?:\w+://)?(?:[^@/]+@)?([^/:]+)[:/](.+?)(?:\.git)?/?$", url)
        host, slug = (m.group(1).lower(), m.group(2)) if m else ("", "")
        try:
            out = subprocess.run(["git", "-C", r, "log", "--all", "--no-merges", f"--since={YEAR}-01-01", f"--until={YEAR + 1}-01-01",
                                  "--format=\x1e%H\x1f%at\x1f%ae\x1f%ce\x1f%s\x1f%(trailers:key=Co-authored-by,valueonly,separator=%x2C)",
                                  "--shortstat"], capture_output=True, text=True, timeout=180).stdout
        except subprocess.TimeoutExpired:
            continue
        mine_here = 0
        for rec in out.split("\x1e")[1:]:
            head, _, stat = rec.partition("\n")
            h, at, ae, ce, subj, co = (head.split("\x1f") + [""] * 6)[:6]
            ae, ce = ae.lower(), ce.lower()
            by_ai_author = ae in AI and ce in ME
            if not (ae in ME or by_ai_author) or h in seen or not in_year(int(at)):
                continue
            seen.add(h)
            mine_here += 1
            ins = int((re.search(r"(\d+) insertion", stat) or [0, 0])[1])
            dele = int((re.search(r"(\d+) deletion", stat) or [0, 0])[1])
            rows.append({"ts": int(at), "repo": r.replace(HOME, "~"), "subj": subj[:200], "ins": ins, "del": dele,
                         "ai": by_ai_author, "ai_coauthor": bool(co and AI_TRAILER.search(co)),
                         "work_email": ae.endswith(WORK_DOM) or ce.endswith(WORK_DOM)})
        if mine_here:
            gm = gh_meta.get(slug.lower()) if host == "github.com" else None
            meta.append({"path": r.replace(HOME, "~"), "name": os.path.basename(r), "host": host, "slug": slug,
                         "work_host": host in WORK_HOSTS, "github": gm})
    # repos whose GitHub metadata we don't have yet (not owned by us): look them up individually
    for m in meta:
        if m["host"] == "github.com" and m["github"] is None and m["slug"]:
            try:
                j = json.loads(subprocess.run(["gh", "repo", "view", m["slug"], "--json", "visibility,isFork,owner,parent"],
                                              capture_output=True, text=True, timeout=30).stdout or "null")
                if j:
                    m["github"] = {"private": j["visibility"] != "PUBLIC", "fork": j["isFork"], "owner": j["owner"]["login"],
                                   "parent": (j.get("parent") or {}).get("nameWithOwner") if j.get("parent") else None}
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
    dump("git_commits", rows)
    dump("repos", meta)


def gh_repos_by_remote():
    """All repos the gh user owns: slug -> {private, fork, owner, parent}."""
    try:
        out = subprocess.run(["gh", "repo", "list", "--limit", "1000", "--json", "nameWithOwner,isPrivate,isFork,parent,owner"],
                             capture_output=True, text=True, timeout=120).stdout
        return {r["nameWithOwner"].lower(): {"private": r["isPrivate"], "fork": r["isFork"], "owner": r["owner"]["login"],
                                             "parent": (r.get("parent") or {}).get("nameWithOwner") if r.get("parent") else None}
                for r in json.loads(out or "[]")}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


# ---------- Browsers ----------
def browser():
    visits, searches, downloads = [], [], []
    for b in CFG["web"]["browsers"]:
        p = x(b["path"])
        if not os.path.exists(p):
            continue
        try:
            db = sqlite3.connect(snap(p, re.sub(r"\W+", "_", b["name"]) + ".db"))
        except OSError as e:  # e.g. macOS privacy protection on Safari-like stores
            print(f"  skip {b['name']}: {e}", file=sys.stderr)
            continue
        if b["kind"] == "chromium":
            E = 11644473600  # Chrome epoch is 1601-01-01
            # keep main-frame navigations that end a redirect chain; drop reloads/subframes
            for t, u, ti, d in db.execute(f"""select v.visit_time/1e6-{E}, u.url, u.title, v.visit_duration/1e6
                    from visits v join urls u on u.id=v.url
                    where (v.transition & 255) not in (3,4,8) and (v.transition & 536870912) != 0"""):
                if in_year(t):
                    visits.append({"ts": t, "url": u, "title": ti or "", "dur": d, "b": b["name"]})
            try:
                for term, t in db.execute(f"""select k.term, min(v.visit_time)/1e6-{E} from keyword_search_terms k
                        join visits v on v.url=k.url_id group by k.term, k.url_id"""):
                    if in_year(t):
                        searches.append({"term": term, "ts": t})
                for t, path, n in db.execute(f"select start_time/1e6-{E}, target_path, total_bytes from downloads"):
                    if in_year(t):
                        downloads.append({"ts": t, "ext": os.path.splitext(path or "")[1].lower(), "bytes": n})
            except sqlite3.Error:
                pass
        else:  # firefox: visit_type 5/6 are redirects, 9 reload
            for t, u, ti in db.execute("""select v.visit_date/1e6, p.url, p.title from moz_historyvisits v
                    join moz_places p on p.id=v.place_id where v.visit_type not in (5,6,9)"""):
                if in_year(t):
                    visits.append({"ts": t, "url": u, "title": ti or "", "dur": 0, "b": b["name"]})
    visits.sort(key=lambda v: v["ts"])
    if visits:
        dump("browser_visits", visits)
        dump("browser_searches", searches)
        dump("browser_downloads", downloads)


# ---------- Steam ----------
def steam():
    base = CFG.get("steam") and x(CFG["steam"])
    if not base:
        return
    names = {}
    for acf in glob.glob(base + "/steamapps/appmanifest_*.acf"):
        t = open(acf, errors="ignore").read()
        a, n = re.search(r'"appid"\s+"(\d+)"', t), re.search(r'"name"\s+"([^"]+)"', t)
        if a and n:
            names[a[1]] = n[1]
    rows = []
    for cfg in glob.glob(base + "/userdata/*/config/localconfig.vdf"):
        t = open(cfg, errors="ignore").read()
        for m in re.finditer(r'\n\t+"(\d+)"\n\t+\{([^{}]*?"Playtime"[^{}]*?)\}', t):
            g = lambda k: int((re.search(rf'"{k}"\s+"(\d+)"', m[2]) or [0, 0])[1])
            rows.append({"appid": m[1], "name": names.get(m[1], ""), "minutes": g("Playtime"), "last": g("LastPlayed")})
    # fill names of games that are not installed any more (Steam store API, public data)
    import urllib.request
    for r in rows:
        if r["name"] or not (in_year(r["last"]) or r["minutes"] > 600):
            continue
        try:
            j = json.load(urllib.request.urlopen(
                f"https://store.steampowered.com/api/appdetails?appids={r['appid']}&filters=basic", timeout=15))
            r["name"] = j[r["appid"]]["data"]["name"] if j[r["appid"]].get("success") else ""
        except Exception:
            pass
    dump("steam", rows)


# ---------- Shell history ----------
def shell():
    rows = []
    for kind in CFG.get("shells", []):
        p = x(SHELLS[kind])
        if not os.path.exists(p):
            continue
        lines = open(p, errors="ignore").read().splitlines()
        if kind == "fish":
            cur = None
            for line in lines:
                if line.startswith("- cmd: "):
                    cur = line[7:]
                elif line.startswith("  when: ") and cur is not None:
                    rows.append({"ts": int(line[8:]), "cmd": cur, "sh": kind})
                    cur = None
        elif kind == "zsh":  # extended history ": 1700000000:0;cmd"
            for line in lines:
                m = re.match(r": (\d+):\d+;(.*)", line)
                if m:
                    rows.append({"ts": int(m[1]), "cmd": m[2], "sh": kind})
        else:  # bash with HISTTIMEFORMAT writes "#1700000000" before each command
            ts = None
            for line in lines:
                if re.fullmatch(r"#\d{9,}", line):
                    ts = int(line[1:])
                elif ts:
                    rows.append({"ts": ts, "cmd": line, "sh": kind})
                    ts = None
    dump("shell", [r for r in rows if in_year(r["ts"])])


# ---------- GitHub ----------
def github():
    q = """query($from: DateTime!, $to: DateTime!) { viewer { login followers { totalCount }
      contributionsCollection(from: $from, to: $to) {
        totalCommitContributions totalPullRequestContributions restrictedContributionsCount totalRepositoriesWithContributedCommits
        contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
        commitContributionsByRepository(maxRepositories: 25) { repository { nameWithOwner isPrivate isFork } contributions { totalCount } } }
      repositories(first: 100, orderBy: {field: CREATED_AT, direction: DESC}, ownerAffiliations: OWNER) {
        nodes { name createdAt isPrivate isFork stargazerCount primaryLanguage { name } parent { nameWithOwner } } } } }"""
    off = datetime.now(TZ).strftime("%z")
    off = off[:3] + ":" + off[3:]
    r = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}", "-f", f"from={YEAR}-01-01T00:00:00{off}",
                        "-f", f"to={YEAR}-12-31T23:59:59{off}"], capture_output=True, text=True)
    if r.returncode == 0:
        dump("github", json.loads(r.stdout))


SOURCES = {"claude": claude, "pi": pi, "codex": codex, "tools": tools, "sumi": sumi, "git": git,
           "browser": browser, "steam": steam, "shell": shell, "github": github}

if __name__ == "__main__":
    only = sys.argv[1:] or list(SOURCES)
    for name in only:
        print(f"· {name}", file=sys.stderr)
        try:
            SOURCES[name]()
        except Exception as e:  # one broken source must not stop the rest
            print(f"  !! {name}: {type(e).__name__}: {e}", file=sys.stderr)
