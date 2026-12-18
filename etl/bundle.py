"""Inline css + data + copy + app into one self-contained HTML: out/dist/wrapped-<year>-<v>.html"""
import json, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
v = sys.argv[1]
rd = lambda p: open(os.path.join(R, p)).read() if os.path.exists(os.path.join(R, p)) else ""
M = json.load(open(os.path.join(R, "out", f"metrics.{v}.json")))
safe = lambda s: s.replace("</script", "<\\/script")
html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#0b0a14">
<title>{M['user']} · {M['year']} Wrapped</title><style>{rd("web/style.css")}</style></head><body><main class="deck"></main>
<script>{safe(rd(f"out/data.{v}.js"))}</script><script>{safe(rd(f"out/copy.{v}.js"))}</script><script>{safe(rd("web/app.js"))}</script></body></html>"""
os.makedirs(os.path.join(R, "out", "dist"), exist_ok=True)
p = os.path.join(R, "out", "dist", f"wrapped-{M['year']}-{v}.html")
open(p, "w").write(html)
print(p)
