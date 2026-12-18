"""Aggregate raw/*.json into out/metrics.internal.json and out/metrics.public.json.

The public file has the same shape, but private/work names are masked and free text is dropped.
Usage: python3 etl/metrics.py
"""
import collections as C
import json, os, re, sys
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HOME, OUT, etld1, load_config, read_json, year_bounds

CFG = load_config()
TZ, Y0, Y1 = year_bounds(CFG)
YEAR = CFG["year"]
CUR = CFG.get("curation", {})
dt = lambda t: datetime.fromtimestamp(t, TZ)
day = lambda t: dt(t).date().isoformat()
TODAY = min(date.today(), date(YEAR, 12, 31))


def streak(days):
    ds = sorted({date.fromisoformat(d) for d in days})
    if not ds:
        return 0, None, None
    best, cur, end = 1, 1, ds[0]
    for a, b in zip(ds, ds[1:]):
        cur = cur + 1 if (b - a).days == 1 else 1
        if cur > best:
            best, end = cur, b
    return best, (end - timedelta(days=best - 1)).isoformat(), end.isoformat()


def hours24(ts):
    c = C.Counter(dt(t).hour for t in ts)
    return [c.get(h, 0) for h in range(24)]


def week_hour(ts):
    g = [[0] * 24 for _ in range(7)]
    for t in ts:
        d = dt(t)
        g[d.weekday()][d.hour] += 1
    return g


# ------------------------------------------------------------------ load
git = read_json("git_commits", [])
repos = read_json("repos", [])
cprompts = read_json("claude_prompts", [])
cstats = read_json("claude_stats")
cmsgs = read_json("claude_msgs", [])
pi = read_json("pi_sessions", [])
codex = read_json("codex_sessions", [])
tools = read_json("agent_tools", [])
sumi = read_json("sumi")
visits = read_json("browser_visits", [])
searches = read_json("browser_searches", [])
steam = read_json("steam", [])
shell = read_json("shell", [])
gh = (read_json("github") or {}).get("data", {}).get("viewer", {})
waka = read_json("wakatime")

# ------------------------------------------------------------------ repos & projects
WORK_HOSTS = set(CFG["work"]["git_hosts"])
by_name = {}
for r in repos:
    mine = [c for c in git if c["repo"] == r["path"]]
    r["work"] = r["work_host"] or (bool(mine) and sum(c["work_email"] for c in mine) / len(mine) >= .5)
    r["fork"] = bool((r.get("github") or {}).get("fork"))
    r["public"] = bool(r.get("github")) and not r["github"]["private"] and not r["work"]
    prev = by_name.get(r["name"])
    by_name[r["name"]] = r if not prev else {**prev, "work": prev["work"] or r["work"], "fork": prev["fork"] and r["fork"],
                                              "public": prev["public"] and r["public"]}
repo_paths = sorted(((r["path"].replace("~", HOME, 1), r["name"]) for r in repos), key=lambda p: -len(p[0]))
# directories in which every repo is a work repo (e.g. ~/Workspace/company) -> unknown paths there are work too
parent_work = C.defaultdict(list)
for r in repos:
    parent_work[os.path.dirname(r["path"].replace("~", HOME, 1))].append(r["work"])
WORK_DIRS = [d for d, w in parent_work.items() if len(w) >= 2 and all(w)]
ALIASES = {os.path.expanduser(k): v for k, v in (CUR.get("project_aliases") or {}).items()}
WORK_NAMES = {n for n, r in by_name.items() if r["work"]}


def project_of(path):
    p = (path or "").rstrip("/")
    for pre, name in ALIASES.items():
        if p.startswith(pre):
            return name
    for rp, name in repo_paths:
        if p == rp or p.startswith(rp + "/"):
            return name
    segs = p.split("/")
    for s in segs:  # worktree dirs like ~/.superset/worktrees/<repo>/<branch>
        if s in by_name:
            return s
    if any(p.startswith(d + "/") for d in WORK_DIRS):
        WORK_NAMES.add(segs[-1])
        return segs[-1]
    if p in (HOME, ""):
        return "(home)"
    if p.startswith(("/tmp", "/private/tmp", "/var/folders")) or "/." in p.replace(HOME, ""):
        return "(临时目录)"
    return segs[-1]


pseudo = lambda n: n.startswith("(")

# ------------------------------------------------------------------ AI coding
M = {"year": YEAR, "user": CFG["name"], "generated_at": datetime.now(TZ).isoformat(timespec="minutes")}

real = [p for p in cprompts if not p["text"].startswith("/")]
slash = C.Counter(p["text"].split()[0] for p in cprompts if p["text"].startswith("/"))
pi_prompts = [q for s in pi for q in s["prompts"]]
cx_prompts = [q for s in codex for q in s.get("prompts", [])]
all_prompts = [{"ts": p["ts"], "text": p["text"], "project": project_of(p["project"])} for p in real] + \
              [{"ts": q["ts"], "text": q["text"], "project": project_of(s["cwd"])} for s in pi for q in s["prompts"]] + \
              [{"ts": q["ts"], "text": q["text"], "project": project_of(s["cwd"])} for s in codex for q in s.get("prompts", [])]
pts = [p["ts"] for p in all_prompts]


def norm_model(m):
    m = m.split("/")[-1].replace("-fast", "").replace("claude-", "")
    m = re.sub(r"-\d{8}$", "", m)
    m = re.sub(r"(\d)\.(\d)", r"\1-\2", m)
    m = re.sub(r"^(opus|sonnet|haiku)-(\d)-(\d)$", lambda g: f"{g[1].title()} {g[2]}.{g[3]}", m)
    return re.sub(r"^(opus|sonnet|haiku)-(\d)$", lambda g: f"{g[1].title()} {g[2]}", m)


model_tok, first_seen = C.Counter(), {}
seen = lambda k, d: first_seen.__setitem__(k, min(first_seen.get(k, d), d))
cutoff = (cstats or {}).get("lastComputedDate") or f"{YEAR - 1}-12-31"
tok_claude = out_claude = 0
if cstats:
    for m, v in (cstats.get("modelUsage") or {}).items():
        t = sum(v.get(k, 0) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens"))
        model_tok[norm_model(m)] += t
        tok_claude += t
        out_claude += v.get("outputTokens", 0)
    for d in cstats.get("dailyModelTokens") or []:
        for m in d["tokensByModel"]:
            seen(norm_model(m), d["date"])
for x in cmsgs:  # transcripts only add what the stats cache hasn't counted yet
    if day(x["ts"]) > cutoff and x["model"] and not x["model"].startswith("<"):
        model_tok[norm_model(x["model"])] += x["tok"]
        tok_claude += x["tok"]
        out_claude += x["out"]
        seen(norm_model(x["model"]), day(x["ts"]))
tok_pi = sum(s["tok"] for s in pi)
for s in pi:
    for m, t in s["models"].items():
        model_tok[norm_model(m)] += t
        seen(norm_model(m), day(s["start"]))
for junk in ("unknown", "main", "<synthetic>", ""):
    model_tok.pop(junk, None)

WORDS = ["可以", "看下", "ok", "直接", "继续", "帮我", "优化", "设计", "还是", "提交", "重新", "commit", "简化", "优雅", "好看", "最佳实践"]
words = C.Counter()
for p in all_prompts:
    t = p["text"].lower()
    for w in WORDS:
        if w in t:
            words[w] += 1
lens = [len(p["text"]) for p in all_prompts] or [0]
proj_prompts = C.Counter(p["project"] for p in all_prompts)
longest = (cstats or {}).get("longestSession")

M["ai"] = {
    "claude_prompts": len(real), "pi_prompts": len(pi_prompts), "codex_prompts": len(cx_prompts),
    "prompts_total": len(all_prompts), "pi_sessions": len(pi), "pi_tool_calls": sum(s["tools"] for s in pi),
    "pi_cost_usd": round(sum(s["cost"] for s in pi), 2),
    "tokens_claude": tok_claude, "tokens_pi": tok_pi, "tokens_total": tok_claude + tok_pi, "tokens_output_claude": out_claude,
    "tokens_since": (cstats or {}).get("dailyActivity", [{}])[0].get("date") if cstats else None,
    "models": [{"name": k, "tokens": v} for k, v in model_tok.most_common(10)],
    "model_first_seen": sorted(([k, v] for k, v in first_seen.items() if k in dict(model_tok.most_common(14))), key=lambda x: x[1]),
    "slash_top": slash.most_common(8), "words": words.most_common(12),
    "prompt_avg_len": round(sum(lens) / len(lens)), "prompt_max_len": max(lens),
    "prompt_hours": hours24(pts), "late_night_prompts": sum(1 for t in pts if dt(t).hour < 5),
    "prompt_busiest_day": C.Counter(day(t) for t in pts).most_common(1)[0] if pts else None,
    "longest_session": {"date": longest["timestamp"][:10], "messages": longest["messageCount"]} if longest else None,
    "projects": [kv for kv in proj_prompts.most_common(20) if not pseudo(kv[0])][:10],
    "eq_santi": round(out_claude / 880_000),  # 《三体》三部曲约 88 万字，按 1 token ≈ 1 字估
}

# how you talk to AI
PAT = {
    "thanks": r"谢谢|感谢|辛苦了|多谢|\bthx\b|\bthanks\b|thank you",
    "please": r"请|麻烦|\bplease\b|\bpls\b",
    "angry": r"不对|不行|错了|还是不|又不|又报错|怎么又|怎么回事|离谱|搞什么|\bwtf\b|垃圾|别瞎|不是让你|我说了|说了多少遍",
    "praise": r"牛|厉害|漂亮|完美|太棒|好看|不错|\bnice\b|\bperfect\b|\bgreat\b|\bawesome\b",
    "why": r"为什么|\bwhy\b",
}
att = {k: sum(1 for p in all_prompts if re.search(v, p["text"], re.I)) for k, v in PAT.items()}
zh = sum(1 for p in all_prompts if re.search(r"[一-鿿]", p["text"]))
M["attitude"] = {**att, "zh_share": round(zh / max(1, len(all_prompts)), 3), "longest_prompt": max(lens),
                 "avg_len": M["ai"]["prompt_avg_len"], "n": len(all_prompts)}

# tools you installed
tl = [t for t in tools if dt(t["first"]).year >= YEAR - 3]
M["tools"] = {"new": sorted(([t["name"], day(t["first"])] for t in tl if dt(t["first"]).year == YEAR), key=lambda x: x[1]),
              "veterans": [t["name"] for t in tl if dt(t["first"]).year < YEAR]}

# Sumi
if sumi:
    mk = C.Counter()
    for d, k, n in sumi["msgs"]:
        mk[k] += n
    since = min((d for d, _, _ in sumi["msgs"]), default=TODAY.isoformat())
    M["sumi"] = {"agents": len({a[0].lower() for a in sumi["agents"]}), "agent_names": sorted({a[0] for a in sumi["agents"]}),
                 "spaces": [s[0] for s in sumi["spaces"]], "agent_msgs": mk["agent"], "human_msgs": mk["human"],
                 "tasks_done": dict(sumi["tasks"]).get("done", 0), "artifacts": sumi["artifacts"], "since": since,
                 "days": (TODAY - date.fromisoformat(since)).days + 1}

# ------------------------------------------------------------------ git
gts = [c["ts"] for c in git]
if git:
    gdays = C.Counter(day(t) for t in gts)
    s_len, s_from, s_to = streak(gdays)
    conv = C.Counter(m.group(1).lower() for c in git if (m := re.match(r"(\w+)(\(.*?\))?!?:", c["subj"])))
    own = C.Counter(c["repo"].rsplit("/", 1)[-1] for c in git if not by_name.get(c["repo"].rsplit("/", 1)[-1], {}).get("fork"))
    fork_c = C.Counter(c["repo"].rsplit("/", 1)[-1] for c in git if by_name.get(c["repo"].rsplit("/", 1)[-1], {}).get("fork"))
    order = lambda c: ((dt(c["ts"]).hour - 5) % 24, dt(c["ts"]).minute)  # a "day" starts at 05:00
    latest, earliest = max(git, key=order), min(git, key=order)
    STOP = set("feat fix docs chore test tests refactor style perf build ci with from that this into when make use more also only "
               "after before when then than have been were will just some each other being them they your add adds added update "
               "updates updated remove removed support improve handle into over under via fixes".split())

    def vocab(cs):
        w = C.Counter()
        for c in cs:
            subj = re.sub(r"^\w+(\(.*?\))?!?:\s*", "", c["subj"].lower())
            w.update(t for t in re.findall(r"[a-z][a-z0-9]{3,}", subj) if t not in STOP)
        return w.most_common(12)

    M["git"] = {
        "commits": len(git), "ai_commits": sum(c["ai"] for c in git), "ai_coauthored": sum(c["ai_coauthor"] for c in git),
        "work_commits": sum(1 for c in git if by_name.get(c["repo"].rsplit("/", 1)[-1], {}).get("work")),
        "fork_commits": sum(fork_c.values()), "fork_repos": len(fork_c),
        "active_days": len(gdays), "streak": {"days": s_len, "from": s_from, "to": s_to},
        "busiest_day": gdays.most_common(1)[0], "repos": len(own) + len(fork_c),
        "top_repos": own.most_common(8), "months": [sum(1 for t in gts if dt(t).month == m) for m in range(1, 13)],
        "hours": hours24(gts), "week_hour": week_hour(gts), "conv": conv.most_common(8),
        "late_commits": sum(1 for t in gts if dt(t).hour < 5),
        "latest_commit": {"time": dt(latest["ts"]).strftime("%m-%d %H:%M"), "subj": latest["subj"], "repo": latest["repo"].rsplit("/", 1)[-1]},
        "earliest_commit": {"time": dt(earliest["ts"]).strftime("%m-%d %H:%M"), "subj": earliest["subj"], "repo": earliest["repo"].rsplit("/", 1)[-1]},
        "weekend_share": round(sum(1 for t in gts if dt(t).weekday() >= 5) / len(gts), 3),
        "ins": sum(c["ins"] for c in git), "del": sum(c["del"] for c in git),
        "words": vocab(git),
        "words_public": vocab([c for c in git if by_name.get(c["repo"].rsplit("/", 1)[-1], {}).get("public")]),
    }

if gh:
    cc = gh["contributionsCollection"]
    nodes = gh["repositories"]["nodes"]
    new = [r for r in nodes if r["createdAt"][:4] == str(YEAR) and not r["isFork"]]
    forks_new = [r for r in nodes if r["createdAt"][:4] == str(YEAR) and r["isFork"]]
    M["github"] = {
        "login": gh["login"], "contributions": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
        "followers": gh["followers"]["totalCount"],
        "new_repos": len(new), "new_forks": len(forks_new),
        "new_repo_names": [r["name"] for r in new], "public_new": [r["name"] for r in new if not r["isPrivate"]],
        "stars": sum(r["stargazerCount"] for r in nodes if not r["isFork"]),
        "languages": C.Counter((r["primaryLanguage"] or {}).get("name") for r in new if r["primaryLanguage"]).most_common(6),
    }
    for r in nodes:  # GitHub knows visibility better than local remotes
        if r["name"] in by_name and not by_name[r["name"]]["work"]:
            by_name[r["name"]]["public"] = not r["isPrivate"]
            by_name[r["name"]]["fork"] = r["isFork"]
    # graveyard: repos created this year and how long you kept committing to them
    life = []
    for r in new:
        ts = [c["ts"] for c in git if c["repo"].rsplit("/", 1)[-1] == r["name"]]
        if ts:
            life.append({"name": r["name"], "days": round((max(ts) - min(ts)) / 86400, 1), "commits": len(ts),
                         "created": r["createdAt"][:10], "public": not r["isPrivate"]})
    if len(new) >= 3 and len(life) >= 3:
        M["graveyard"] = {
            "new": len(new), "with_commits": len(life),
            "short": sum(1 for x in life if x["days"] <= 7), "one_commit": sum(1 for x in life if x["commits"] == 1),
            "no_local_commits": len(new) - len(life),
            "longest": sorted(life, key=lambda x: -x["days"])[:3], "shortest": sorted(life, key=lambda x: (x["days"], x["commits"]))[:5],
            "per_month": [sum(1 for r in new if int(r["createdAt"][5:7]) == m) for m in range(1, 13)],
        }

# ------------------------------------------------------------------ browser
WORK_WEB = set(CFG["work"]["web_domains"]) | set(CUR.get("hidden_domains", []))
OWN = set(CFG["web"].get("own_sites", []))
SITE_CAT = {
    "bilibili.com": "视频", "youtube.com": "视频", "netflix.com": "视频", "twitch.tv": "视频", "douyin.com": "视频", "iqiyi.com": "视频",
    "github.com": "开发", "gitlab.com": "开发", "stackoverflow.com": "开发", "npmjs.com": "开发", "pypi.org": "开发", "vercel.com": "开发",
    "cloudflare.com": "开发", "tailscale.com": "开发", "docker.com": "开发", "go.dev": "开发", "rust-lang.org": "开发", "mozilla.org": "开发",
    "claude.ai": "AI", "anthropic.com": "AI", "openai.com": "AI", "chatgpt.com": "AI", "deepseek.com": "AI", "openrouter.ai": "AI",
    "huggingface.co": "AI", "perplexity.ai": "AI", "kimi.com": "AI", "moonshot.cn": "AI", "doubao.com": "AI", "stepfun.com": "AI",
    "linux.do": "社区", "v2ex.com": "社区", "x.com": "社区", "twitter.com": "社区", "reddit.com": "社区", "zhihu.com": "社区",
    "news.ycombinator.com": "社区", "ycombinator.com": "社区", "weibo.com": "社区", "xiaohongshu.com": "社区", "douban.com": "社区",
    "itch.io": "游戏", "steampowered.com": "游戏", "steamcommunity.com": "游戏", "epicgames.com": "游戏",
    "taobao.com": "购物", "jd.com": "购物", "amazon.com": "购物", "tmall.com": "购物", "pinduoduo.com": "购物",
    "feishu.cn": "办公", "notion.so": "办公", "slack.com": "办公", "figma.com": "办公", "tapd.cn": "办公",
}
SITE_CAT.update(CUR.get("site_categories", {}))


def cat(d, host):
    if d in WORK_WEB:
        return "工作"
    if d in OWN:
        return "自己的站"
    if host.startswith(("aistudio.google", "gemini.google", "notebooklm.google")):
        return "AI"
    if d == "google.com":
        return "搜索" if host.startswith("www.") else "Google 全家桶"
    if d in ("bing.com", "baidu.com", "duckduckgo.com"):
        return "搜索"
    return SITE_CAT.get(d, "其他")


if visits:
    d_cnt, d_dur, cats, first_site = C.Counter(), C.Counter(), C.Counter(), {}
    last = {}
    for v in visits:
        if last.get(v["url"], -1e9) > v["ts"] - 30:  # same URL within 30s = one visit
            continue
        last[v["url"]] = v["ts"]
        u = urlparse(v["url"])
        host = (u.hostname or "").lower()
        if u.scheme not in ("http", "https") or not host or "accounts.google" in host or "/oauth" in v["url"] or "/login" in u.path:
            continue
        d = etld1(host)
        d_cnt[d] += 1
        d_dur[d] += min(v["dur"] or 0, 1800)
        cats[cat(d, host)] += 1
        k = dt(v["ts"])
        if k.hour >= 5 and d != "(本地)":
            first_site.setdefault(k.date(), d)
    bili = [v for v in visits if "bilibili.com/video/" in v["url"]]
    cts = [v["ts"] for v in visits]
    M["web"] = {
        "range": [day(min(cts)), day(max(cts))], "visits": sum(d_cnt.values()), "sites": len(d_cnt),
        "top_sites": d_cnt.most_common(15), "time_hours": [(k, round(v / 3600, 1)) for k, v in d_dur.most_common(12)],
        "categories": cats.most_common(), "hours": hours24(cts),
        "first_site": C.Counter(first_site.values()).most_common(5), "first_site_days": len(first_site),
        "bili_unique_videos": len({re.search(r"/video/(\w+)", v["url"])[1] for v in bili}),
        "searches": len(searches), "search_top": C.Counter(s["term"].strip().lower() for s in searches if len(s["term"]) < 60).most_common(40),
        "ai_chat_visits": sum(n for d, n in d_cnt.items() if cat(d, "") == "AI"),
    }

# ------------------------------------------------------------------ games
played = [g for g in steam if g["last"] and Y0 <= g["last"] < Y1]
if played:
    played.sort(key=lambda g: -g["minutes"])
    terms = set(CUR.get("game_search_terms", []))
    M["games"] = {"played": len(played), "list": [[g["name"] or g["appid"], round(g["minutes"] / 60, 1), day(g["last"])] for g in played],
                  "top": {"name": played[0]["name"], "hours": round(played[0]["minutes"] / 60)},
                  "search_terms": [[k, v] for k, v in C.Counter(s["term"].strip().lower() for s in searches).most_common() if k in terms]}

# ------------------------------------------------------------------ shell
if shell:
    by_sec = C.Counter(s["ts"] for s in shell)
    sh = [s for s in shell if by_sec[s["ts"]] < 4 and s["cmd"].strip()]  # same-second bursts are scripted, not typed
    M["shell"] = {"commands": len(sh), "top": C.Counter(s["cmd"].split()[0] for s in sh).most_common(12)}

# ------------------------------------------------------------------ wakatime
if waka:
    lang, edit, proj = C.Counter(), C.Counter(), C.Counter()
    for d in waka["days"]:
        for k, ctr in (("languages", lang), ("editors", edit), ("projects", proj)):
            for e in d.get(k, []):
                ctr[e["name"]] += e["total_seconds"]
    daily = [(d["range"]["date"], d["grand_total"]["total_seconds"]) for d in waka["days"]]
    s = waka["stats"]
    M["waka"] = {"hours": round(sum(v for _, v in daily) / 3600), "active_days": sum(1 for _, v in daily if v > 0),
                 "best_day": max(daily, key=lambda x: x[1]), "daily": daily,
                 "languages": [(k, round(v / 3600)) for k, v in lang.most_common(8) if k not in ("Other", "Unknown")],
                 "editors": [(k, round(v / 3600)) for k, v in edit.most_common(6)],
                 "projects": [(k, round(v / 3600)) for k, v in proj.most_common(16) if not re.fullmatch(r"[0-9a-f-]{36}|Unknown Project", k)][:10],
                 **{k: s.get(k) for k in ("ai_additions", "ai_deletions", "human_additions", "human_deletions")}}

# ------------------------------------------------------------------ marathon day
if waka:
    bd, secs = M["waka"]["best_day"]
    src, hours = "wakatime", round(secs / 3600, 1)
elif git:
    spans = C.defaultdict(list)
    for t in gts:
        spans[day(t)].append(t)
    bd = max(spans, key=lambda d: max(spans[d]) - min(spans[d]))
    src, hours = "git", round((max(spans[bd]) - min(spans[bd])) / 3600, 1)
if waka or git:
    gc = [c for c in git if day(c["ts"]) == bd]
    M["marathon"] = {"date": bd, "hours": hours, "source": src, "commits": len(gc),
                     "first": dt(min(c["ts"] for c in gc)).strftime("%H:%M") if gc else None,
                     "last": dt(max(c["ts"] for c in gc)).strftime("%H:%M") if gc else None,
                     "prompts": sum(1 for t in pts if day(t) == bd),
                     "repos": C.Counter(c["repo"].rsplit("/", 1)[-1] for c in gc).most_common(3)}
    if waka:
        M["marathon"]["days_over_16h"] = sum(1 for _, v in M["waka"]["daily"] if v > 16 * 3600)
        M["marathon"]["top_month"] = max(range(1, 13), key=lambda m: sum(v for d, v in M["waka"]["daily"] if int(d[5:7]) == m))
        M["marathon"]["top_month_hours"] = round(sum(v for d, v in M["waka"]["daily"] if int(d[5:7]) == M["marathon"]["top_month"]) / 3600)

# ------------------------------------------------------------------ holidays (China; core days only)
HOL = {
    2025: {"元旦": ["01-01"], "春节": ["01-28", "01-29", "01-30", "01-31"], "清明": ["04-04"], "劳动节": ["05-01", "05-02", "05-03"],
           "端午": ["05-31"], "国庆中秋": [f"10-0{i}" for i in range(1, 9)]},
    2026: {"元旦": ["01-01"], "春节": ["02-16", "02-17", "02-18", "02-19"], "清明": ["04-05"], "劳动节": ["05-01", "05-02", "05-03"],
           "端午": ["06-19"], "中秋": ["09-25"], "国庆": [f"10-0{i}" for i in range(1, 8)]},
    2027: {"元旦": ["01-01"], "春节": ["02-05", "02-06", "02-07", "02-08"], "清明": ["04-05"], "劳动节": ["05-01", "05-02", "05-03"],
           "端午": ["06-09"], "中秋": ["09-15"], "国庆": [f"10-0{i}" for i in range(1, 8)]},
}.get(YEAR) if CFG["timezone"] in ("Asia/Shanghai", "Asia/Chongqing", "Asia/Harbin", "Asia/Urumqi", "PRC") else None
if HOL:
    gd, pd = C.Counter(day(t) for t in gts), C.Counter(day(t) for t in pts)
    rows = []
    for name, ds in HOL.items():
        ds = [f"{YEAR}-{d}" for d in ds if f"{YEAR}-{d}" <= TODAY.isoformat()]
        if ds:
            rows.append({"name": name, "days": len(ds), "commits": sum(gd[d] for d in ds), "prompts": sum(pd[d] for d in ds),
                         "online_days": sum(1 for d in ds if gd[d] or pd[d])})
    if sum(r["commits"] + r["prompts"] for r in rows):
        M["holidays"] = {"rows": rows, "online_days": sum(r["online_days"] for r in rows), "total_days": sum(r["days"] for r in rows)}

# ------------------------------------------------------------------ calendar / overview / monthly
cal = C.Counter()
for t in gts + pts:
    cal[day(t)] += 1
for t in (v["ts"] for v in visits):
    cal[day(t)] += .05
if waka:
    for d, v in M["waka"]["daily"]:
        cal[d] += v / 600
start = date(YEAR, 1, 1)
M["calendar"] = [[(start + timedelta(i)).isoformat(), round(cal.get((start + timedelta(i)).isoformat(), 0), 1)]
                 for i in range((TODAY - start).days + 1)]
act = [d for d, v in M["calendar"] if v >= 1]
months_act = [sum(1 for t in gts + pts if dt(t).month == m) for m in range(1, 13)]
M["overview"] = {"active_days": len(act), "days_so_far": len(M["calendar"]), "longest_streak": streak(act)[0],
                 "months_activity": months_act, "peak_month": months_act.index(max(months_act)) + 1}
new_by_month = C.defaultdict(list)
for r in (gh.get("repositories", {}).get("nodes", []) if gh else []):
    if r["createdAt"][:4] == str(YEAR) and not r["isFork"]:
        new_by_month[int(r["createdAt"][5:7])].append(r["name"])
M["monthly"] = [{"month": m, "commits": sum(1 for t in gts if dt(t).month == m), "prompts": sum(1 for t in pts if dt(t).month == m),
                 "top_repos": C.Counter(c["repo"].rsplit("/", 1)[-1] for c in git if dt(c["ts"]).month == m).most_common(3),
                 "top_prompt_projects": [kv for kv in C.Counter(p["project"] for p in all_prompts if dt(p["ts"]).month == m).most_common(5) if not pseudo(kv[0])][:3],
                 "new_repos": new_by_month[m]} for m in range(1, 13)]

# ------------------------------------------------------------------ which cards have data
has = {
    "cover": True, "numbers": True, "ai": bool(all_prompts or M["ai"]["tokens_total"]), "attitude": len(all_prompts) >= 50,
    "review": len(all_prompts) >= 50 and bool(git),
    "lines": bool(M.get("waka", {}).get("ai_additions")), "models": len(M["ai"]["models"]) >= 2, "tools": len(M["tools"]["new"]) >= 2,
    "sumi": "sumi" in M, "code": bool(git), "night": M.get("git", {}).get("late_commits", 0) >= 10, "projects": bool(git),
    "graveyard": "graveyard" in M, "marathon": "marathon" in M, "holidays": "holidays" in M, "months": True,
    "web": "web" in M, "games": "games" in M, "persona": True, "end": True,
}
M["cards"] = [k for k, v in has.items() if v]
os.makedirs(OUT, exist_ok=True)
json.dump(M, open(os.path.join(OUT, "metrics.internal.json"), "w"), ensure_ascii=False, indent=1)


# ------------------------------------------------------------------ public redaction
def redact(M):
    P = json.loads(json.dumps(M))
    pub_names = set(CUR.get("public_names", [])) | {n for n, r in by_name.items() if r["public"]}
    pub_names -= set(CUR.get("hidden_names", [])) | WORK_NAMES
    alias = {}

    def mask(n):
        if n in pub_names or pseudo(n):
            return n
        if n not in alias:
            kind = "工作项目" if n in WORK_NAMES else "秘密项目"
            alias[n] = f"{kind} {chr(65 + sum(1 for v in alias.values() if v.startswith(kind)) % 26)}"
        return alias[n]

    mk = lambda rows: [[mask(k), v] for k, v in rows]
    P["ai"]["projects"] = mk(P["ai"]["projects"])
    if "git" in P:
        g = P["git"]
        g["top_repos"] = mk(g["top_repos"])
        g["words"] = g.pop("words_public")
        for k in ("latest_commit", "earliest_commit"):
            g[k]["subj"], g[k]["repo"] = "", mask(g[k]["repo"])
    else:
        P.pop("words_public", None)
    if "github" in P:
        P["github"]["new_repo_names"] = P["github"]["public_new"]
    if "graveyard" in P:
        for k in ("longest", "shortest"):
            for x in P["graveyard"][k]:
                x["name"] = x["name"] if x["public"] else mask(x["name"])
    for m in P["monthly"]:
        m["top_repos"], m["top_prompt_projects"] = mk(m["top_repos"]), mk(m["top_prompt_projects"])
        m["new_repos"] = [n for n in m["new_repos"] if n in pub_names]
    if "waka" in P:
        P["waka"]["projects"] = mk(P["waka"]["projects"])
    if "marathon" in P:
        P["marathon"]["repos"] = mk(P["marathon"]["repos"])
    if "web" in P:
        W = P["web"]
        hide = lambda d: d in WORK_WEB or d == "(本地)"

        def fold(rows):
            out, work = [], 0
            for k, v in rows:
                if not hide(k):
                    out.append([k, v])
                elif k != "(本地)":
                    work += v
            if work:
                out.append(["公司内网", work])
            return sorted(out, key=lambda x: -x[1])

        W["top_sites"], W["time_hours"], W["first_site"] = fold(W["top_sites"]), fold(W["time_hours"]), fold(W["first_site"])
        terms = set(CUR.get("public_search_terms", [])) | set(CUR.get("game_search_terms", []))
        W["search_top"] = [[k, v] for k, v in W["search_top"] if k in terms]
    if "shell" in P:
        pre = tuple(CUR.get("hidden_command_prefixes", ["sudo"]))
        P["shell"]["top"] = [[k, v] for k, v in P["shell"]["top"] if not k.startswith(pre)]
    if "sumi" in P:
        ok = set(CUR.get("public_sumi_spaces", []))
        P["sumi"]["spaces"] = [s if s in ok else f"空间 {i + 1}" for i, s in enumerate(P["sumi"]["spaces"])]
    # custom slash commands can carry internal workflow names; keep only well-known built-ins
    BUILTIN = {"/resume", "/clear", "/model", "/mcp", "/plugin", "/plugins", "/reload-plugins", "/compact", "/init", "/review",
               "/config", "/cost", "/help", "/login", "/logout", "/memory", "/permissions", "/status", "/doctor", "/agents",
               "/hooks", "/context", "/export", "/exit", "/rewind", "/usage", "/add-dir", "/ide", "/vim", "/theme",
               "/statusline", "/todos", "/upgrade", "/new", "/fork", "/tree", "/settings", "/skills"}
    P["ai"]["slash_top"] = [[k, v] for k, v in P["ai"]["slash_top"] if k in BUILTIN]
    P["redacted"] = True
    return P


json.dump(redact(M), open(os.path.join(OUT, "metrics.public.json"), "w"), ensure_ascii=False, indent=1)
print(f"metrics: {len(M['cards'])} cards -> {', '.join(M['cards'])}", file=sys.stderr)
