<div align="center">

# wrapped

**A Spotify Wrapped for programmers, built from the data already on your laptop.**

AI coding agents · git · GitHub · browser · Steam · shell · WakaTime · Sumi

[Live demo](https://songjian.li/wrapped/2026/) · [Compare with someone](https://songjian.li/wrapped/compare/) · [中文](README.zh-CN.md)

<img src="docs/hero.jpg" alt="Four share images: the year in numbers, tokens, late-night commits, persona" width="100%">

</div>

How many tokens you burned this year. How many times you said thanks to the AI, and how many times you told it it was wrong (the demo: 7 vs 213). What you were committing at 4:59 am. How many repos you started in November and never touched again.

`wrapped` reads all of that from your own machine and turns it into a deck of cards you can post.

## Make yours

Send this to Claude Code, Codex, or any coding agent:

> Make my annual report with https://github.com/abcdlsj/wrapped

The agent reads [`AGENT.md`](AGENT.md) and does the rest: finds your data, extracts it, writes the jokes, renders the cards, and checks its own output. When it isn't sure about something (is this repo work or personal?) it proposes a default and you answer in one line. Data sources you don't have are skipped.

> The cards are in Chinese for now. English cards are next on the list.

## What you get

- **20 cards** at 1080×1920. Phone wallpaper-sized, made for Instagram stories, Xiaohongshu, WeChat moments.
- **A single HTML file** that works offline. One card per screen on phones (swipe), arrow keys on desktop.
- **4 share images** at 1080×1350 and a "Share to X" button. On phones it hands all 4 images to the X app through the system share sheet. On desktop it opens the composer and downloads the images for you to drag in.
- **A long poster** with every card in two columns.
- **Two versions.** The internal one has everything and is for you. The public one is redacted and safe to post.

<img src="docs/cards.jpg" alt="Some of the cards: cover, attitude, performance review, AI-written lines, repo graveyard, longest day, twelve months, the end" width="100%">

Some of the cards:

| Card | What's on it |
|---|---|
| You and AI | Tokens burned, prompts sent, your most-typed word, tokens converted into copies of Wikipedia |
| Attitude | Thanks vs "that's wrong", please, praise, your longest prompt |
| Performance review | A deadpan HR form from your AI coworkers, graded on your stats, with a red stamp |
| Who writes the code | Share of new lines written by AI (WakaTime), and how much you only deleted |
| Night owl | Commits between midnight and 5 am, your latest one |
| Graveyard | Repos you created this year and how long each one lived, on tombstones |
| Longest day | The day you didn't log off |
| Holidays | Public holidays you spent online (China 2025–2027 built in) |

Cards for missing data sources are hidden. The full list is in [`AGENT.md`](AGENT.md).

## Compare

Drop two public `metrics.public.json` files (or two public HTML reports) into [the compare page](https://songjian.li/wrapped/compare/) to get a 1v1: who leaned on AI harder, who stayed up later, who abandoned more repos. Everything runs in your browser. Nothing is uploaded.

## Privacy

- **Read-only.** Nothing on your machine is modified. Databases are copied before they're read.
- **Your data stays local**, with two exceptions: the WakaTime API (only if you have a token), and the LLM that writes the jokes, which only sees aggregated numbers. It never sees your prompts, URLs, or commit messages.
- **The public version** keeps real names only for public GitHub repos. Private repos become "secret project A", work repos become "work project A", company intranet domains collapse into one line, and commit messages are dropped.
- **No made-up numbers.** Every number on a card comes from the stats. `copy.py apply` flags any number in the jokes it can't find in the data.

Skim the public version once before you post it anyway.

## Run it yourself

Python ≥ 3.9 (standard library only), git, and Chrome, Chromium or Edge. `gh` is optional and adds GitHub repo stats.

```sh
git clone https://github.com/abcdlsj/wrapped && cd wrapped
python3 etl/init.py                   # detects your emails, employer, browsers -> config.json
python3 etl/extract.py                # read-only extraction
python3 etl/wakatime.py               # optional, needs a WakaTime token
python3 etl/metrics.py
python3 etl/copy.py prompt internal   # writes the joke-writing prompt; give it to any LLM -> out/copy.internal.json
python3 etl/copy.py apply internal    # checks the numbers; repeat both steps with "public"
./build.sh                            # renders everything into out/
```

Skip the copy steps and the cards use built-in defaults.

| Output | |
|---|---|
| `out/dist/wrapped-<year>-public.html` | Public single-file page with the share button |
| `out/dist/wrapped-<year>-internal.html` | Internal version. Keep it to yourself |
| `out/png/<v>-<card>.png`, `out/png/<v>-poster.png` | Card images and the long poster |
| `out/png/share-*.png`, `out/dist/og.png` | Share images and the link preview |
| `out/dist/metrics.public.json` | Redacted stats, for the compare page |

## Put it on your site

The public page is one self-contained file. Rename it to `index.html` and upload it with `og.png` next to it. Optional settings in `config.json`:

```json
"site_url": "https://example.com/wrapped/2026/",
"favicon": "/favicon.svg",
"back_link": {"label": "← example.com", "href": "/"},
"compare_url": "https://songjian.li/wrapped/compare/",
"credit": true
```

`site_url` makes the link preview work on X and adds a canonical link. `credit: false` removes the repo link from the share text and the "make your own" button.

## Layout

```
etl/init.py       detect sources, write config.json
etl/extract.py    each source -> raw/*.json
etl/wakatime.py   optional
etl/metrics.py    stats + redaction -> out/metrics.{internal,public}.json
etl/copy.py       joke prompt, number check, compile
etl/bundle.py     single-file HTML with share images inlined
web/              card and share-image templates (app.js), styles
build.sh          renders PNGs, poster, share images, HTML
AGENT.md          the playbook for agents
```

Adding a data source or a card: see the end of [`AGENT.md`](AGENT.md).
