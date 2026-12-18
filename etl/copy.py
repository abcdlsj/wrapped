"""Card copy (titles / jokes). The agent running this project normally writes it itself:

  python3 etl/copy.py prompt internal        # -> out/copy_prompt.internal.md  (facts + instructions)
  # ...agent writes out/copy.internal.json following that prompt...
  python3 etl/copy.py apply internal         # validate + compile -> out/copy.internal.js

Or let a CLI model do it (config "llm_command", e.g. ["claude", "-p"]):
  python3 etl/copy.py run internal

Only aggregated numbers from out/metrics.<v>.json go into the prompt; never raw prompts, URLs or commit subjects.
"""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import OUT, load_config

CFG = load_config()

# phrases that make copy read like generic AI output; prompt forbids them and apply() warns
SLOP = ["旅程", "见证", "篇章", "赋能", "点火", "引擎", "拉满", "狂飙", "冲刺", "高光", "里程碑", "满满", "一路",
        "不止", "答卷", "硬核", "开挂", "炸裂", "封神", "C 位", "C位", "上线", "拿下", "险胜", "扳回一城", "包场", "独揽",
        "停不下来", "重新开始", "兜底", "那是什么", "但不多", "yyds", "绝绝子", "继续加油", "未来可期", "辛苦了", "感谢陪伴"]

KEYS = {
    "cover": {"cover_title": "封面主标题，≤16 字，用 \\n 分 2–3 行，有梗", "cover_sub": "封面副标题，≤36 字"},
    "numbers": {"numbers_title": "“一年的数字”主标题，≤14 字", "numbers_punch": "底部吐槽，≤30 字"},
    "ai": {"ai_lead": "引出 token 总量的一句，≤16 字，后面紧跟一个巨大数字", "ai_punch": "≤34 字"},
    "attitude": {"attitude_title": "“你对 AI 的态度”主标题，≤14 字", "attitude_punch": "≤34 字，拿谢谢/发火次数对比做梗"},
    "review": {"review_comment": "AI 同事写给他的一句考评评语，≤30 字，冷静、像 HR 写的，别夸他"},
    "lines": {"lines_title": "“AI 写了多少新增代码”主标题，≤16 字", "lines_punch": "≤34 字"},
    "models": {"models_title": "模型卡主标题，≤14 字", "models_punch": "≤34 字"},
    "tools": {"tools_title": "AI 工具收集卡主标题，≤14 字", "tools_punch": "≤34 字"},
    "sumi": {"sumi_title": "多 agent 协作（Sumi）卡主标题，≤14 字", "sumi_punch": "≤34 字"},
    "code": {"code_title": "代码节奏卡主标题，≤14 字", "code_punch": "≤34 字"},
    "night": {"night_lead": "夜猫子卡引子，≤16 字，后面紧跟凌晨 commit 数字", "night_sub": "≤34 字", "night_latest": "关于最晚一次提交，≤20 字"},
    "projects": {"projects_title": "年度项目卡主标题，≤14 字", "projects_punch": "≤34 字"},
    "graveyard": {"graveyard_title": "“开坑王”卡主标题，≤14 字（今年新建仓库有多少很快就停了）", "graveyard_punch": "≤34 字"},
    "marathon": {"marathon_title": "最拼一天卡主标题，≤14 字", "marathon_punch": "≤34 字"},
    "holidays": {"holidays_title": "“假期也在线”卡主标题，≤14 字", "holidays_punch": "≤34 字"},
    "months": {"months": "12 个字符串的数组，每月一句 ≤18 字，只基于月度数据，别编造事件"},
    "web": {"web_title": "浏览器卡主标题，≤14 字（注意数据覆盖的日期范围）", "web_punch": "≤34 字"},
    "games": {"games_title": "游戏卡主标题，≤14 字", "games_punch": "≤34 字"},
    "persona": {"persona_name": "年度人设称号，≤8 字", "persona_desc": "人设解释，≤48 字", "persona_traits": "3 个短标签的数组，每个 ≤8 字"},
    "end": {"end_title": "结尾主标题，≤14 字", "end_line": "结尾一句，≤34 字"},
}


def facts(M):
    drop = {"calendar", "week_hour", "daily", "hours", "prompt_hours", "cards", "generated_at", "redacted"}

    def slim(o, depth=0):
        if isinstance(o, dict):
            d = {k: slim(v, depth + 1) for k, v in o.items() if k not in drop and not k.endswith("_subj")}
            # lists are cut to 15 below; keep the real length so the copy doesn't count the truncated list
            d.update({f"{k}_count": len(v) for k, v in o.items() if k in d and isinstance(v, list) and len(v) > 15})
            return d
        if isinstance(o, list):
            return [slim(v, depth + 1) for v in o[:15]]
        return o
    F = slim(M)
    for k in ("latest_commit", "earliest_commit"):
        if "git" in F and k in F["git"]:
            F["git"][k].pop("subj", None)
    return F


def prompt(v):
    M = json.load(open(os.path.join(OUT, f"metrics.{v}.json")))
    keys = {k: d for c in M["cards"] for k, d in KEYS.get(c, {}).items()}
    return f"""你认识 {M['user']} 很多年。你刚翻完他电脑上这一年的记录（下面的 JSON），现在要给他的 {M['year']} 年度报告每张卡片配一句话，就像随手发微信吐槽他。
说人话：短句，口语，可以不完整，可以就是一句赤裸的事实。别写成文案，别像营销号或体育解说。

文风（最重要，写完逐条自查）：
- 每句都要落在一个具体的数字、项目名或时间上。自查：这句话套到别人的年报上还成立吗？成立就是废话，重写。
- 点到为止。吐槽完不要找补、不要哄（「好在……兜底」「……也挺累」这种尾巴删掉）。
- 别把标题写成工整的「四字，四字」。标题可以是一句大白话、一个问题，或者一个事实（「7 月 21 日，从 00:31 干到 23:50」）。
- 不要排比、三连、对仗，不要「A 是 X 的，B 是 Y 的」「不是 X，而是 Y」「X，但不多」「X？那是什么」，不要格言或鸡汤收尾，不要感叹号。
- 大数字换成人能感受到的说法：「41355964」写成「才 4100 万」或「不到千分之二」。
- 不用这些词：{"、".join(SLOP)}。
- 不用 emoji，不用网络烂梗。

例子：
- 别写「放假？那是什么」，写「国庆七天，每天都在提交」
- 别写「bilibili.com 访问次数险胜公司内网，时长内网扳回一城」，写「点开最多的是 B 站，泡得最久的是内网」
- 别写「代码是 AI 写的，锅是你的」，写「你亲手加了 7.8 万行，删了 12.7 万行，人类负责删」

硬规则：
1. 只能使用下面事实里出现的数字和名称，不准编造数字、事件或项目用途；不确定就不提。
2. “工作项目 X / 秘密项目 X”原样使用，不要猜它是什么。
3. 想强调的词用【】包起来（每条最多一处）。
4. 注意数据口径：浏览器只覆盖 web.range 这段时间；Steam 时长是累计时长，不是今年的；fork 的仓库不是用户自己写的。
5. 只输出一个 JSON 对象，不要代码块、不要解释。

需要的键：
{json.dumps(keys, ensure_ascii=False, indent=1)}

事实（JSON）：
{json.dumps(facts(M), ensure_ascii=False)}
"""


def apply(v, text=None):
    path = os.path.join(OUT, f"copy.{v}.json")
    if text is not None:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            sys.exit("no JSON object in model output")
        open(path, "w").write(m.group(0))
    copy = json.load(open(path))
    M = json.load(open(os.path.join(OUT, f"metrics.{v}.json")))
    # guard against invented numbers: every number in the copy must exist somewhere in the facts
    known = set(re.findall(r"\d+(?:\.\d+)?", json.dumps(facts(M), ensure_ascii=False).replace(",", "")))
    known |= {str(M["year"]), str(M["year"] + 1)}
    for n in list(known):  # derived forms the copy may legitimately use: 0.176 -> 17.6%, 12076722885 -> 120 亿
        f = float(n)
        if f < 1:
            known |= {f"{f * 100:.1f}".rstrip("0").rstrip("."), str(round(f * 100))}
        if f >= 1e4:
            known |= {str(round(f / 1e4)), f"{f / 1e4:.1f}", str(round(f / 1e8)), f"{f / 1e8:.1f}", str(int(f / 1e8))}
    bad = []
    for k, val in copy.items():
        for s in (val if isinstance(val, list) else [val]):
            for n in re.findall(r"\d+(?:\.\d+)?", str(s).replace(",", "")):
                if n not in known and len(n) > 1:
                    bad.append(f"{k}: {n}")
    slop = [f"{k}: {w}" for k, val in copy.items() for x in (val if isinstance(val, list) else [val]) for w in SLOP if w in str(x)]
    if slop:
        print("WARNING generic phrasing, rewrite these:\n  " + "\n  ".join(slop), file=sys.stderr)
    if bad:
        print("WARNING numbers not found in metrics (check them):\n  " + "\n  ".join(bad), file=sys.stderr)
    em = lambda s: re.sub(r"【(.+?)】", r'<b class="em">\1</b>', str(s).replace("&", "&amp;").replace("<", "&lt;")).replace("\\n", "<br>").replace("\n", "<br>")
    html = {k: ([em(x) for x in val] if isinstance(val, list) else em(val)) for k, val in copy.items()}
    open(os.path.join(OUT, f"copy.{v}.js"), "w").write("window.COPY=" + json.dumps(html, ensure_ascii=False))
    print(f"copy.{v}.js written ({len(copy)} keys)", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("prompt", "apply", "run"):
        sys.exit(__doc__)
    mode, v = sys.argv[1], sys.argv[2]
    if mode == "prompt":
        p = os.path.join(OUT, f"copy_prompt.{v}.md")
        open(p, "w").write(prompt(v))
        print(p)
    elif mode == "apply":
        apply(v)
    else:
        cmd = CFG.get("llm_command")
        if not cmd:
            sys.exit('set "llm_command" in config.json (e.g. ["claude", "-p"]) or use prompt/apply')
        r = subprocess.run(cmd, input=prompt(v), capture_output=True, text=True, cwd="/tmp", timeout=900)
        apply(v, r.stdout)
