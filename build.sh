#!/bin/sh
# metrics -> PNG per card + long poster + single-file HTML, for both versions.
# Usage: ./build.sh            all cards
#        ./build.sh ai night   only these cards (quick iteration)
set -e
cd "$(dirname "$0")"
python3 etl/metrics.py
for v in internal public; do printf 'window.DATA=' > out/data.$v.js; cat out/metrics.$v.json >> out/data.$v.js; done

CH="${CHROME:-}"
for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "/Applications/Chromium.app/Contents/MacOS/Chromium" \
         "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" google-chrome chromium chromium-browser; do
  [ -n "$CH" ] && break
  if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then CH="$c"; fi
done
[ -z "$CH" ] && { echo "no Chrome/Chromium found; set CHROME=/path/to/chrome" >&2; exit 1; }

PROF="${TMPDIR:-/tmp}/wrapped-chrome-profile"
# Chrome sometimes exits non-zero on teardown after writing the file; only fail if no screenshot was written
shot() { rm -f "$2"; "$CH" --headless=new --user-data-dir="$PROF" --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --virtual-time-budget=4000 --window-size="$1" --screenshot="$2" "$3" >/dev/null 2>&1 || [ -s "$2" ] || { echo "screenshot failed: $3" >&2; exit 1; }; }

CARDS=$(python3 -c "import json;print(' '.join(json.load(open('out/metrics.internal.json'))['cards']))")
[ $# -gt 0 ] && CARDS="$*"
N=$(python3 -c "import json;print(len(json.load(open('out/metrics.internal.json'))['cards']))")
H=$(( 470 + (N + 1) / 2 * 963 + 60 ))   # poster: header + rows of half-size cards
mkdir -p out/png
for v in internal public; do
  for id in $CARDS; do shot 1080,1920 "$PWD/out/png/$v-$id.png" "file://$PWD/web/index.html?v=$v&card=$id"; done
  [ $# -eq 0 ] && shot 1080,$H "$PWD/out/png/$v-poster.png" "file://$PWD/web/index.html?v=$v&poster=1"
  if [ $v = public ] && [ $# -eq 0 ]; then  # square-ish share images for X/Weibo grids + link-preview image
    rm -f out/png/share-*.png  # only cards that exist get a share image (night needs >= 10 late commits)
    for id in $(python3 -c "import json;c=json.load(open('out/metrics.public.json'))['cards'];print(' '.join(i for i in ('numbers','ai','night','persona') if i in c))"); do
      shot 1080,1350 "$PWD/out/png/share-$id.png" "file://$PWD/web/index.html?v=$v&share=$id"; done
    shot 1200,630 "$PWD/out/png/share-og.png" "file://$PWD/web/index.html?v=$v&share=og"
  fi
  python3 etl/bundle.py $v
done
echo "done: out/png/*.png  out/dist/*.html"
