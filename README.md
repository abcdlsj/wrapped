# wrapped

用你电脑上的本地数据，生成一份 Spotify Wrapped 风格的个人年度报告：19 张竖版卡片，可以发朋友圈或小红书，也可以直接用手机打开网页翻看。

数据来源包括：AI coding 工具（Claude Code / Pi / Codex …）、git 提交、GitHub、浏览器历史、Steam、shell 历史，WakaTime 和 Sumi 可选。所有统计都在本机完成，每次同时出两版：**对内版**（完整数据）和**分享版**（自动隐藏私有仓库、工作项目、公司内网和 commit 原文）。

## 最快的用法：交给 agent

把下面这句话发给你的 coding agent（Claude Code、Codex 等）：

> 按 https://github.com/abcdlsj/wrapped 给我生成一份年度报告。

agent 会读 [`AGENT.md`](AGENT.md)，然后自己完成探测、提取、统计、写文案、渲染和自查，你基本不用做配置。

## 自己跑

需要：Python ≥ 3.9（只用标准库）、git，以及 Chrome、Chromium 或 Edge 之一；`gh` 可选。

```sh
git clone https://github.com/abcdlsj/wrapped && cd wrapped
python3 etl/init.py          # 自动探测你的邮箱、公司、浏览器等，写入 config.json
python3 etl/extract.py       # 只读提取，数据库先拷贝再读
python3 etl/wakatime.py      # 可选，有 WakaTime token 才会跑
python3 etl/metrics.py
python3 etl/copy.py prompt internal   # 生成文案提示词，交给任意 LLM 写成 out/copy.internal.json
python3 etl/copy.py apply internal    # 分享版把 internal 换成 public 再跑一遍这两步
./build.sh                   # 输出 out/png/*.png 和 out/dist/*.html
```

不写文案也能出图，卡片会用内置的默认文案。

## 隐私

- 脚本对你的机器只读。`raw/`、`out/`、`config.json` 都已经加进 `.gitignore`。
- 发给 LLM 写文案的，只有聚合后的统计数字（`out/metrics.<v>.json`），不包括 prompt 原文、URL 或 commit 标题。
- 分享版的规则：
  - GitHub 公开仓库保留真名；私有仓库显示为「秘密项目 X」，工作仓库显示为「工作项目 X」
  - 公司内网域名合并成一项「公司内网」
  - 搜索词只保留你允许公开的
  - commit 标题不出现

## 结构

```
etl/init.py       自动探测，生成 config.json
etl/extract.py    各数据源 → raw/*.json
etl/wakatime.py   可选
etl/metrics.py    统计 + 脱敏 → out/metrics.{internal,public}.json
etl/copy.py       文案提示词、数字校验、编译
etl/bundle.py     打包成单文件 HTML
web/              卡片模板（app.js）和样式
build.sh          渲染 PNG、长图和 HTML
AGENT.md          给 agent 的执行手册
```

想加数据源或卡片，看 `AGENT.md` 末尾。
