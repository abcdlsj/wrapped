# AGENT.md：给 AI agent 的执行手册

> 用户会这样给你派活：「按 github.com/abcdlsj/wrapped 给我生成一份年度报告。」
> 读完这份文件，照着做。用户应该**几乎不用回答问题**：能自动推断的你自己推断，拿不准的给出默认选项，让用户一句话确认。

## 你要交付什么

1. 两版报告，都放在 `out/` 下：
   - **对内版**（internal）：完整数据，只给用户本人看。
   - **分享版**（public）：脱敏后可以直接发朋友圈或小红书。
2. 每个版本都包括：
   - 一个单文件网页 `out/dist/wrapped-<year>-<v>.html`，手机和 PC 都能打开，不联网
   - 每张卡一张 PNG：`out/png/<v>-<card>.png`，尺寸 1080×1920
   - 一张长图：`out/png/<v>-poster.png`
   - 分享版另有 4 张 1080×1350 分享图 `out/png/share-*.png`（适合 X / 微博四宫格）和链接预览图 `out/dist/og.png`（1200×630）。分享图会内嵌进分享版网页，网页右下角的「分享到 X」按钮会用到它们
3. 给用户一段简短总结，说清四件事：
   - 文件在哪
   - 报告里最有意思的 3–5 个数字
   - 哪些数据源缺失或不完整
   - 分享版隐藏了哪些名字

## 原则（必须遵守）

- **只读**。不改、不删用户机器上的任何东西。SQLite 库一律先复制到 `raw/snap/` 再读，脚本已经这样处理了。
- **数据不出本机**。只有两个例外，并且都只发聚合后的统计数字：
  - 调 WakaTime API（用户有 token 时）
  - 生成文案时，给 LLM 的只有 `out/metrics.<v>.json` 里的聚合事实，不含 prompt 原文、URL 或 commit 标题
- **不准编数**。卡片上的每个数字都必须来自 `metrics.*.json`。`etl/copy.py apply` 会自动检查文案里的数字。
- **凭据**：token 只从文件或环境变量读取，不打印，也不写进任何输出。
- `raw/`、`out/`、`config.json` 都包含个人数据，已经在 `.gitignore` 里，**不要提交**。

## 步骤

### 0. 环境（约 1 分钟）
- 需要 Python ≥ 3.9（只用标准库）、git，以及 Chrome、Chromium 或 Edge 之一（用于无头截图）。
- `gh` 可选，装了并登录后能拿到 GitHub 贡献日历、新建仓库数、fork 识别。用 `gh auth status` 检查，没登录就跳过，不要让用户登录。
- macOS 上，如果某个浏览器的库报 `Operation not permitted`，说明终端没有「完全磁盘访问」权限。这时直接跳过这个源，在总结里提一句即可，不要为此打断用户。

### 1. 自动探测：`python3 etl/init.py`（约 30 秒）
脚本会生成 `config.json`，内容如下：
- **年份**：3 月之前跑，默认取上一年
- **时区**
- **用户身份**：git 和 gh 上的邮箱、名字
- **AI 代提交身份**：author 不是用户、committer 是用户，且邮箱像 bot 或 AI
- **公司归属**：非公共邮箱域名，以及非 GitHub/GitLab 的 git 主机，用来判断工作仓库和内网域名
- **其他**：用户自己的网站、浏览器 profile、shell 历史、Steam、WakaTime token 文件、装过哪些 AI coding 工具

### 2. 审一遍 `config.json`（你来做，不要甩给用户）
逐项看，有问题直接改：
- `git.emails`：都是用户本人的吗？混进了同事的邮箱就删掉。
- `git.ai_author_emails`：确实是 AI 或机器人吗？
- `work.email_domains` / `work.git_hosts` / `work.web_domains`：公司是否识别对了？个人域名被误判成公司的话，移到 `web.own_sites`。
- `curation`（可选，没有这个键就新建）：

  ```json
  "curation": {
    "project_aliases": {"~/.some-tool/worktrees": "真实仓库名"},
    "public_names": [],
    "hidden_names": [],
    "hidden_domains": [],
    "game_search_terms": [],
    "public_search_terms": [],
    "public_sumi_spaces": [],
    "hidden_command_prefixes": ["sudo"],
    "site_categories": {"example.com": "开发"}
  }
  ```

  - `project_aliases`：worktree 或临时目录要映射回哪个仓库
  - `public_names`：允许在分享版里露出真名的项目，GitHub 上的公开仓库会自动加入。**用户没装 `gh` 时，所有仓库在分享版里都会显示成「秘密项目」**，这时要问用户哪些项目可以露名，填进这里
  - `hidden_names`：在分享版里强制隐藏的名字
  - `hidden_domains`：除了公司内网，还要在分享版里合并掉的域名，例如企业微信、项目管理工具
  - `game_search_terms`：属于游戏的搜索词，用在游戏卡上
  - `public_search_terms`：可以公开的其他搜索词
  - `public_sumi_spaces`：可以显示真名的 Sumi 空间
  - `hidden_command_prefixes`：分享版里隐藏的 shell 命令前缀
  - `site_categories`：给 `metrics.py` 内置表没收录的常用网站补分类

- `curation` 需要先看数据才能填。最省事的顺序是先跑一遍第 3、4 步，再看 `out/metrics.internal.json` 里的这几项：
  - `web.top_sites`、`web.search_top`：判断哪些域名该隐藏、哪些搜索词是游戏
  - `ai.projects`、`git.top_repos`：判断哪些项目要映射或隐藏
  - `web.categories` 里「其他」占比如果太高，就给常去的站补分类

### 3. 提取：`python3 etl/extract.py`（约 2–10 分钟，git 最慢）
- 默认提取全部数据源，也可以只跑其中几个：`python3 etl/extract.py git browser`。
- 每个源都是可选的，缺了只是少一个文件，不会报错。
- WakaTime（可选）：`config.json` 里 `wakatime.token_file` 有值才跑 `python3 etl/wakatime.py`。
  - 只有用户装了 WakaTime 插件（`has_plugin: true`）却找不到 token 时，才问一句要不要提供。没装就不提。
  - 注意：`~/.wakatime.cfg` 里的 `api_key` 是插件专用的，读不了统计数据，需要 https://wakatime.com/oauth 的 token。
  - 脚本支持断点续跑，网络不稳时重跑即可。

### 4. 统计：`python3 etl/metrics.py`
- 输出 `out/metrics.internal.json` 和 `out/metrics.public.json`。
- `cards` 字段是本次会渲染的卡片，数据不够的卡会自动隐藏。

**发总结前必须自查**，打开 `metrics.internal.json` 看以下几项：
- `git.commits` 的量级合不合理。偏少就看 `git.emails` 是否漏了邮箱，`git.roots` 是否漏了目录。
- `github.new_repos` 已经排除了 fork，`git.fork_commits` 单独计数。**fork 的仓库不是用户写的，文案和总结里不要说成「你写了」**。
- 浏览器只覆盖 `web.range` 这段时间（Chrome 本地默认只保留 90 天），卡片上已经标注。
- Steam 的时长是**累计时长**，不是今年的。
- `ai.tokens_since`：Claude Code 的 token 统计从这天开始，更早的拿不到，所以总数偏少。卡片上会标注。

### 5. 写文案（你自己写就行）

```sh
python3 etl/copy.py prompt internal    # 生成 out/copy_prompt.internal.md
# 读这个文件，按里面的要求写出 out/copy.internal.json（一个 JSON 对象）
python3 etl/copy.py apply internal     # 校验数字，编译成 out/copy.internal.js
# public 版同样再做一遍（用 public 的事实，名字已经脱敏）
```

- 口吻：像熟人发微信吐槽，说人话。每句都要落在具体的数字、项目或时间上，别写成营销号文案（提示词里有完整要求和正反例）。
- `apply` 提示「generic phrasing」时，把那几条改成大白话再 apply 一次。
- `apply` 提示「numbers not found」时逐条核对。确实是编造的就改掉；是合理的换算（百分比、约数）可以保留。
- 如果用户偏好用某个命令行模型，可以在 `config.json` 里设 `"llm_command": ["claude", "-p"]`，然后跑 `python3 etl/copy.py run internal`。

### 6. 渲染：`./build.sh`
- 输出 `out/png/*.png` 和 `out/dist/*.html`。只想重画某几张卡：`./build.sh ai night`。
- **一定要看图**：打开或读取几张 PNG，检查有没有文字溢出、重叠或空卡。
- 有问题就改 `web/app.js` 里对应卡片的模板或 `web/style.css`，再重跑。
- 分享图的模板在 `web/app.js` 的 `SHARE` 里，单独预览：`web/index.html?v=public&share=<id>`。
- 「分享到 X」按钮：手机上通过系统分享面板一次带 4 张图；电脑上打开 X 发推框，同时下载 4 张图（X 的网页接口不能带图）。
- 要部署到网站时，在 `config.json` 里加 `"site_url": "https://example.com/wrapped/2026/"`，og:image 才会是绝对地址（X 的预览卡必须用绝对地址）。部署时把 `out/dist/og.png` 和网页放在同一目录。其他可选站点项（`favicon`、`back_link`、`compare_url`、`credit`）见 README。
- 大数字放不下时，页面会自动缩小字号，不用手动调。

### 7. 交付
按「你要交付什么」第 3 条写总结。
- 分享版发出去之前，请用户自己快速翻一遍。
- 告诉用户：年底想刷新数据，重跑第 3–6 步即可。

### 8. 部署（用户想放到网上时才做）
**部署是对外发布，先问用户，得到同意再做。对内版绝不部署。**

1. 问用户网址；没有自己网站的，推荐 GitHub Pages。把网址写进 `config.json` 的 `site_url`，重跑 `python3 etl/bundle.py public`。
2. 准备一个目录，放三个文件：`out/dist/wrapped-<year>-public.html` 改名为 `index.html`，以及 `out/dist/og.png` 和 `out/dist/metrics.public.json`。
3. 选一种方式发布：
   - **GitHub Pages**：新建一个公开仓库（比如 `<user>/wrapped-<year>`），把这三个文件推上去，然后运行 `gh api -X POST repos/<user>/<repo>/pages -f "source[branch]=main" -f "source[path]=/"`。网址是 `https://<user>.github.io/<repo>/`。
   - **Cloudflare Pages**：`npx wrangler pages deploy <目录> --project-name wrapped-<year>`。
   - **已有静态站**：把这三个文件放进对应目录即可。
4. 部署完用 `curl -sI <网址>` 和 `curl -sI <网址>og.png` 确认都是 200，再把网址告诉用户。

## 卡片一览

| id | 内容 | 数据来源 |
|---|---|---|
| cover | 年份 + 全年活跃热力图 | 所有源合并 |
| numbers | 六格总账 | 所有源 |
| ai | token 总量、prompt 数、口头禅、最长会话 | Claude Code / Pi / Codex |
| attitude | 谢谢 vs 发火、请、夸奖、最长 prompt | prompt 文本（只做计数） |
| review | 年度绩效考评表：五项评级按固定规则从统计算出，红章按谢谢/发火比例 | prompt + git（+ WakaTime） |
| lines | AI 写了多少新增代码 | WakaTime |
| models | 模型换代、各模型 token | Claude stats / Pi |
| tools | 今年新装的 AI coding 工具 | 本机目录 |
| sumi | 多 agent 协作 | Sumi |
| code | 星期×小时热力图、月度 commit、连续提交、高频词 | git |
| night | 凌晨 commit、最晚一次 | git |
| projects | 年度项目 Top 5 | git + prompt + WakaTime |
| graveyard | 开坑王：新建仓库与它们的寿命 | GitHub + git |
| marathon | 最拼的一天 | WakaTime（没有就用 git 时间跨度） |
| holidays | 法定假日还在线（目前内置中国 2025–2027） | git + prompt |
| months | 十二个月回放 | 所有源 |
| web | 浏览分类、Top 站点、每天第一个网站 | Chromium / Firefox |
| games | Steam | Steam |
| persona / end | 年度人设、结尾 | 文案 |

## 加新数据源或新卡片

1. 在 `etl/extract.py` 里加一个函数，产出 `raw/<name>.json`，然后注册到 `SOURCES`。
2. 在 `etl/metrics.py` 里聚合到 `M["<name>"]`。在 `has` 里写清楚出卡条件。分享版需要隐藏的内容在 `redact()` 里处理。
3. 在 `web/app.js` 的 `CARDS` 里加模板。文案的键加进 `etl/copy.py` 的 `KEYS`。
