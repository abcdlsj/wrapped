"""Shared paths, config and helpers. Everything is stdlib-only (Python 3.9+)."""
import json, os, re, shutil, sys
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")
OUT = os.path.join(ROOT, "out")
HOME = os.path.expanduser("~")
MAC = sys.platform == "darwin"
CONFIG_PATH = os.path.join(ROOT, "config.json")


def load_config():
    if not os.path.exists(CONFIG_PATH):
        sys.exit("config.json not found - run `python3 etl/init.py` first")
    return json.load(open(CONFIG_PATH))


def year_bounds(cfg):
    tz = ZoneInfo(cfg["timezone"])
    y = cfg["year"]
    return tz, datetime(y, 1, 1, tzinfo=tz).timestamp(), datetime(y + 1, 1, 1, tzinfo=tz).timestamp()


def x(p):
    return os.path.expanduser(p)


def jsonl(path):
    with open(path, errors="ignore") as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def iso_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def read_json(name, default=None):
    p = os.path.join(RAW, name + ".json")
    if not os.path.exists(p):
        return default
    return json.load(open(p))


def dump(name, obj):
    os.makedirs(RAW, exist_ok=True)
    with open(os.path.join(RAW, name + ".json"), "w") as f:
        json.dump(obj, f, ensure_ascii=False)
    n = len(obj) if isinstance(obj, (list, dict)) else 1
    print(f"  {name}: {n}", file=sys.stderr)


def snap(src, name):
    """Copy a (possibly locked, WAL-mode) SQLite DB so we never touch the live file."""
    d = os.path.join(RAW, "snap")
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, name)
    shutil.copy2(src, dst)
    for ext in ("-wal", "-shm"):
        if os.path.exists(src + ext):
            shutil.copy2(src + ext, dst + ext)
    return dst


PUBLIC_MAIL = {"gmail.com", "outlook.com", "hotmail.com", "qq.com", "163.com", "126.com", "icloud.com", "me.com",
               "foxmail.com", "yahoo.com", "proton.me", "protonmail.com", "live.com", "sina.com", "yeah.net"}
PUBLIC_GIT = {"github.com", "gitlab.com", "bitbucket.org", "gitee.com", "codeberg.org", "huggingface.co", "sr.ht"}


def etld1(host):
    host = (host or "").lower().strip(".")
    if not host or host == "localhost" or re.fullmatch(r"[\d.:]+", host):
        return "(本地)"
    p = host.split(".")
    if len(p) > 2 and p[-2] in ("com", "co", "net", "org", "gov", "edu", "ac") and len(p[-1]) == 2:
        return ".".join(p[-3:])
    return ".".join(p[-2:]) if len(p) >= 2 else host


# ---- where each source lives (first existing path wins) ----
CHROMIUM = {
    "Chrome": ["~/Library/Application Support/Google/Chrome", "~/.config/google-chrome"],
    "Edge": ["~/Library/Application Support/Microsoft Edge", "~/.config/microsoft-edge"],
    "Brave": ["~/Library/Application Support/BraveSoftware/Brave-Browser", "~/.config/BraveSoftware/Brave-Browser"],
    "Arc": ["~/Library/Application Support/Arc/User Data"],
    "Chromium": ["~/Library/Application Support/Chromium", "~/.config/chromium"],
}
FIREFOX = ["~/Library/Application Support/Firefox/Profiles", "~/.mozilla/firefox"]
STEAM = ["~/Library/Application Support/Steam", "~/.steam/steam", "~/.local/share/Steam"]
SHELLS = {"fish": "~/.local/share/fish/fish_history", "zsh": "~/.zsh_history", "bash": "~/.bash_history"}

# AI coding tools: name -> marker path (existence + mtimes give "first used")
AGENT_TOOLS = {
    "Claude Code": "~/.claude", "Codex": "~/.codex", "Gemini CLI": "~/.gemini", "Pi": "~/.pi",
    "Copilot CLI": "~/.copilot", "Grok CLI": "~/.grok", "OpenHands": "~/.openhands-state", "Aider": "~/.aider",
    "Crush": "~/.local/share/crush", "Codely": "~/.codely", "Command Code": "~/.commandcode", "Qoder": "~/.qoder",
    "Amp": "~/.config/amp", "OpenCode": "~/.config/opencode", "Mistral Vibe": "~/.vibe", "Mastra Code": "~/.mastracode",
    "Reasonix": "~/.reasonix", "MarsCode": "~/.marscode", "JCode": "~/.jcode", "Goose": "~/.config/goose",
    "Cline": "~/.cline", "Roo Code": "~/.roo", "Kilo Code": "~/.kilocode", "Continue": "~/.continue",
    "Cursor": "~/.cursor", "Windsurf": "~/.codeium/windsurf", "Trae": "~/.trae", "Devin": "~/.config/devin",
    "Kiro CLI": "~/Library/Application Support/kiro-cli", "Kiro": "~/.kiro",
    "Antigravity": "~/Library/Application Support/Antigravity", "Cherry Studio": "~/Library/Application Support/CherryStudio",
    "Ollama": "~/.ollama", "T3 Code": "~/Library/Application Support/t3code-v2", "Superset": "~/.superset",
    "Vibe Kanban": "~/Library/Application Support/ai.bloop.vibe-kanban", "Conductor": "~/conductor",
    "Happy": "~/.happy", "Multica": "~/.multica", "Sumi": "~/.sumi", "Warp": "~/.warp", "Zed": "~/.config/zed",
}
