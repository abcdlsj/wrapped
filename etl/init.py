"""Auto-detect everything we can about this machine and write config.json.

Nothing here needs the user: identity comes from git/gh, work vs personal from email domains and
git remotes, browsers/shells/agents from their default paths. The agent reviews the result
(see AGENT.md) instead of asking the user to fill in a form.

Usage: python3 etl/init.py [--year 2026] [--force]
"""
import collections, glob, json, os, re, subprocess, sys, time
from datetime import date
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (AGENT_TOOLS, CHROMIUM, CONFIG_PATH, FIREFOX, HOME, PUBLIC_GIT, PUBLIC_MAIL, SHELLS, STEAM,
                    etld1, x)

SKIP_DIRS = {"Library", "node_modules", ".Trash", "Applications", "Movies", "Music", "Pictures", "go", ".cache",
             ".cargo", ".rustup", ".npm", ".bun", ".local", ".vscode", ".gradle", ".m2", "vendor", "venv", ".venv",
             "OrbStack", "Public"}
AI_HINT = re.compile(r"\b(ai|bot|agent|claude|codex|copilot|cursor|devin|coding|gpt|gemini|aider|sweep)\b", re.I)


def sh(*cmd, timeout=60):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def find_repos(max_depth=5):
    repos = []
    for dp, dns, _ in os.walk(HOME):
        depth = dp[len(HOME):].count(os.sep)
        if ".git" in dns:
            repos.append(dp)
            dns[:] = []  # don't descend into a repo
            continue
        dns[:] = [d for d in dns if not d.startswith(".") and d not in SKIP_DIRS] if depth < max_depth else []
    return repos


def remote_host(repo):
    url = sh("git", "-C", repo, "remote", "get-url", "origin")
    m = re.match(r"(?:\w+://)?(?:[^@/]+@)?([^/:]+)[:/]", url)
    return (m.group(1).lower() if m else ""), url


def main():
    force = "--force" in sys.argv
    if os.path.exists(CONFIG_PATH) and not force:
        sys.exit("config.json exists; pass --force to regenerate")
    today = date.today()
    year = int(sys.argv[sys.argv.index("--year") + 1]) if "--year" in sys.argv else (today.year if today.month >= 3 else today.year - 1)

    t0 = time.time()
    print("· identity", file=sys.stderr)
    gh_user = {}
    if sh("gh", "auth", "status"):
        pass
    try:
        gh_user = json.loads(sh("gh", "api", "user") or "{}")
    except ValueError:
        gh_user = {}
    login = gh_user.get("login") or ""
    git_name = sh("git", "config", "--global", "user.name")
    git_email = sh("git", "config", "--global", "user.email").lower()
    names = {n.lower() for n in (login, git_name, gh_user.get("name") or "") if n}

    tz = "UTC"
    try:
        tz = os.readlink("/etc/localtime").split("zoneinfo/")[-1]
    except OSError:
        tz = os.environ.get("TZ") or "UTC"

    print("· scanning for git repos", file=sys.stderr)
    repos = find_repos()
    roots = collections.Counter()
    for r in repos:
        rel = os.path.relpath(r, HOME).split(os.sep)
        roots["~/" + rel[0]] += 1

    print(f"· reading commit authors in {len(repos)} repos", file=sys.stderr)
    authors = collections.Counter()      # (email, name) of commits this year
    pairs = collections.Counter()        # (author_email, committer_email)
    hosts = {}
    for r in repos:
        hosts[r] = remote_host(r)[0]
        out = sh("git", "-C", r, "log", "--all", f"--since={year}-01-01", f"--until={year + 1}-01-01",
                 "--format=%ae%x1f%an%x1f%ce", timeout=120)
        for line in out.splitlines():
            ae, an, ce = (line.split("\x1f") + ["", "", ""])[:3]
            authors[(ae.lower(), an)] += 1
            pairs[(ae.lower(), ce.lower())] += 1

    def is_me(email, name):
        local = email.split("@")[0].split("+")[-1]
        return (email == git_email or name.lower() in names or (login and local.lower() == login.lower()))

    me = {e for (e, n), c in authors.items() if e and is_me(e, n)}
    if git_email:
        me.add(git_email)
    if gh_user.get("email"):
        me.add(gh_user["email"].lower())
    ai_authors = sorted({ae for (ae, ce), c in pairs.items()
                         if ce in me and ae not in me and c >= 10 and AI_HINT.search(ae.replace(".", " ").replace("_", " ").replace("-", " "))})

    print("· personal sites", file=sys.stderr)
    own_sites = set()
    if gh_user.get("blog"):
        own_sites.add(etld1(urlparse(gh_user["blog"] if "//" in gh_user["blog"] else "//" + gh_user["blog"]).hostname))
    if login:
        out = sh("gh", "repo", "list", login, "--source", "--limit", "300", "--json", "homepageUrl", "-q", ".[].homepageUrl")
        for u in out.splitlines():
            if u.strip():
                h = urlparse(u if "//" in u else "//" + u).hostname
                if h and not h.endswith(("github.io", "vercel.app", "netlify.app", "pages.dev", "github.com")):
                    own_sites.add(etld1(h))

    # work = custom email domains that aren't the user's own site; if the company hosts its own git,
    # keep only domains whose name stem matches one of those hosts (bilibili.com <-> git.bilibili.co)
    work_git_hosts = sorted({h for h in hosts.values() if h and h not in PUBLIC_GIT})
    stems = {etld1(h).split(".")[0] for h in work_git_hosts}
    cand = {e.split("@")[1] for e in me if "@" in e and "noreply" not in e} - PUBLIC_MAIL - own_sites
    if not stems and "@" in git_email:  # no company git host: the global git identity is personal (e.g. me@mydomain.dev)
        cand.discard(git_email.split("@")[1])
    work_email_domains = sorted(d for d in cand if not stems or d.split(".")[0] in stems)
    # intranet web domains come from git hosts only: a company's email domain is often its public site
    work_web_domains = sorted({etld1(h) for h in work_git_hosts})

    print("· browsers / shells / tools", file=sys.stderr)
    browsers = []
    for name, cands in CHROMIUM.items():
        for c in cands:
            for hist in glob.glob(os.path.join(x(c), "*", "History")):
                prof = os.path.basename(os.path.dirname(hist))
                if prof in ("System Profile", "Guest Profile"):
                    continue
                browsers.append({"kind": "chromium", "name": f"{name}/{prof}", "path": hist.replace(HOME, "~")})
    for c in FIREFOX:
        for p in glob.glob(os.path.join(x(c), "*", "places.sqlite")):
            browsers.append({"kind": "firefox", "name": "Firefox/" + os.path.basename(os.path.dirname(p)), "path": p.replace(HOME, "~")})
    shells = [k for k, p in SHELLS.items() if os.path.exists(x(p))]
    steam = next((p for p in STEAM if os.path.isdir(x(p))), None)
    tools = [k for k, p in AGENT_TOOLS.items() if os.path.exists(x(p))]

    waka_token = None
    for p in ["~/.wakatime_oauth_token", "~/.wakatimeoauth.key", "~/.config/wakatime/oauth_token"] + \
             [q.replace(HOME, "~") for q in glob.glob(x("~/.wakatime*oauth*"))]:
        if os.path.isfile(x(p)):
            waka_token = p
            break

    cfg = {
        "name": login or git_name or os.environ.get("USER", "me"),
        "year": year,
        "timezone": tz,
        "git": {
            "roots": [r for r, _ in roots.most_common() if not r.startswith("~/.")],
            "max_depth": 5,
            "emails": sorted(me),
            "ai_author_emails": ai_authors,
        },
        "work": {
            "email_domains": work_email_domains,
            "git_hosts": work_git_hosts,
            "web_domains": work_web_domains,
            "extra_hidden_domains": [],
        },
        "web": {"browsers": browsers, "own_sites": sorted(own_sites - {"(本地)", ""})},
        "shells": shells,
        "steam": steam,
        "wakatime": {"token_file": waka_token, "has_plugin": os.path.exists(x("~/.wakatime.cfg"))},
        "privacy": {
            "public_search_terms": [],
            "public_names": [],
            "hidden_names": [],
            "hidden_command_prefixes": ["sudo"],
        },
        "llm_command": None,
        "_detected": {"repos": len(repos), "agent_tools": tools, "seconds": round(time.time() - t0)},
    }
    json.dump(cfg, open(CONFIG_PATH, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(cfg, ensure_ascii=False, indent=1))
    print("\nwrote config.json — review it (see AGENT.md step 2)", file=sys.stderr)


if __name__ == "__main__":
    main()
