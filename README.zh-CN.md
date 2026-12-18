<div align="center">

# wrapped

**用你电脑上的本地数据，生成一份 Spotify Wrapped 风格的程序员年度报告。**

AI coding 工具 · git · GitHub · 浏览器 · Steam · shell · WakaTime · Sumi

[看线上 demo](https://songjian.li/wrapped/2026/) · [找人 PK](https://songjian.li/wrapped/compare/) · [English](README.md)

<img src="docs/hero.jpg" alt="4 张分享图：总账、token、夜猫子、年度人设" width="100%">

</div>

## 你会得到什么

- **20 张竖版卡片**（1080×1920）：从「一年烧了多少 token」到「对 AI 说了几次谢谢」，适合发小红书或朋友圈。
- **一个单文件网页**：手机上一屏一张卡，上下滑动翻页；电脑上可以用键盘翻页。不依赖任何外部资源，丢到哪里都能打开。
- **4 张分享图**（1080×1350）和一个「分享到 X」按钮：手机上通过系统分享面板一次带上 4 张图，电脑上打开发推框并下载图片。
- **一张长图**：所有卡片排成两列。
- **两个版本**：对内版保留完整数据，只给你自己看；分享版自动脱敏，可以直接发出去。

<img src="docs/cards.jpg" alt="部分卡片：封面、态度、绩效考评表、AI 写的代码、开坑王、最拼的一天、十二个月、结尾" width="100%">

## 最快的用法：交给 agent

把这句话发给你的 coding agent（Claude Code、Codex 等）：

> 按 https://github.com/abcdlsj/wrapped 给我生成一份年度报告。

agent 会读 [`AGENT.md`](AGENT.md)，自己完成探测、提取、统计、写文案、渲染和自查。拿不准的地方它会给出默认选项，你一句话确认就行。没装的数据源会直接跳过。

## 自己跑

需要 Python ≥ 3.9（只用标准库）、git，以及 Chrome、Chromium 或 Edge 之一。`gh` 可选，有了才能统计 GitHub 新仓库。

```sh
git clone https://github.com/abcdlsj/wrapped && cd wrapped
python3 etl/init.py                   # 自动探测邮箱、公司、浏览器等，写入 config.json
python3 etl/extract.py                # 只读提取，数据库先拷贝再读
python3 etl/wakatime.py               # 可选，有 WakaTime token 才会跑
python3 etl/metrics.py
python3 etl/copy.py prompt internal   # 生成文案提示词，交给任意 LLM 写成 out/copy.internal.json
python3 etl/copy.py apply internal    # 校验文案里的数字；分享版把 internal 换成 public 再跑一遍
./build.sh                            # 输出 out/png/*.png 和 out/dist/*.html
```

不写文案也能出图，卡片会用内置的默认文案。

产物：

| 文件 | 内容 |
|---|---|
| `out/dist/wrapped-<year>-public.html` | 分享版单文件网页，带「分享到 X」按钮 |
| `out/dist/wrapped-<year>-internal.html` | 对内版，别发出去 |
| `out/png/<v>-<card>.png` | 每张卡一张图 |
| `out/png/<v>-poster.png` | 长图 |
| `out/png/share-*.png`、`out/dist/og.png` | 分享图和链接预览图 |
| `out/dist/metrics.public.json` | 脱敏后的统计，给 PK 页用 |

## 找人 PK

把两份分享版的 `metrics.public.json`（或者两个分享版网页）拖进 [PK 页](https://songjian.li/wrapped/compare/)，就能 1v1：谁更依赖 AI、谁熬夜更狠、谁开的坑更多。全部在浏览器里算，不上传。

## 部署到自己的网站

分享版网页是一个自包含的 HTML，任何静态托管都能用。把 `wrapped-<year>-public.html` 改名为 `index.html`，和 `og.png` 放在同一个目录。

`config.json` 里可以加这些可选项，加完再跑一次 `./build.sh`：

```json
"site_url": "https://example.com/wrapped/2026/",
"favicon": "/favicon.svg",
"back_link": {"label": "← example.com", "href": "/"},
"compare_url": "https://songjian.li/wrapped/compare/",
"credit": true
```

`site_url` 让链接在 X 上显示大图预览，并加上 canonical。`credit: false` 会去掉分享文案里的仓库链接和结尾卡的「我也想要一份」按钮。

## 卡片

| 卡片 | 内容 | 需要的数据 |
|---|---|---|
| 封面 | 全年活跃热力图 | 所有数据源 |
| 一年的数字 | 六格总账 | 所有数据源 |
| 你和 AI | token 总量、prompt 数、口头禅 | Claude Code / Pi / Codex |
| 态度 | 谢谢 vs 发火、夸奖 | prompt 文本（只计数） |
| 年度绩效考评表 | AI 同事给你打分，盖章定性 | prompt + git |
| 代码是谁写的 | AI 写了多少新增代码 | WakaTime |
| 模型轮换 | 各模型 token | Claude Code / Pi |
| AI 工具集邮册 | 今年新装的 AI coding 工具 | 本机目录 |
| 多 agent 协作 | agent 说了多少话 | Sumi |
| commit 节奏 | 星期 × 小时热力图、连续提交 | git |
| 夜猫子 | 凌晨 commit、最晚一次 | git |
| 年度项目 | Top 5 | git + prompt + WakaTime |
| 开坑王 | 新建仓库和它们的寿命，画成墓碑 | GitHub + git |
| 最拼的一天 | 一天写了多久 | WakaTime（没有就用 git） |
| 放假？ | 法定假日还在线（内置中国 2025–2027） | git + prompt |
| 十二个月 | 每月一句话回放 | 所有数据源 |
| 浏览器 | 分类、Top 站点 | Chromium / Firefox |
| 下班以后 | 游戏时长 | Steam |
| 年度人设 / 结尾 | 一个外号和三个标签 | 文案 |

缺数据源的卡片会自动隐藏。想加新的数据源或卡片，看 [`AGENT.md`](AGENT.md) 末尾。

## 隐私

- **只读**：脚本不改你机器上的任何东西。`raw/`、`out/`、`config.json` 都在 `.gitignore` 里。
- **数据不出本机**，只有两个例外：调 WakaTime API（如果你配了 token），以及写文案时把聚合后的统计数字发给 LLM。prompt 原文、URL 和 commit 标题都不会发出去。
- **分享版**自动脱敏：
  - GitHub 公开仓库保留真名；私有仓库显示为「秘密项目 X」，工作仓库显示为「工作项目 X」
  - 公司内网合并成一项「公司内网」
  - 搜索词只保留你允许公开的
  - 不出现 commit 标题
- **不准编数**：卡片上的每个数字都来自统计结果，`copy.py apply` 会检查 LLM 写的文案里有没有编出来的数字。

发出去之前，还是建议自己快速翻一遍分享版。

## 结构

```
etl/init.py       自动探测，生成 config.json
etl/extract.py    各数据源 → raw/*.json
etl/wakatime.py   可选
etl/metrics.py    统计 + 脱敏 → out/metrics.{internal,public}.json
etl/copy.py       文案提示词、数字校验、编译
etl/bundle.py     打包成单文件 HTML，内嵌分享图
web/              卡片和分享图模板（app.js）、样式
build.sh          渲染 PNG、长图、分享图和 HTML
AGENT.md          给 agent 的执行手册
```
