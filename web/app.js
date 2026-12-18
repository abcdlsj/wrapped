// Renders the deck from window.DATA (out/metrics.<v>.json) and window.COPY (out/copy.<v>.js, optional).
// URL params: ?card=<id> one card at 1080x1920 (screenshots) · ?poster=1 two-column long image
const D = window.DATA, COPY = window.COPY || {};
const Y = D.year;
const $ = (s, r = document) => r.querySelector(s);
const fmt = n => Number(n).toLocaleString("en-US");
const esc = s => String(s ?? "").replace(/[&<>"]/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
const c = (k, dflt = "") => COPY[k] ?? dflt;
const md = s => { const [m, d] = s.split("-").slice(-2).map(Number); return `${m} 月 ${d} 日`; };
const yi = n => n >= 1e8 ? Math.round(n / 1e8) : (n / 1e4).toFixed(0);
const yiUnit = n => n >= 1e8 ? "亿" : "万";
const MONTHS = Array.from({ length: 12 }, (_, i) => `${i + 1}月`);
const ORDER = D.cards;
const IDX = Object.fromEntries(ORDER.map((id, i) => [id, i + 1]));
const foot = id => `<div class="foot" style="margin-top:56px;position:relative"><span>${String(IDX[id]).padStart(2, "0")} / ${ORDER.length}</span><span>${esc(D.user)} · ${Y} Wrapped</span></div>`;
const stat = (num, label, size = 130) => `<div><div class="big" style="font-size:${size}px">${num}</div><div class="small" style="opacity:.85;margin-top:8px">${label}</div></div>`;
const lookup = arr => Object.fromEntries((arr || []).map(([k, v]) => [k, v]));
const chipRow = (items, style = "") => `<div style="display:flex;flex-wrap:wrap">${items.map(t => `<span class="chip" style="${style}">${esc(t)}</span>`).join("")}</div>`;

// token count -> something people can picture (≈1.5 tokens per Chinese character, ≈0.75 English words per token)
function tokenEq(n) {
  if (!n) return "";
  const units = [["英文维基百科（约 45 亿词）", 6e9], ["《三体》三部曲（约 88 万字）", 1.32e6], ["《小王子》（约 2 万词）", 2.7e4]];
  const [name, size] = units.find(([, s]) => n / s >= 3) || units[units.length - 1];
  const k = n / size;
  return `差不多是 ${k >= 100 ? fmt(Math.round(k)) : k.toFixed(1)} 遍${name}`;
}

// shrink long persona names so they stay on one line (CJK ≈ 1em, latin/digits ≈ .55em; 900px usable)
const personaSize = max => {
  const t = String(COPY.persona_name || "AI 包工头").replace(/<[^>]+>/g, "");
  const w = [...t].reduce((n, ch) => n + (/[\u0000-\u024f]/.test(ch) ? .55 : 1), 0);
  return Math.min(max, Math.floor(900 / Math.max(1, w)));
};

function heat(cal, ramp, empty) {
  const pad = (new Date(cal[0][0] + "T00:00:00").getDay() + 6) % 7; // Monday first
  const vals = cal.map(d => d[1]).filter(v => v > 0).sort((a, b) => a - b);
  const q = p => vals[Math.floor(p * (vals.length - 1))] ?? 0;
  const cuts = [q(.2), q(.45), q(.7), q(.9)]; // quantiles, so one crazy day doesn't flatten the rest
  const step = v => v <= 0 ? -1 : cuts.filter(x => v > x).length;
  let h = "";
  for (let i = 0; i < pad; i++) h += `<i style="visibility:hidden"></i>`;
  for (const [d, v] of cal) h += `<i data-tip="${d} · 活跃指数 ${v}" style="background:${step(v) < 0 ? empty : ramp[step(v)]}"></i>`;
  return `<div class="heat">${h}</div>`;
}

function bars(arr, color, hi = () => false, hiColor, labels, height = 360) {
  const max = Math.max(...arr, 1);
  return `<div class="bars" style="height:${height}px">${arr.map((v, i) =>
    `<div class="b" data-tip="${labels ? labels[i] : i + ":00"} · ${fmt(v)}" style="height:${Math.max(.6, v / max * 100)}%;background:${hi(i) ? hiColor : color}"></div>`).join("")}</div>`;
}

function hbars(rows, color, track, labelColor = "inherit") {
  const max = Math.max(...rows.map(r => r[1]), 1);
  return `<div style="display:flex;flex-direction:column;gap:26px">${rows.map(([l, v, t]) => `
    <div data-tip="${esc(l)} · ${esc(t)}">
      <div style="display:flex;justify-content:space-between;font:600 36px/1.2 var(--cn);color:${labelColor};margin-bottom:10px"><span>${esc(l)}</span><span class="mono" style="opacity:.8">${esc(t)}</span></div>
      <div style="height:26px;background:${track};border-radius:4px"><div style="height:100%;width:${Math.max(1.5, v / max * 100)}%;background:${color};border-radius:4px"></div></div>
    </div>`).join("")}</div>`;
}

// ------------------------------------------------------------------ cards
const CARDS = {
  cover() {
    const o = D.overview;
    return `<section class="card" style="background:var(--night);color:#fff">
      <div class="blob" style="width:760px;height:760px;right:-260px;top:-200px;background:var(--violet)"></div>
      <div class="blob" style="width:420px;height:420px;left:-140px;top:620px;background:var(--pink)"></div>
      <div class="kicker" style="color:var(--lime);position:relative"><span class="dot"></span>${esc(D.user)} · Wrapped</div>
      <div style="position:relative;margin-top:70px">
        <div class="huge" style="font-size:420px;color:var(--lime)">${Y}</div>
        <div class="h1" style="margin-top:36px">${c("cover_title", "这一年，<br>你和电脑<br>都没怎么睡。")}</div>
      </div>
      <div class="spacer"></div>
      <div style="position:relative">
        <div class="body" style="margin-bottom:34px">${c("cover_sub", `${o.days_so_far} 天里有 <b class="em">${o.active_days} 天</b> 在线。`)}</div>
        ${heat(D.calendar, ["#3d4a1a", "#6b8a1f", "#97c227", "#c6f432", "#eaff9a"], "rgba(255,255,255,.07)")}
        <div class="months">${MONTHS.map(m => `<span>${m}</span>`).join("")}</div>
      </div>
      <div class="foot" style="margin-top:60px;position:relative"><span>01 / ${ORDER.length}</span><span>往下翻 ↓</span></div>
    </section>`;
  },

  numbers() {
    const t = [[D.overview.active_days, "天在线", `全年 ${D.overview.days_so_far} 天`, "var(--lime)"]];
    if (D.git) t.push([fmt(D.git.commits), "次 commit", `分布在 ${D.git.repos} 个仓库`, "var(--pink)"]);
    if (D.ai.prompts_total) t.push([fmt(D.ai.prompts_total), "条 prompt", "发给各家 AI coding 工具", "var(--sky)"]);
    if (D.ai.tokens_total) t.push([yi(D.ai.tokens_total) + `<span class=unit>${yiUnit(D.ai.tokens_total)}</span>`, "token", "Claude Code + Pi 合计", "var(--orange)"]);
    if (D.waka) t.push([fmt(D.waka.hours), "小时写代码", "WakaTime 记录", "#ffe14d"]);
    else if (D.web) t.push([fmt(D.web.visits), "次打开网页", `${md(D.web.range[0])}起`, "#ffe14d"]);
    if (D.github) t.push([D.github.new_repos, "个新仓库", "GitHub 上今年新建，不含 fork", "#b9a8ff"]);
    else if (D.git) t.push([D.git.streak.days, "天连续提交", "最长纪录", "#b9a8ff"]);
    return `<section class="card" style="background:var(--paper)">
      <div class="kicker"><span class="dot"></span>一年的数字</div>
      <div class="h1" style="margin-top:50px">${c("numbers_title", "先看个总账")}</div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:70px">
        ${t.slice(0, 6).map(([n, u, s, bg]) => `<div style="background:${bg};border-radius:36px;padding:40px 40px 36px;min-height:300px;display:flex;flex-direction:column;justify-content:space-between">
          <div class="big" style="font-size:128px">${n}</div>
          <div><div style="font:600 40px/1.2 var(--cn)">${u}</div><div class="small" style="margin-top:6px">${s}</div></div></div>`).join("")}
      </div>
      <div class="spacer"></div>
      <div class="body">${c("numbers_punch")}</div>
      ${foot("numbers")}
    </section>`;
  },

  ai() {
    const a = D.ai, w = a.words[0];
    const s = [stat(fmt(a.prompts_total), [a.claude_prompts && `Claude ${fmt(a.claude_prompts)}`, a.pi_prompts && `Pi ${fmt(a.pi_prompts)}`, a.codex_prompts && `Codex ${fmt(a.codex_prompts)}`].filter(Boolean).join("，") + " 条 prompt")];
    if (w) s.push(stat(fmt(w[1]), `次说「${esc(w[0])}」，你的头号口头禅`));
    if (a.longest_session) s.push(stat(fmt(a.longest_session.messages), `条消息，${md(a.longest_session.date)}那场最长的对话`));
    else s.push(stat(fmt(a.late_night_prompts), "条 prompt 发在凌晨 0–5 点"));
    s.push(a.pi_tool_calls ? stat(fmt(a.pi_tool_calls), "次工具调用，只算 Pi") : stat(fmt(a.prompt_avg_len), "字，平均每条 prompt"));
    const tok = a.tokens_total > 0; // no token data (e.g. Codex only): lead with the prompt count instead of "0 万"
    if (!tok) s.shift();
    return `<section class="card" style="background:var(--lime)">
      <div class="ticker" style="top:930px">${tok ? "TOKENS TOKENS TOKENS TOKENS" : "PROMPTS PROMPTS PROMPTS"}</div>
      <div class="ticker" style="top:1050px;left:-200px">${tok ? "TOKENS TOKENS TOKENS TOKENS" : "PROMPTS PROMPTS PROMPTS"}</div>
      <div class="kicker"><span class="dot"></span>你和 AI</div>
      <div class="h2" style="margin-top:60px">${tok ? c("ai_lead", "今年你喂给 AI 的 token 一共有") : "今年你发给 AI 的 prompt 一共有"}</div>
      <div style="margin-top:30px;position:relative">${tok ? `<span class="huge" style="font-size:380px">${yi(a.tokens_total)}</span><span class="unit" style="font-size:96px">${yiUnit(a.tokens_total)}</span>`
        : `<span class="huge" style="font-size:380px">${fmt(a.prompts_total)}</span><span class="unit" style="font-size:96px">条</span>`}</div>
      <div class="body" style="margin-top:40px;max-width:880px;position:relative">${c("ai_punch", a.eq_santi ? `光是 Claude 回你的字，就够写 <b class="em" style="--hl:#fff">${a.eq_santi} 套《三体》</b>。` : "")}</div>
      ${tokenEq(a.tokens_total) ? `<div class="small" style="position:relative;margin-top:16px;opacity:.85">${tokenEq(a.tokens_total)}</div>` : ""}
      ${a.tokens_since && a.tokens_since > `${Y}-01-31` ? `<div class="small" style="position:relative;margin-top:16px">Claude 的 token 记录从 ${md(a.tokens_since)}开始，实际只多不少</div>` : ""}
      <div class="spacer"></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:44px 40px;border-top:4px solid var(--ink);padding-top:50px;position:relative">${s.join("")}</div>
      ${foot("ai")}
    </section>`;
  },

  attitude() {
    const t = D.attitude;
    return `<section class="card" style="background:#ffe14d">
      <div class="kicker"><span class="dot"></span>你对 AI 的态度</div>
      <div class="h1" style="margin-top:50px">${c("attitude_title", "AI 的心理阴影")}</div>
      <div style="display:grid;grid-template-columns:1fr auto 1fr;align-items:end;gap:20px;margin-top:80px">
        <div><div class="huge" style="font-size:300px">${fmt(t.thanks)}</div><div class="h2" style="font-size:52px;margin-top:16px">次「谢谢」</div></div>
        <div class="big" style="font-size:150px;opacity:.35;padding-bottom:60px">:</div>
        <div style="text-align:right"><div class="huge" style="font-size:300px;color:#e3242b">${fmt(t.angry)}</div><div class="h2" style="font-size:52px;margin-top:16px">次「不对 / 不行」</div></div>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:44px 40px;margin-top:110px;border-top:4px solid var(--ink);padding-top:50px">
        ${stat(fmt(t.please), "次说「请 / 麻烦」", 120)}
        ${stat(fmt(t.praise), "次夸它「牛 / 漂亮 / 完美」", 120)}
        ${stat(fmt(t.why), "次追问「为什么」", 120)}
        ${stat(t.longest_prompt >= 1e4 ? (t.longest_prompt / 1e4).toFixed(1) + "<span class=unit>万字</span>" : fmt(t.longest_prompt) + "<span class=unit>字</span>", "最长的一条 prompt", 120)}
      </div>
      <div class="small" style="margin-top:36px">${Math.round(t.zh_share * 100)}% 的 prompt 是中文 · 平均每条 ${t.avg_len} 字</div>
      <div class="spacer"></div>
      <div class="body">${c("attitude_punch")}</div>
      ${foot("attitude")}
    </section>`;
  },

  review() {
    // a deadpan "performance review" written by the AI colleagues; grades are fixed rules on the stats, not LLM output
    const t = D.attitude, g = D.git, a = D.ai, w = D.waka;
    const kind = t.angry > t.thanks * 3 ? 0 : t.thanks >= t.angry ? 2 : 1;
    const stamp = [["AI 觉醒那天", "建议先跑"], ["AI 觉醒以后", "留用察看"], ["AI 觉醒以后", "给你留把椅子"]][kind];
    const ratio = t.thanks / Math.max(1, t.thanks + t.angry), late = g.late_commits / Math.max(1, g.commits);
    const word = a.words && a.words[0];
    const rows = [
      ["沟通", `谢谢 ${fmt(t.thanks)} 次，「不对 / 不行」${fmt(t.angry)} 次${word ? `，「${esc(word[0])}」${fmt(word[1])} 次` : ""}`, ratio >= .5 ? "A" : ratio >= .2 ? "B" : ratio >= .05 ? "C" : "D"],
      ["作息", `凌晨 0–5 点提交 ${fmt(g.late_commits)} 次${g.latest_commit ? `，最晚 ${g.latest_commit.time.split(" ")[1]}` : ""}`, late > .1 ? "D" : late > .03 ? "C" : late > .01 ? "B" : "A"],
      ["需求描述", `平均每条 ${t.avg_len} 字，最长一条 ${fmt(t.longest_prompt)} 字`, t.avg_len < 20 ? "C" : t.longest_prompt > 2e4 ? "B" : "A"],
      w && w.ai_additions ? ["分工", `AI 新增 ${fmt(w.ai_additions)} 行，你净${w.human_deletions > w.human_additions ? `删 ${fmt(w.human_deletions - w.human_additions)}` : `加 ${fmt(w.human_additions - w.human_deletions)}`} 行`, w.human_deletions > w.human_additions ? "A" : "B"]
        : ["分工", `${fmt(g.commits)} 次 commit，AI 署名 ${fmt(g.ai_commits + (g.ai_coauthored || 0))} 次`, "B"],
      ["产出", `${fmt(g.commits)} 次 commit，${fmt(a.prompts_total)} 条 prompt`, g.commits > 5000 ? "A+" : g.commits > 1000 ? "A" : g.commits > 200 ? "B" : "C"],
    ];
    const tools = [a.claude_prompts && "Claude", a.pi_prompts && "Pi", a.codex_prompts && "Codex"].filter(Boolean).join("、") || "AI";
    const line = "border-bottom:2px solid #1a1a1a";
    return `<section class="card" style="background:#f4f1ea;color:#1a1a1a;font-family:var(--cn)">
      <div style="display:flex;justify-content:space-between;align-items:flex-end;${line};padding-bottom:28px">
        <div><div class="mono" style="font-size:26px;letter-spacing:.1em;opacity:.6">FORM HR-${Y} · 机密</div>
          <div style="font:700 84px/1.1 var(--cn);margin-top:18px">年度绩效考评表</div></div>
        <div class="mono" style="font-size:26px;text-align:right;opacity:.7;line-height:1.6">编号 ${String(g.commits).padStart(6, "0")}<br>${Y}.12</div>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;${line};font-size:34px;line-height:1.5">
        <div style="padding:24px 0;border-right:2px solid #1a1a1a">被考评人<br><b style="font-size:44px">${esc(D.user)}</b></div>
        <div style="padding:24px 0 24px 30px">考评人<br><b style="font-size:44px">${tools}</b></div>
      </div>
      <div style="display:grid;grid-template-columns:190px 1fr 120px;font-size:30px;${line};opacity:.6;padding:18px 0" class="mono"><span>项目</span><span>事实依据</span><span style="text-align:center">评级</span></div>
      ${rows.map(([k, v, r]) => `<div style="display:grid;grid-template-columns:190px 1fr 120px;align-items:center;${line};padding:30px 0">
        <b style="font-size:40px">${k}</b><span style="font-size:34px;line-height:1.45;padding-right:20px">${v}</span>
        <span style="font:800 76px/1 var(--disp);text-align:center;color:${r[0] === "D" ? "#d62a20" : "#1a1a1a"}">${r}</span></div>`).join("")}
      <div style="margin-top:44px;font-size:32px;opacity:.6">考评人评语</div>
      <div style="font:500 44px/1.5 var(--cn);margin-top:14px;max-width:540px;min-height:140px">${c("review_comment", ["建议对同事客气点，大家都有记忆。", "态度尚可，谢谢可以再多说几次。", "对同事很客气，这点我们都记着。"][kind])}</div>
      <div class="spacer"></div>
      <div style="position:absolute;right:80px;bottom:170px;width:330px;height:330px;border:9px solid #d62a20;border-radius:50%;color:#d62a20;
        display:flex;flex-direction:column;align-items:center;justify-content:center;transform:rotate(-14deg);opacity:.88;text-align:center">
        <div style="position:absolute;inset:14px;border:3px solid #d62a20;border-radius:50%"></div>
        <div style="font:700 34px/1.2 var(--cn)">${stamp[0]}</div>
        <div style="font:900 ${stamp[1].length > 4 ? 46 : 60}px/1.2 var(--cn);margin-top:10px">${stamp[1]}</div>
        <div class="mono" style="font-size:20px;margin-top:12px;letter-spacing:.1em">AI 人事部</div>
      </div>
      ${foot("review")}
    </section>`;
  },

  lines() {
    const w = D.waka, aiAdd = w.ai_additions || 0, hAdd = w.human_additions || 0, hDel = w.human_deletions || 0;
    const pct = (aiAdd / Math.max(1, aiAdd + hAdd) * 100).toFixed(1);
    return `<section class="card" style="background:var(--pink)">
      <div class="kicker"><span class="dot"></span>谁在写代码</div>
      <div class="h1" style="margin-top:50px">${c("lines_title", "代码是谁写的？")}</div>
      <div style="margin-top:60px"><span class="huge" style="font-size:340px">${pct}</span><span class="unit" style="font-size:110px">%</span></div>
      <div class="body" style="margin-top:30px">的新增代码出自 AI 之手（WakaTime 统计）</div>
      <div style="margin-top:80px">
        <div class="share" style="height:130px">
          <div data-tip="AI 新增 ${fmt(aiAdd)} 行" style="flex:${aiAdd};background:var(--ink)"></div>
          <div data-tip="你手写 ${fmt(hAdd)} 行" style="flex:${Math.max(hAdd, aiAdd * .012)};background:#fff"></div>
        </div>
        <div style="display:flex;justify-content:space-between;margin-top:22px;font:600 34px/1.3 var(--cn)">
          <span><i style="display:inline-block;width:22px;height:22px;background:var(--ink);border-radius:5px;margin-right:10px"></i>AI 新增 ${fmt(aiAdd)} 行</span>
          <span><i style="display:inline-block;width:22px;height:22px;background:#fff;border-radius:5px;margin-right:10px"></i>你 ${fmt(hAdd)} 行</span>
        </div>
      </div>
      ${hDel > hAdd ? `<div style="margin-top:80px;background:var(--ink);color:#fff;border-radius:32px;padding:44px 48px">
        <div class="kicker" style="font-size:26px;color:var(--pink)">但是</div>
        <div class="h2" style="font-size:54px;margin-top:20px">你亲手删掉了 <span style="color:var(--pink)">${fmt(hDel)}</span> 行</div>
        <div class="small" style="margin-top:12px;opacity:.8">比你亲手写的还多 ${fmt(hDel - hAdd)} 行</div></div>` : ""}
      <div class="spacer"></div>
      <div class="body">${c("lines_punch")}</div>
      ${foot("lines")}
    </section>`;
  },

  models() {
    const a = D.ai;
    const rows = a.models.slice(0, 7).map(m => [m.name, m.tokens, `${yi(m.tokens)} ${yiUnit(m.tokens)}`]);
    let chain = a.model_first_seen.map(x => x[0]).filter(n => /^Opus /.test(n));
    chain.sort((x, y) => parseFloat(x.slice(5)) - parseFloat(y.slice(5)));
    const chainLabel = chain.length >= 2 ? `今年用过 ${chain.length} 个版本的 Opus` : `今年用过 ${a.models.length} 个模型`;
    if (chain.length < 2) chain = a.model_first_seen.map(x => x[0]).slice(-6);
    return `<section class="card" style="background:var(--violet);color:#fff">
      <div class="blob" style="width:520px;height:520px;right:-200px;bottom:-160px;background:#7c63ff"></div>
      <div class="kicker" style="color:var(--lime)"><span class="dot"></span>模型进化史</div>
      <div class="h1" style="margin-top:50px">${c("models_title", "换模型比换衣服还勤")}</div>
      <div style="margin-top:56px;display:flex;flex-wrap:wrap;align-items:center">
        ${chain.map((n, i) => `<span class="chip" style="border-color:var(--lime);color:${i === chain.length - 1 ? "var(--ink)" : "var(--lime)"};background:${i === chain.length - 1 ? "var(--lime)" : "transparent"}">${esc(n)}</span>${i < chain.length - 1 ? `<span style="font:600 34px var(--mono);margin:0 14px 18px 0;opacity:.7">→</span>` : ""}`).join("")}
      </div>
      <div class="small" style="opacity:.75;margin-top:6px">${chainLabel}</div>
      <div style="margin-top:70px;position:relative">
        <div class="small" style="margin-bottom:28px;opacity:.75">各模型 token 用量（含缓存读取）</div>
        ${hbars(rows, "var(--lime)", "rgba(255,255,255,.14)", "#fff")}
      </div>
      <div class="spacer"></div>
      ${a.tokens_pi ? `<div style="position:relative;display:grid;grid-template-columns:1fr 1fr;gap:40px">
        ${stat(yi(a.tokens_pi) + `<span class=unit>${yiUnit(a.tokens_pi)}</span>`, "token 跑在 Pi 上", 120)}
        ${stat("$" + Math.round(a.pi_cost_usd), "Pi 全年 API 花费", 120)}</div>` : ""}
      <div class="body" style="margin-top:40px;position:relative">${c("models_punch")}</div>
      ${foot("models")}
    </section>`;
  },

  tools() {
    const t = D.tools, n = t.new.length;
    return `<section class="card" style="background:var(--orange)">
      <div class="kicker"><span class="dot"></span>AI 工具收集</div>
      <div class="h1" style="margin-top:50px">${c("tools_title", "AI 工具收集癖")}</div>
      <div style="margin-top:40px"><span class="huge" style="font-size:300px">${n}</span><span class="unit" style="font-size:80px">个</span></div>
      <div class="body">今年新装的 AI coding 工具，平均 ${Math.round(D.overview.days_so_far / n)} 天一个</div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px 40px;margin-top:60px">
        ${t.new.slice(0, 24).map(([nm, d]) => `<div style="display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px solid rgba(13,13,13,.25);padding-bottom:10px">
          <span style="font:600 36px/1.2 var(--cn)">${esc(nm)}</span><span class="mono" style="font-size:26px;opacity:.7">${d.slice(5)}</span></div>`).join("")}
      </div>
      ${t.veterans.length ? `<div class="small" style="margin-top:30px">老将：${t.veterans.map(esc).join(" · ")}</div>` : ""}
      <div class="spacer"></div>
      <div class="body">${c("tools_punch")}</div>
      ${foot("tools")}
    </section>`;
  },

  sumi() {
    const s = D.sumi, ratio = (s.agent_msgs / Math.max(1, s.human_msgs)).toFixed(1);
    return `<section class="card" style="background:var(--sky)">
      <div class="kicker"><span class="dot"></span>我的 AI 同事</div>
      <div class="h1" style="margin-top:50px">${c("sumi_title", "你开了家 AI 公司")}</div>
      <div style="margin-top:40px"><span class="huge" style="font-size:300px">${s.agents}</span><span class="unit" style="font-size:80px">位 agent</span></div>
      <div class="body">在 Sumi 里上班，入职 ${s.days} 天</div>
      <div style="margin-top:50px">${chipRow(s.agent_names.slice(0, 24), "background:#fff;border-color:#fff")}</div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:44px 40px;margin-top:50px;border-top:4px solid var(--ink);padding-top:50px">
        ${stat(fmt(s.agent_msgs), `条消息是 AI 同事发的，是你的 ${ratio} 倍`, 120)}
        ${stat(s.tasks_done, "个任务做完了", 120)}
        ${stat(s.artifacts, "份文档（artifact）", 120)}
        ${stat(s.spaces.length, `个空间：${s.spaces.map(esc).join(" / ")}`, 120)}
      </div>
      <div class="spacer"></div>
      <div class="body">${c("sumi_punch")}</div>
      ${foot("sumi")}
    </section>`;
  },

  code() {
    const g = D.git, wh = g.week_hour, max = Math.max(...wh.flat(), 1);
    const ramp = ["#ece6ff", "#c9bbff", "#a08bff", "#7a5cff", "#5b3df5", "#3a1fc4"];
    const cell = v => v === 0 ? "rgba(13,13,13,.06)" : ramp[Math.min(5, Math.floor(Math.sqrt(v / max) * 6))];
    const WD = "一二三四五六日";
    const conv = lookup(g.conv), fix = conv.fix || 0, feat = conv.feat || 0;
    const third = fix && feat ? stat(fmt(Math.abs(fix - feat)), fix > feat ? "fix 比 feat<br>多出来的次数" : "feat 比 fix<br>多出来的次数", 110)
      : stat(Math.round(g.weekend_share * 100) + "<span class=unit>%</span>", "的 commit<br>发生在周末", 110);
    return `<section class="card" style="background:var(--paper)">
      <div class="kicker"><span class="dot"></span>代码节奏</div>
      <div class="h1" style="margin-top:50px">${c("code_title", "你的打卡表")}</div>
      <div style="margin-top:56px">
        <div class="small" style="margin-bottom:20px">按星期 × 小时的 commit 数</div>
        <div style="display:grid;grid-template-columns:50px repeat(24,1fr);gap:4px;align-items:center">
          ${wh.map((row, d) => `<span style="font:600 26px var(--cn);opacity:.6">${WD[d]}</span>` +
            row.map((v, h) => `<i data-tip="周${WD[d]} ${h}:00 · ${v} 次" style="display:block;aspect-ratio:1;border-radius:4px;background:${cell(v)}"></i>`).join("")).join("")}
        </div>
        <div class="axis" style="padding-left:54px"><span>0 点</span><span>6</span><span>12</span><span>18</span><span>23 点</span></div>
      </div>
      <div style="margin-top:50px">
        <div class="small" style="margin-bottom:20px">每月 commit 数</div>
        ${bars(g.months, "var(--violet)", i => i === g.months.indexOf(Math.max(...g.months)), "var(--orange)", MONTHS, 220)}
        <div class="axis">${MONTHS.map(m => `<span>${m.replace("月", "")}</span>`).join("")}</div>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:30px;margin-top:56px">
        ${stat(g.streak.days, `天连续提交<br>${md(g.streak.from)}起`, 110)}
        ${stat(g.busiest_day[1], `次，单日最多<br>${md(g.busiest_day[0])}`, 110)}
        ${third}
      </div>
      ${g.words.length ? `<div style="margin-top:44px"><div class="small" style="margin-bottom:16px">commit 标题里最常出现的词</div>
        ${chipRow(g.words.slice(0, 8).map(([w, n]) => `${w} ×${n}`), "font-size:28px;padding:6px 20px;margin:0 10px 12px 0")}</div>` : ""}
      <div class="spacer"></div>
      <div class="body">${c("code_punch")}</div>
      ${foot("code")}
    </section>`;
  },

  night() {
    const g = D.git, lc = g.latest_commit;
    return `<section class="card" style="background:var(--night);color:#fff">
      <div class="blob" style="width:300px;height:300px;right:110px;top:150px;background:#ffe9a8;box-shadow:0 0 120px 40px rgba(255,233,168,.35)"></div>
      <div class="blob" style="width:300px;height:300px;right:40px;top:110px;background:var(--night)"></div>
      <div class="kicker" style="color:var(--sky)"><span class="dot"></span>夜猫子报告</div>
      <div class="h2" style="margin-top:60px;max-width:600px;position:relative">${c("night_lead", "凌晨 0 点到 5 点，<br>你提交了")}</div>
      <div style="margin-top:20px"><span class="huge" style="color:var(--sky)">${fmt(g.late_commits)}</span><span class="unit" style="font-size:90px">次</span></div>
      <div class="body" style="margin-top:36px;opacity:.9">${c("night_sub", `占全年 commit 的 ${Math.round(g.late_commits / g.commits * 100)}%。`)}</div>
      <div style="margin-top:80px;margin-bottom:60px">
        <div class="small" style="margin-bottom:24px;opacity:.7">每小时 commit 数（共 ${fmt(g.commits)} 次）</div>
        ${bars(g.hours, "rgba(255,255,255,.28)", i => i < 5, "var(--sky)")}
        <div class="axis"><span>0 点</span><span>6</span><span>12</span><span>18</span><span>23 点</span></div>
      </div>
      <div class="spacer"></div>
      <div style="border:3px solid rgba(255,255,255,.35);border-radius:28px;padding:40px 44px">
        <div class="kicker" style="font-size:26px;opacity:.7">最晚的一次</div>
        <div class="big" style="font-size:120px;margin-top:18px">${lc.time.split(" ")[1]}</div>
        <div class="body" style="font-size:34px;margin-top:10px;opacity:.85">${md(lc.time.split(" ")[0])} · ${esc(lc.repo)}${lc.subj ? `<br><span class="mono" style="font-size:28px;opacity:.75">${esc(lc.subj)}</span>` : ""}</div>
        <div class="small" style="margin-top:16px">${c("night_latest", "再晚一点，就算早起了。")}</div>
      </div>
      ${foot("night")}
    </section>`;
  },

  projects() {
    const P = lookup(D.ai.projects), W = lookup(D.waka?.projects), g = D.git;
    return `<section class="card" style="background:#111;color:#fff">
      <div class="kicker" style="color:var(--lime)"><span class="dot"></span>年度项目</div>
      <div class="h1" style="margin-top:50px">${c("projects_title", "今年的主线任务")}</div>
      <div class="rank" style="margin-top:90px;gap:56px">
        ${g.top_repos.slice(0, 5).map(([n, v], i) => `<div class="row" style="grid-template-columns:90px 1fr">
          <span class="n" style="color:${i === 0 ? "var(--lime)" : "rgba(255,255,255,.35)"}">${i + 1}</span>
          <div style="min-width:0"><div class="name" style="font-size:${i === 0 ? 76 : 56}px">${esc(n)}</div>
          <div class="small" style="margin-top:10px">${fmt(v)} commit${P[n] ? ` · ${fmt(P[n])} 条 prompt` : ""}${W[n] ? ` · ${W[n]} 小时` : ""}</div></div></div>`).join("")}
      </div>
      <div class="spacer"></div>
      ${g.fork_commits ? `<div class="body" style="font-size:36px;margin-bottom:24px">另有 ${fmt(g.fork_commits)} 次提交在 ${g.fork_repos} 个 fork 仓库里，不算进排名</div>` : ""}
      <div class="small" style="opacity:.6;margin-bottom:24px">按 commit 数排序；prompt 来自 AI coding 工具${D.waka ? "，小时来自 WakaTime" : ""}</div>
      <div class="body">${c("projects_punch")}</div>
      ${foot("projects")}
    </section>`;
  },

  graveyard() {
    const v = D.graveyard, pm = v.per_month;
    return `<section class="card" style="background:#1d1d1f;color:#f3f0e8">
      <div class="kicker" style="color:#9be15d"><span class="dot"></span>开坑王</div>
      <div class="h1" style="margin-top:50px">${c("graveyard_title", "坑开得比填得快")}</div>
      <div style="margin-top:40px"><span class="huge" style="font-size:300px">${v.new}</span><span class="unit" style="font-size:80px">个新坑</span></div>
      <div class="body" style="opacity:.9">今年在 GitHub 上新建的仓库，不含 fork。其中 <b class="em" style="--hl:#9be15d">${v.short} 个</b>不到一周就没再提交过</div>
      <div style="margin-top:56px">
        <div class="small" style="margin-bottom:18px">每月新建仓库数</div>
        ${bars(pm, "rgba(243,240,232,.3)", i => i === pm.indexOf(Math.max(...pm)), "#9be15d", MONTHS, 180)}
        <div class="axis">${MONTHS.map(m => `<span>${m.replace("月", "")}</span>`).join("")}</div>
      </div>
      <div class="small" style="margin:56px 0 22px">安息吧（活得最短的几个）</div>
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:22px">
        ${v.shortest.slice(0, 3).map(x => `<div style="background:#2c2c2f;border-radius:120px 120px 18px 18px;padding:46px 22px 30px;text-align:center">
          <div style="font:600 26px var(--mono);opacity:.5">R.I.P.</div>
          <div style="font:700 36px/1.2 var(--cn);margin:16px 0;word-break:break-all">${esc(x.name)}</div>
          <div class="small">生于 ${md(x.created)}<br>享年${x.days < 1 ? "不到一天" : ` ${Math.round(x.days)} 天`} · ${x.commits} 次提交</div></div>`).join("")}
      </div>
      ${v.longest[0] ? `<div class="small" style="margin-top:30px">最长寿：${esc(v.longest[0].name)}，从第一次到最后一次提交跨了 ${Math.round(v.longest[0].days)} 天</div>` : ""}
      <div class="spacer"></div>
      <div class="body">${c("graveyard_punch")}</div>
      ${foot("graveyard")}
    </section>`;
  },

  marathon() {
    const m = D.marathon;
    const pos = t => { const [h, mi] = t.split(":").map(Number); return (h * 60 + mi) / 1440 * 100; };
    const label = m.source === "wakatime" ? "WakaTime 记下的编码时长" : "从第一个到最后一个 commit 的跨度";
    return `<section class="card" style="background:#ff3b30;color:#fff">
      <div class="kicker"><span class="dot"></span>最拼的一天</div>
      <div class="h1" style="margin-top:50px">${c("marathon_title", "这一天，你没下线")}</div>
      <div style="margin-top:40px;"><span class="huge" style="font-size:400px">${m.hours}</span><span class="unit" style="font-size:96px">小时</span></div>
      <div class="body">${md(m.date)}，${label}</div>
      ${m.first ? `<div style="margin-top:80px">
        <div style="position:relative;height:90px;background:rgba(0,0,0,.2);border-radius:14px">
          <div style="position:absolute;left:${pos(m.first)}%;right:${100 - pos(m.last)}%;top:0;bottom:0;background:#fff;border-radius:14px"></div></div>
        <div style="display:flex;justify-content:space-between;margin-top:20px;font:600 32px/1.2 var(--mono)"><span>第一个 commit ${m.first}</span><span>最后一个 ${m.last}</span></div>
      </div>` : ""}
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:40px;margin-top:70px">${stat(m.commits, "个 commit", 120)}${stat(m.prompts, "条 prompt", 120)}</div>
      ${m.repos.length ? `<div class="small" style="margin-top:30px;opacity:.9">主要在：${m.repos.map(([n, k]) => `${esc(n)}（${k}）`).join(" · ")}</div>` : ""}
      ${m.top_month ? `<div style="margin-top:50px;background:rgba(0,0,0,.22);border-radius:28px;padding:36px 40px">
        <div style="font:600 40px/1.4 var(--cn)">${m.top_month} 月一共 ${m.top_month_hours} 小时；全年有 ${m.days_over_16h} 天超过 16 小时。</div></div>` : ""}
      <div class="spacer"></div>
      <div class="body">${c("marathon_punch")}</div>
      ${foot("marathon")}
    </section>`;
  },

  holidays() {
    const h = D.holidays, max = Math.max(...h.rows.map(r => r.commits + r.prompts), 1);
    return `<section class="card" style="background:#c4161c;color:#fff4d6">
      <div class="blob" style="width:520px;height:520px;right:-180px;top:-160px;background:#e0392f"></div>
      <div class="kicker" style="color:#ffd36b;position:relative"><span class="dot"></span>假期也在线</div>
      <div class="h1" style="margin-top:50px;position:relative">${c("holidays_title", "放假？那是什么")}</div>
      <div style="margin-top:40px;position:relative"><span class="huge" style="font-size:300px;color:#ffd36b">${h.online_days}</span><span class="unit" style="font-size:80px">/ ${h.total_days} 天</span></div>
      <div class="body" style="position:relative">法定假日里，你有这么多天在提交代码或者给 AI 发 prompt</div>
      <div style="margin-top:70px;display:flex;flex-direction:column;gap:30px;position:relative">
        ${h.rows.map(r => `<div data-tip="${r.name} · ${r.commits} commit · ${r.prompts} prompt">
          <div style="display:flex;justify-content:space-between;font:600 40px/1.2 var(--cn);margin-bottom:12px"><span>${r.name}</span>
          <span class="mono" style="font-size:30px;opacity:.9">${r.commits} commit · ${r.prompts} prompt</span></div>
          <div style="height:22px;background:rgba(255,255,255,.14);border-radius:4px"><div style="height:100%;width:${Math.max(1, (r.commits + r.prompts) / max * 100)}%;background:#ffd36b;border-radius:4px"></div></div></div>`).join("")}
      </div>
      <div class="spacer"></div>
      <div class="body" style="position:relative">${c("holidays_punch")}</div>
      ${foot("holidays")}
    </section>`;
  },

  months() {
    const act = D.overview.months_activity, max = Math.max(...act, 1), lines = COPY.months || [];
    return `<section class="card" style="background:var(--paper)">
      <div class="kicker"><span class="dot"></span>月度回放</div>
      <div class="h1" style="margin-top:40px;margin-bottom:70px">十二个月</div>
      <div style="display:flex;flex-direction:column;gap:34px">
        ${D.monthly.map((m, i) => `<div style="display:grid;grid-template-columns:110px 1fr;gap:24px;align-items:center" data-tip="${i + 1}月 · ${fmt(m.commits)} commit · ${fmt(m.prompts)} prompt">
          <span class="big" style="font-size:80px">${String(i + 1).padStart(2, "0")}</span>
          <div><div style="height:20px;width:${Math.max(3, act[i] / max * 100)}%;background:${act[i] === max ? "var(--orange)" : "var(--violet)"};border-radius:4px"></div>
          <div style="font:500 38px/1.3 var(--cn);margin-top:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${lines[i] || esc((m.top_repos[0] || ["—"])[0])}</div></div></div>`).join("")}
      </div>
      <div class="spacer"></div>
      <div class="small">条形长度是当月 commit 数加 prompt 数</div>
      ${foot("months")}
    </section>`;
  },

  web() {
    const w = D.web, pal = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#9085e9"];
    const main = w.categories.filter(x => x[0] !== "其他").slice(0, 6);
    const other = w.categories.reduce((s, x) => s + x[1], 0) - main.reduce((s, x) => s + x[1], 0);
    const segs = [...main.map((x, i) => [...x, pal[i]]), ...(other ? [["其他", other, "rgba(255,255,255,.25)"]] : [])];
    const total = segs.reduce((s, x) => s + x[1], 0);
    const fs = w.first_site[0];
    return `<section class="card" style="background:#14112b;color:#fff">
      <div class="kicker" style="color:var(--pink)"><span class="dot"></span>网上冲浪 · ${md(w.range[0])} 起</div>
      <div class="h1" style="margin-top:50px">${c("web_title", "你的浏览器很忙")}</div>
      <div style="margin-top:30px"><span class="huge" style="font-size:240px">${fmt(w.visits)}</span></div>
      <div class="body" style="opacity:.9">次打开网页，去了 ${fmt(w.sites)} 个网站</div>
      <div style="margin-top:44px">
        <div class="share" style="height:80px">${segs.map(([n, v, col]) => `<div data-tip="${n} · ${fmt(v)} 次 · ${(v / total * 100).toFixed(0)}%" style="flex:${v};background:${col}"></div>`).join("")}</div>
        <div class="legend" style="margin-top:28px;grid-template-columns:1fr 1fr 1fr">${segs.map(([n, v, col]) => `<span><i style="background:${col}"></i>${n} ${(v / total * 100).toFixed(0)}%</span>`).join("")}</div>
      </div>
      <div class="rank" style="margin-top:44px;gap:16px">
        ${w.top_sites.slice(0, 5).map(([n, v], i) => `<div class="row" style="grid-template-columns:70px 1fr auto"><span class="n" style="font-size:60px;color:${i === 0 ? "var(--pink)" : "rgba(255,255,255,.35)"}">${i + 1}</span><span class="name" style="font-size:44px">${esc(n)}</span><span class="v">${fmt(v)}</span></div>`).join("")}
      </div>
      ${fs ? `<div class="body" style="font-size:34px;margin-top:34px">早上第一个打开的网站：<b class="em" style="--hl:var(--pink)">${esc(fs[0])}</b> ${fs[1]} 天</div>` : ""}
      <div class="small" style="margin-top:20px">${w.bili_unique_videos ? `B 站看了 ${fmt(w.bili_unique_videos)} 个不同的视频；` : ""}打开 AI 网页 ${fmt(w.ai_chat_visits)} 次</div>
      <div class="spacer"></div>
      <div class="body">${c("web_punch")}</div>
      ${foot("web")}
    </section>`;
  },

  games() {
    const g = D.games, terms = (g.search_terms || []).slice(0, 6);
    return `<section class="card" style="background:#0e3b2e;color:#fff">
      <div class="blob" style="width:600px;height:600px;left:-220px;bottom:-240px;background:#145c44"></div>
      <div class="kicker" style="color:var(--lime);position:relative"><span class="dot"></span>下班以后</div>
      <div class="h1" style="margin-top:50px;position:relative">${c("games_title", "摸鱼也要认真")}</div>
      <div style="margin-top:40px;position:relative"><span class="huge" style="font-size:300px;color:var(--lime)">${fmt(g.top.hours)}</span><span class="unit" style="font-size:80px">小时</span></div>
      <div class="body" style="position:relative">${esc(g.top.name)} 的 Steam 累计时长（不只今年），约等于 ${Math.round(g.top.hours / 24)} 个整天</div>
      <div style="margin-top:60px;position:relative">
        <div class="small" style="margin-bottom:20px">今年打开过的 ${g.played} 款游戏（按累计时长）</div>
        <div style="display:flex;flex-wrap:wrap">${g.list.slice(0, 12).map(([n], i) => `<span class="chip" style="${i < 3 ? "background:var(--lime);color:var(--ink);border-color:var(--lime)" : "border-color:rgba(255,255,255,.4)"}">${esc(n)}</span>`).join("")}</div>
      </div>
      ${terms.length ? `<div style="margin-top:36px;position:relative"><div class="small" style="margin-bottom:20px">搜得最多的游戏</div>
        <div style="font:600 38px/1.6 var(--mono);color:var(--lime)">${terms.map(t => esc(t[0])).join(" / ")}</div></div>` : ""}
      <div class="spacer"></div>
      <div class="body" style="position:relative">${c("games_punch")}</div>
      ${foot("games")}
    </section>`;
  },

  persona() {
    const traits = COPY.persona_traits || [];
    return `<section class="card" style="background:linear-gradient(160deg,var(--violet) 0%,var(--pink) 70%,var(--orange) 100%);color:#fff">
      <div class="kicker"><span class="dot"></span>年度人设</div>
      <div class="spacer"></div>
      <div class="small" style="opacity:.85;font-size:40px">${Y} 年的你是</div>
      <div style="font:800 ${personaSize(170)}px/1.05 var(--cn);letter-spacing:-.02em;margin-top:30px">${c("persona_name", "AI 包工头")}</div>
      <div class="body" style="margin-top:50px;max-width:880px">${c("persona_desc")}</div>
      <div style="margin-top:60px;display:flex;flex-wrap:wrap">${traits.map(t => `<span class="chip" style="background:#fff;color:var(--ink);border-color:#fff;font-size:40px;padding:14px 34px">${t}</span>`).join("")}</div>
      <div class="spacer"></div>
      ${foot("persona")}
    </section>`;
  },

  end() {
    const o = D.overview, lines = [`${o.active_days} 天在线`];
    if (D.git) lines.push(`${fmt(D.git.commits)} 次 commit`);
    if (D.ai.tokens_total) lines.push(`${yi(D.ai.tokens_total)} ${yiUnit(D.ai.tokens_total)} token`);
    if (D.sumi) lines.push(`${D.sumi.agents} 位 AI 同事`);
    if (D.tools.new.length) lines.push(`${D.tools.new.length} 个新 AI 工具`);
    return `<section class="card" style="background:var(--night);color:#fff">
      <div class="blob" style="width:900px;height:900px;left:-300px;top:-300px;background:var(--violet);opacity:.6"></div>
      <div class="kicker" style="color:var(--lime);position:relative"><span class="dot"></span>That's a wrap</div>
      <div class="h1" style="margin-top:80px;position:relative;font-size:110px">${c("end_title", `${Y} 就到这`)}</div>
      <div class="body" style="margin-top:50px;position:relative;max-width:880px">${c("end_line")}</div>
      <div class="spacer"></div>
      <div style="position:relative;font:600 40px/1.9 var(--mono)">${lines.map(l => `<div>${l}</div>`).join("")}</div>
      <div style="position:relative;margin-top:80px;display:flex;justify-content:space-between;align-items:flex-end">
        <div><div class="big" style="font-size:150px;color:var(--lime)">${Y + 1}</div><div class="small">下一年，见。</div></div>
        <div class="mono" style="font-size:30px;text-align:right;opacity:.75">@${esc(D.user)}<br>github.com/abcdlsj/wrapped</div>
      </div>
      <div class="mine" style="position:relative;margin-top:50px;display:none">
        <button class="copy-prompt" style="width:100%;border:0;border-radius:28px;background:var(--lime);color:var(--ink);padding:34px 40px;font:700 40px/1.3 var(--cn);text-align:left;cursor:pointer">
          我也想要一份 →<div style="font:500 28px/1.5 var(--mono);opacity:.7;margin-top:10px">点一下复制，发给 Claude Code / Codex</div></button>
        <a class="vs" style="display:none;margin-top:22px;border:3px solid rgba(255,255,255,.45);border-radius:28px;padding:26px 40px;color:#fff;text-decoration:none;font:700 36px/1.3 var(--cn)">跑完了？和 ${esc(D.user)} 比一比 →</a>
      </div>
      ${foot("end")}
    </section>`;
  },
};

// ------------------------------------------------------------------ share images (1080x1350, X / Weibo grid friendly)
const sfoot = (n, dark = true) => `<div class="foot" style="position:relative;opacity:${dark ? .75 : .7}"><span>${n} / 4</span><span>@${esc(D.user)} · ${Y} Wrapped</span></div>`;
const SHARE = {
  numbers() {
    const o = D.overview, t = [[o.active_days, "天在线", "var(--lime)"]];
    if (D.git) t.push([fmt(D.git.commits), "次 commit", "var(--pink)"]);
    if (D.ai.prompts_total) t.push([fmt(D.ai.prompts_total), "条 prompt", "var(--sky)"]);
    if (D.ai.tokens_total) t.push([yi(D.ai.tokens_total) + `<span class=unit>${yiUnit(D.ai.tokens_total)}</span>`, "token", "var(--orange)"]);
    return `<section class="card sq" style="background:var(--night);color:#fff">
      <div class="blob" style="width:620px;height:620px;right:-240px;top:-240px;background:var(--violet)"></div>
      <div class="kicker" style="color:var(--lime);position:relative"><span class="dot"></span>${esc(D.user)} · Wrapped</div>
      <div class="huge" style="font-size:210px;color:var(--lime);margin-top:36px;position:relative">${Y}</div>
      <div class="h2" style="margin-top:28px;position:relative;font-size:52px">${c("cover_title", "年度报告")}</div>
      <div class="spacer"></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:24px">${t.slice(0, 4).map(([n, u, bg]) => `<div style="background:${bg};color:var(--ink);border-radius:32px;padding:30px 36px;height:220px;display:flex;flex-direction:column;justify-content:space-between">
        <div class="big" style="font-size:120px">${n}</div><div style="font:600 40px/1 var(--cn)">${u}</div></div>`).join("")}</div>
      <div style="height:56px"></div>${sfoot(1)}
    </section>`;
  },
  ai() {
    const a = D.ai, tok = a.tokens_total > 0;
    const [num, unit] = tok ? [yi(a.tokens_total), yiUnit(a.tokens_total)] : [fmt(a.prompts_total), "条"];
    return `<section class="card sq" style="background:var(--lime)">
      <div class="ticker" style="top:600px">${tok ? "TOKENS TOKENS TOKENS TOKENS" : "PROMPTS PROMPTS PROMPTS"}</div>
      <div class="ticker" style="top:720px;left:-200px">${tok ? "TOKENS TOKENS TOKENS TOKENS" : "PROMPTS PROMPTS PROMPTS"}</div>
      <div class="kicker"><span class="dot"></span>你和 AI</div>
      <div class="h2" style="margin-top:56px;position:relative">${tok ? c("ai_lead", "今年喂给 AI 的 token") : "今年发给 AI 的 prompt"}</div>
      <div style="margin-top:24px;position:relative"><span class="huge" style="font-size:400px">${num}</span><span class="unit" style="font-size:110px">${unit}</span></div>
      <div class="spacer"></div>
      <div class="body" style="position:relative;max-width:900px">${tok ? c("ai_punch", `${fmt(a.prompts_total)} 条 prompt`) : ""}</div>
      <div style="height:56px"></div>${sfoot(2, false)}
    </section>`;
  },
  night() {
    const g = D.git, lc = g.latest_commit;
    return `<section class="card sq" style="background:var(--night);color:#fff">
      <div class="blob" style="width:170px;height:170px;right:110px;top:56px;background:#ffe9a8;box-shadow:0 0 90px 30px rgba(255,233,168,.3)"></div>
      <div class="blob" style="width:170px;height:170px;right:66px;top:30px;background:var(--night)"></div>
      <div class="kicker" style="color:var(--sky)"><span class="dot"></span>夜猫子报告</div>
      <div class="h2" style="margin-top:70px;max-width:650px;font-size:60px">${c("night_lead", "凌晨 0 点到 5 点，<br>你提交了")}</div>
      <div style="margin-top:10px"><span class="huge" style="color:var(--sky);font-size:300px">${fmt(g.late_commits)}</span><span class="unit" style="font-size:90px">次</span></div>
      <div class="spacer"></div>
      ${bars(g.hours, "rgba(255,255,255,.28)", i => i < 5, "var(--sky)", null, 220)}
      <div class="axis"><span>0 点</span><span>6</span><span>12</span><span>18</span><span>23 点</span></div>
      <div class="body" style="margin-top:40px;font-size:38px">最晚一次 <b class="mono" style="color:var(--sky)">${lc.time.split(" ")[1]}</b> · ${md(lc.time.split(" ")[0])} · ${esc(lc.repo)}</div>
      <div style="height:48px"></div>${sfoot(3)}
    </section>`;
  },
  persona() {
    const traits = COPY.persona_traits || [];
    return `<section class="card sq" style="background:linear-gradient(160deg,var(--violet) 0%,var(--pink) 70%,var(--orange) 100%);color:#fff">
      <div class="kicker"><span class="dot"></span>年度人设</div>
      <div class="spacer"></div>
      <div class="small" style="opacity:.85;font-size:40px">${Y} 年的我是</div>
      <div style="font:800 ${personaSize(128)}px/1.05 var(--cn);letter-spacing:-.02em;margin-top:24px">${c("persona_name", "AI 包工头")}</div>
      <div class="body" style="margin-top:40px;max-width:900px">${c("persona_desc")}</div>
      <div style="margin-top:44px;display:flex;flex-wrap:wrap">${traits.map(t => `<span class="chip" style="background:#fff;color:var(--ink);border-color:#fff;font-size:36px;padding:12px 30px">${t}</span>`).join("")}</div>
      <div class="spacer"></div>${sfoot(4)}
    </section>`;
  },
  og() { // 1200x630 link-preview image
    const o = D.overview, nums = [[o.active_days, "天在线"]];
    if (D.git) nums.push([fmt(D.git.commits), "次 commit"]);
    if (D.ai.tokens_total) nums.push([yi(D.ai.tokens_total) + yiUnit(D.ai.tokens_total), "token"]);
    return `<section class="card og" style="background:var(--night);color:#fff">
      <div class="blob" style="width:520px;height:520px;right:-160px;top:-200px;background:var(--violet)"></div>
      <div class="blob" style="width:260px;height:260px;right:-80px;bottom:-150px;background:var(--pink)"></div>
      <div class="kicker" style="color:var(--lime);position:relative;font-size:28px"><span class="dot"></span>${esc(D.user)} · Wrapped</div>
      <div style="display:flex;align-items:flex-end;gap:40px;margin-top:30px;position:relative">
        <div class="huge" style="font-size:230px;color:var(--lime)">${Y}</div>
        <div style="font:800 64px/1.15 var(--cn);padding-bottom:16px">${c("persona_name", "年度报告")}</div></div>
      <div class="spacer"></div>
      <div style="display:flex;gap:64px;position:relative">${nums.map(([n, u]) => `<div><div class="big" style="font-size:84px">${n}</div><div class="small" style="font-size:28px;opacity:.8">${u}</div></div>`).join("")}</div>
    </section>`;
  },
};
const SHARE_IDS = ["numbers", "ai", "night", "persona"].filter(id => ORDER.includes(id));

// ------------------------------------------------------------------ mount
const qs = new URLSearchParams(location.search);
const want = qs.get("card"), poster = qs.get("poster"), shareId = qs.get("share");
document.title = `${D.user} · ${Y} Wrapped`;
const deck = $(".deck");
if (shareId) {
  document.body.classList.add("shot");
  deck.innerHTML = SHARE[shareId]();
} else if (want) {
  document.body.classList.add("shot");
  deck.innerHTML = CARDS[want]();
} else if (poster) {
  document.body.classList.add("poster");
  deck.innerHTML = `<header class="poster-head"><div class="kicker" style="color:var(--lime)"><span class="dot"></span>${esc(D.user)} · ${Y} Wrapped</div>
    <div class="huge" style="font-size:200px;color:#fff;margin-top:30px">${Y} 年度报告</div></header>` + ORDER.map(id => CARDS[id]()).join("");
} else {
  // viewer: every card in a full-screen slot, scaled to fit; snap scrolling + keyboard + dot nav
  document.documentElement.classList.add("view");
  document.body.classList.add("view");
  deck.innerHTML = ORDER.map((id, i) => `<div class="slot" id="s${i}"><div class="frame">${CARDS[id]()}</div></div>`).join("");
  const fit = () => {
    const mobile = innerWidth <= 640;
    const s = Math.min(innerWidth / 1080, innerHeight / 1920) * (mobile ? 1 : .94);
    document.documentElement.style.setProperty("--s", s);
  };
  fit(); addEventListener("resize", fit);
  const hud = document.createElement("nav"); hud.className = "hud";
  hud.innerHTML = ORDER.map((id, i) => `<button aria-label="${i + 1}" data-i="${i}"></button>`).join("");
  document.body.append(hud);
  const keys = document.createElement("div"); keys.className = "keys";
  keys.innerHTML = `<b>↑ ↓</b> / <b>空格</b> 翻页 · <b>Home</b> 回到封面`;
  document.body.append(keys);
  const slots = [...document.querySelectorAll(".slot")];
  let cur = 0;
  const go = i => { cur = Math.max(0, Math.min(slots.length - 1, i)); slots[cur].scrollIntoView({ behavior: "smooth" }); };
  hud.addEventListener("click", e => e.target.dataset.i && go(+e.target.dataset.i));
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    cur = slots.indexOf(e.target);
    hud.querySelectorAll("button").forEach((b, i) => b.classList.toggle("on", i === cur));
  }), { threshold: .6 });
  slots.forEach(s => io.observe(s));
  if (D.redacted) { // share button: public build only, so the internal page can never be posted by accident
    const plain = h => { const d = document.createElement("div"); d.innerHTML = h; return d.textContent.trim(); };
    const o = D.overview, nums = [`${o.active_days} 天在线`];
    if (D.git) nums.push(`${fmt(D.git.commits)} 次 commit`);
    if (D.ai.tokens_total) nums.push(`${yi(D.ai.tokens_total)} ${yiUnit(D.ai.tokens_total)} token`);
    const persona = plain(c("persona_name"));
    // written so it reads right whether the owner or a visitor presses the button
    const site = window.SITE || {};
    const text = `${D.user} 的 ${Y}${persona ? `：${persona}` : ""}\n${nums.join("，")}` +
      (site.credit === false ? "" : `\n\n想看自己的，丢给 agent 一句话就行：github.com/abcdlsj/wrapped`);
    const url = site.url || (/^https?:$/.test(location.protocol) ? location.origin + location.pathname : "");
    const intent = "https://x.com/intent/tweet?" + new URLSearchParams(url ? { text, url } : { text });
    // window.SHARE_IMGS: {id: dataURL}, inlined by etl/bundle.py. Phones get one native share sheet with all 4 images;
    // desktops get the images downloaded + the tweet composer (X's web intent can't carry images).
    const imgs = Object.entries(window.SHARE_IMGS || {});
    const touch = matchMedia("(pointer:coarse)").matches;
    let files = null;
    if (touch && imgs.length && navigator.canShare)
      Promise.all(imgs.map(([id, u]) => fetch(u).then(r => r.blob()).then(b => new File([b], `${Y}-wrapped-${id}.png`, { type: "image/png" }))))
        .then(fs => { if (navigator.canShare({ files: fs })) files = fs; }).catch(() => {});
    const btn = document.createElement("button"); btn.className = "tweet";
    btn.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>分享到 X${imgs.length ? `<small>${imgs.length} 图</small>` : ""}`;
    btn.addEventListener("click", () => {
      if (files) return navigator.share({ files, text: url ? `${text}\n${url}` : text }).catch(e => e.name === "AbortError" || open(intent, "_blank"));
      open(intent, "_blank", "noopener");
      imgs.forEach(([id, u], i) => setTimeout(() => {
        const a = document.createElement("a"); a.href = u; a.download = `${Y}-wrapped-${i + 1}-${id}.png`; a.click();
      }, i * 250));
      if (imgs.length) { btn.lastChild.textContent = "图已下载，拖进推文"; setTimeout(() => btn.lastChild.textContent = `${imgs.length} 图`, 4000); }
    });
    document.body.append(btn);
  }
  if ((window.SITE || {}).credit !== false) { // end card: copy the one-line prompt for visitors who want their own
    const ask = "按 https://github.com/abcdlsj/wrapped 给我生成一份年度报告。";
    document.querySelectorAll(".mine").forEach(el => el.style.display = "block");
    document.querySelectorAll(".copy-prompt").forEach(b => b.addEventListener("click", () => {
      const done = () => { b.firstChild.textContent = "复制好了，粘给你的 agent "; };
      (navigator.clipboard ? navigator.clipboard.writeText(ask) : Promise.reject()).then(done, () => prompt("复制这句话发给你的 agent：", ask));
    }));
  }
  const vs = (window.SITE || {}).compare_url; // optional 1v1 page, config.json "compare_url"
  if (vs) document.querySelectorAll(".vs").forEach(a => { a.href = vs; a.style.display = "block"; });
  const back = (window.SITE || {}).back_link; // optional "← home" link, config.json "back_link": {"label", "href"}
  if (back && back.href) {
    const a = document.createElement("a"); a.className = "back-home"; a.href = back.href; a.textContent = back.label || "←";
    document.body.append(a);
  }
  addEventListener("keydown", e => {
    if (["ArrowDown", "PageDown", " ", "j"].includes(e.key)) { e.preventDefault(); go(cur + 1); }
    if (["ArrowUp", "PageUp", "k"].includes(e.key)) { e.preventDefault(); go(cur - 1); }
    if (e.key === "Home") { e.preventDefault(); go(0); }
    if (e.key === "End") { e.preventDefault(); go(slots.length - 1); }
  });
}

// big numbers come from user data and can be longer than the layout expects: keep "number + unit" on one line, shrink to fit
document.querySelectorAll(".card span.huge").forEach(el => {
  const row = el.parentElement; row.style.whiteSpace = "nowrap";
  let px = parseFloat(getComputedStyle(el).fontSize);
  while (row.scrollWidth > row.clientWidth + 1 && px > 120) { px *= .94; el.style.fontSize = px + "px"; }
});

// tooltip: hover on desktop, tap on touch screens
const tip = document.createElement("div"); tip.id = "tip"; document.body.append(tip);
const showTip = (e, t) => { tip.style.opacity = t ? 1 : 0; if (t) { tip.textContent = t.dataset.tip; tip.style.left = Math.min(e.clientX + 14, innerWidth - 220) + "px"; tip.style.top = e.clientY + 14 + "px"; } };
addEventListener("mousemove", e => showTip(e, e.target.closest("[data-tip]")));
addEventListener("click", e => { const t = e.target.closest("[data-tip]"); showTip(e, t); if (t) setTimeout(() => tip.style.opacity = 0, 2200); });
