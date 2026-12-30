"""Figure 4 -- where Virginia has been built on since 1985.

Replaces the 3D conversion figure with the flat map the dashboard's Developed
Land tab leads with: the 1985 ground held back to a quiet plate, and on top of
it the land that has entered development since, by the year shown.

Three things are deliberate.

The basemap is Figure 3's, made the same way and from the same numbers, so
every map of Virginia on the page is one picture of the state. Everything but
the development layer is washed toward the plate, because here the subject is
the pink, not the cover underneath it.

The footprint is computed from the classification, not read from the dilated
m7_newdev frames the dashboard draws. Those frames spread each entrant over a
circle so a single pixel stays visible at dashboard scale; at article size that
same dilation puts far more of the state under color than was ever built on.
The fraction of each output pixel that converted is measured with a BOX
downsample and lifted by GAMMA, so the layer reads as "where development
happened" and never as an area.

The background is transparent: the figure sits on the article's own page color
rather than carrying a panel of its own.
"""
import base64
import io
import json
import math
import pathlib

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent / "assets"
(ROOT / "maps").mkdir(parents=True, exist_ok=True)   # a fresh checkout has no assets/maps yet
FRAMES = ROOT / "frames"
DATA = ROOT.parent / "datasets"
OUT = ROOT / "maps" / "12_v8_fig_newdev_map.html"

SNAPS = list(range(1985, 2026, 5))
WEST, SOUTH, EAST, NORTH = -83.9, 36.35, -75.15, 39.55
DEVRGB = (0x8A, 0x6F, 0x5C)

# The article's palette, the same constants Figures 3 and 4 use.
INK, DIM, RULE, HAIR, PLATE = "#222A24", "#656B62", "#861F41", "#DFDCD2", "#F3F1EA"
NEWDEV = "#B5527A"          # development, as the rest of the page draws it
COVER_LUT = {(0x23, 0x84, 0x43): "#2E7D5B",   # forest
             (0xE6, 0xC8, 0x4F): "#3E5FA3",   # farmland
             (0x8A, 0x6F, 0x5C): "#B5527A",   # developed
             (0xB8, 0xAA, 0x78): "#D9C23A",   # shrub and grass
             (0x55, 0xA8, 0xA2): "#2FA89B",   # wetland
             (0x47, 0x7B, 0xAC): "#3FBEDC",   # open water
             (0x96, 0x96, 0x96): "#D98FB4"}   # bare ground
HOLD = 0.82      # the ground is context here, so it goes further toward the plate
MUTE = 0.04
GAMMA = 0.55
DRAPE_W = 1100


def unmerc(a):
    """Rows from Web Mercator to plain lon/lat, nearest-neighbor."""
    m = lambda d: math.log(math.tan(math.pi / 4 + math.radians(d) / 2))
    mN, mS = m(NORTH), m(SOUTH)
    h = int(round(a.shape[0] * ((NORTH - SOUTH) / (EAST - WEST))
                  / (a.shape[0] / a.shape[1])))
    lat = NORTH - (np.arange(h) + 0.5) * (NORTH - SOUTH) / h
    v = (mN - np.array([m(x) for x in lat])) / (mN - mS) * a.shape[0]
    return a[np.clip(v.astype(int), 0, a.shape[0] - 1)]


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


print("  reading frames", flush=True)
c85 = unmerc(np.array(Image.open(FRAMES / "m5_cover_1985.png").convert("RGBA")))
H, W = c85.shape[:2]
rgb85, al85 = c85[:, :, :3], c85[:, :, 3]
inside85 = al85 > 40
dev85 = np.all(rgb85 == DEVRGB, axis=2) & inside85
HS = unmerc(np.array(Image.open(FRAMES / "m7_hillshade.png").convert("L"))).astype(float)


def _base85():
    out = rgb85.astype(float).copy()
    for src, dst in COVER_LUT.items():
        out[np.all(rgb85 == src, axis=2)] = hexrgb(dst)
    plate = np.array(hexrgb(PLATE), float)
    out[inside85] = out[inside85] * (1 - HOLD) + plate * HOLD
    return out


def _down(arr, mode):
    h = round(arr.shape[0] * DRAPE_W / arr.shape[1])
    if arr.ndim == 3:
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    else:
        im = Image.fromarray((arr * 255).astype(np.uint8), "L")
    im = im.resize((DRAPE_W, h), mode)
    return np.asarray(im, float) if arr.ndim == 3 else np.asarray(im, float) / 255.0


SHADE = np.clip(HS / 160.0, 0.58, 1.20)
_PLATE = np.array(hexrgb(PLATE), float)
BASE_DS = _down(np.clip(_base85() * SHADE[:, :, None], 0, 255), Image.Resampling.LANCZOS)
BASE_DS = BASE_DS * (1 - MUTE) + _PLATE * MUTE
SHADE_DS = _down(SHADE / 1.20, Image.Resampling.BOX) * 1.20
ALPHA_DS = _down(inside85.astype(float), Image.Resampling.BOX)


def frame(year):
    """The 1985 ground, with everything developed since the baseline on top."""
    cy = unmerc(np.array(Image.open(FRAMES / f"m5_cover_{year}.png").convert("RGBA")))
    rgb = cy[:, :, :3]
    # Land developed by this year that was not developed in 1985: the
    # cumulative footprint, which is what the dashboard's first map shows.
    entered = np.all(rgb == DEVRGB, axis=2) & inside85 & (~dev85)
    w = np.clip(_down(entered.astype(float), Image.Resampling.BOX), 0, 1) ** GAMMA
    lit = np.clip(np.array(hexrgb(NEWDEV), float)[None, None, :] * SHADE_DS[:, :, None], 0, 255)
    lit = lit * (1 - MUTE) + _PLATE * MUTE
    out = BASE_DS * (1 - w[:, :, None]) + lit * w[:, :, None]
    al = (np.clip(ALPHA_DS, 0, 1) * 255).astype(np.uint8)
    im = Image.fromarray(np.dstack([np.clip(out, 0, 255).astype(np.uint8), al]), "RGBA")
    im = im.quantize(colors=64, method=Image.FASTOCTREE)
    buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
    return ("data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
            len(buf.getvalue()))


GROUND, gsz = {}, 0
for y in SNAPS:
    GROUND[y], n = frame(y); gsz += n
print(f"  {len(SNAPS)} frames, {gsz // 1024} KB", flush=True)

# Statewide cumulative acres, summed from the same per-county checkpoints the
# headline series uses, so the figure and the prose cannot drift apart.
CACHE = ROOT / "_checkpoints"
acres = {}
for y in SNAPS:
    f = CACHE / "cumulative_annual" / f"{y}.json"
    rows = json.loads(f.read_text())["cum_src"]
    acres[y] = sum(sum(v) for v in rows.values())

PAY = json.dumps({"snaps": SNAPS, "ground": GROUND,
                  "acres": [round(acres.get(y, 0)) for y in SNAPS]},
                 separators=(",", ":"))

html = f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Where Virginia has been built on</title>
<style>
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:transparent;
  font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}}
.fig{{position:relative;background:transparent;color:{INK};padding:0 0 4px}}
.wrap{{position:relative;width:100%}}
canvas{{display:block;width:100%;height:auto}}
.flag{{position:absolute;left:10px;top:10px;padding:7px 10px;border-radius:6px;
  background:#FFFFFFCC;border:1px solid {HAIR}}}
.flag b{{display:block;font:700 19px/1.1 Georgia,serif;color:{RULE}}}
.flag span{{display:block;font-size:11px;color:{DIM};font-variant-numeric:tabular-nums}}
.key{{display:flex;flex-wrap:wrap;gap:6px 22px;padding:9px 0 2px;
  font-size:12px;color:{DIM}}}
.key span{{white-space:nowrap}}
.key i{{display:inline-block;width:10px;height:10px;border-radius:2px;
  margin-right:6px;vertical-align:-1px}}
.ctl{{display:flex;align-items:center;gap:10px;padding:4px 0 0}}
.ctl input[type=range]{{flex:1;accent-color:{RULE}}}
.ctl button{{border:1px solid {HAIR};border-radius:5px;padding:4px 10px;
  background:{PLATE};color:{DIM};cursor:pointer}}
.ctl b{{font-variant-numeric:tabular-nums;color:{RULE};min-width:3.2em}}
</style></head><body>
<div class="fig">
  <div class="wrap"><canvas id="cv"></canvas>
    <div class="flag"><b id="yr">2025</b><span id="ac"></span><span>developed since 1985</span></div>
  </div>
  <div class="key">
    <span><i style="background:{NEWDEV}"></i>Developed since 1985</span>
    <span><i style="background:{PLATE};border:1px solid {HAIR}"></i>Everything else, in 1985</span>
  </div>
  <div class="ctl">
    <button id="pl">Play</button>
    <input id="sl" type="range" min="0" max="{len(SNAPS)-1}" value="{len(SNAPS)-1}" step="1"
      aria-label="Year">
    <b id="lb">2025</b>
  </div>
</div>
<script>
const D = {PAY};
const cv = document.getElementById('cv'), cx = cv.getContext('2d');
const imgs = {{}}; let ready = 0, idx = D.snaps.length - 1, timer = null;
function fit() {{
  const w = cv.parentNode.clientWidth || 640;
  const im = imgs[D.snaps[idx]];
  const r = im && im.height ? im.height / im.width : 0.47;
  cv.width = Math.round(w * devicePixelRatio);
  cv.height = Math.round(w * r * devicePixelRatio);
  cv.style.height = Math.round(w * r) + 'px';
  draw();
}}
function draw() {{
  const im = imgs[D.snaps[idx]];
  cx.clearRect(0, 0, cv.width, cv.height);
  if (im) cx.drawImage(im, 0, 0, cv.width, cv.height);
  document.getElementById('yr').textContent = D.snaps[idx];
  document.getElementById('lb').textContent = D.snaps[idx];
  document.getElementById('ac').textContent = D.acres[idx].toLocaleString() + ' acres';
}}
D.snaps.forEach(y => {{
  const im = new Image();
  im.onload = () => {{ if (++ready === D.snaps.length) fit(); }};
  im.src = D.ground[y]; imgs[y] = im;
}});
document.getElementById('sl').addEventListener('input', e => {{
  pause(); idx = +e.target.value; draw();
}});
function pause() {{ clearTimeout(timer); timer = null; document.getElementById('pl').textContent = 'Play'; }}
document.getElementById('pl').addEventListener('click', () => {{
  if (timer) {{ pause(); return; }}
  document.getElementById('pl').textContent = 'Pause';
  const step = () => {{
    idx = (idx + 1) % D.snaps.length;
    document.getElementById('sl').value = idx; draw();
    timer = setTimeout(step, 900);
  }};
  step();
}});
addEventListener('resize', fit);
fit();
</script></body></html>"""

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(html)
print(f"  wrote {OUT.name} ({len(html)//1024} KB)", flush=True)
