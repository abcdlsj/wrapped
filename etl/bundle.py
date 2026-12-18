"""Inline css + data + copy + app into one self-contained HTML: out/dist/wrapped-<year>-<v>.html"""
import json, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
v = sys.argv[1]
rd = lambda p: open(os.path.join(R, p)).read() if os.path.exists(os.path.join(R, p)) else ""
M = json.load(open(os.path.join(R, "out", f"metrics.{v}.json")))
safe = lambda s: s.replace("</script", "<\\/script")
# public build: inline the share images (out/png/share-*.png) so the share button works from the single file;
# copy the link-preview image next to the html. config.json "site_url" (optional) makes og:image absolute, which X needs.
share, meta, site_js = {}, "", {}
if v == "public":
    import base64, html as H, shutil
    ids = [i for i in ("numbers", "ai", "night", "persona") if i in M["cards"]]
    for i in ids:
        f = os.path.join(R, "out", "png", f"share-{i}.png")
        if os.path.exists(f): share[i] = "data:image/png;base64," + base64.b64encode(open(f, "rb").read()).decode()
    # optional site options in config.json, all public-only:
    #   site_url  "https://example.com/wrapped/2026/"  -> absolute og:image (X needs it) + canonical
    #   favicon   "/favicon.svg"
    #   back_link {"label": "← example.com", "href": "/"}
    #   credit    false  -> drop the repo link from the share text
    #   compare_url "/wrapped/compare/" -> "compare with me" link on the end card
    cfg = json.load(open(os.path.join(R, "config.json"))) if os.path.exists(os.path.join(R, "config.json")) else {}
    q = lambda x: H.escape(str(x), quote=True)
    site = (cfg.get("site_url") or "").rstrip("/")
    site_js = {"url": site + "/" if site else "", "credit": cfg.get("credit", True), "back_link": cfg.get("back_link"), "compare_url": cfg.get("compare_url")}
    if site: meta += f'<link rel="canonical" href="{q(site)}/"><meta property="og:url" content="{q(site)}/">'
    if cfg.get("favicon"): meta += f'<link rel="icon" href="{q(cfg["favicon"])}">'
    # redacted metrics next to the page, for compare / PK pages that load it in the browser
    os.makedirs(os.path.join(R, "out", "dist"), exist_ok=True)
    shutil.copy(os.path.join(R, "out", "metrics.public.json"), os.path.join(R, "out", "dist", "metrics.public.json"))
    og = os.path.join(R, "out", "png", "share-og.png")
    if os.path.exists(og):
        shutil.copy(og, os.path.join(R, "out", "dist", "og.png"))
        img = q(f"{site}/og.png" if site else "og.png")
        t = q(f"{M['user']} · {M['year']} Wrapped")
        meta += (f'<meta property="og:title" content="{t}"><meta property="og:type" content="website">'
                 f'<meta property="og:image" content="{img}"><meta name="twitter:card" content="summary_large_image">'
                 f'<meta name="twitter:title" content="{t}"><meta name="twitter:image" content="{img}">')
html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#0b0a14">
<title>{M['user']} · {M['year']} Wrapped</title>{meta}<style>{rd("web/style.css")}</style></head><body><main class="deck"></main>
<script>{safe(rd(f"out/data.{v}.js"))}</script><script>{safe(rd(f"out/copy.{v}.js"))}</script><script>window.SHARE_IMGS={json.dumps(share)};window.SITE={safe(json.dumps(site_js, ensure_ascii=False))}</script><script>{safe(rd("web/app.js"))}</script></body></html>"""
os.makedirs(os.path.join(R, "out", "dist"), exist_ok=True)
p = os.path.join(R, "out", "dist", f"wrapped-{M['year']}-{v}.html")
open(p, "w").write(html)
print(p)
