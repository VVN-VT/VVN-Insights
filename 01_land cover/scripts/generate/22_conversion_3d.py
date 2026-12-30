"""Figure 4 -- what development replaced, on the ground and as a rate.

Two things are drawn, and each answers a different question.

The GROUND answers "where". It is Virginia's forest and farmland in the year
on the slider, draped over NASADEM relief in the same tilted frame Figure 3
uses, with everything built on since 1985 in rose. The drape is the 30-meter
classification, resampled once and sent as nine small PNGs. An earlier version
painted a 2.6 km height field instead; it animated cheaply and looked like
what it was, a mosaic of flat tiles, so the Valley never read as fields nor
the Blue Ridge as ridges.

The COLUMNS answer "how much of what there was", which is the finding. Each
stands where its cover actually dominates -- the anchors are found from the
1985 classification, not chosen by eye -- and its height is the share of that
cover since built on. The map cannot make that point on its own: forest and
farmland gave up almost the same acreage, so on the ground they look alike.
The columns show the denominators.

The ground is drawn from the cover frames, NOT from the m7_newdev frames the
other maps use. Those are dilated into a 400 m neighborhood so scattered
development stays visible at state scale, which is right for a dot map and
wrong here: it would put 14% of Virginia under rose where the truth is 3.3%.

The column numbers come from the Earth Engine reductions rather than from the
raster, so the figure and the prose quote the same acreage.
"""
import base64
import csv
import importlib.util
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
CACHE = ROOT / "_checkpoints"
OUT = ROOT / "maps" / "11_v8_fig_conversion_3d.html"

SNAPS = list(range(1985, 2026, 5))
YEARS = list(range(1985, 2026))
WEST, SOUTH, EAST, NORTH = -83.9, 36.35, -75.15, 39.55
NX, NY = 300, 112
DEVRGB = (0x8A, 0x6F, 0x5C)

# No card: the figure is transparent and sits straight on the page, the way
# Figures 1-3 do, and it borrows their colors so a reader who has learned
# green-is-forest and blue-is-farmland upstream does not have to learn it
# again here. Subtraction still does the work, but toward the paper instead
# of toward black -- everything that is not forest, farmland or development
# is washed most of the way to the plate.
INK, DIM, RULE, HAIR, PLATE = "#222A24", "#656B62", "#861F41", "#DFDCD2", "#F3F1EA"
FOREST85, FARM85 = "#2E7D5B", "#3E5FA3"
# One development color, as asked. Origin is carried by the two columns and
# their labels, not by a second hue on the ground.
NEWDEV = "#B5527A"
# Figure 3's prisms: the cap at full strength and the walls a shade of it.
# Both columns take it, because both are development -- which one it came
# out of is in the label, not in a second hue.
WALL = "#7B3853"
# On the ground, origin does have to be visible, so the one developed color
# is split into two tones of itself rather than two hues. Which tone goes
# where was measured, not guessed: a pale pink reads against the forest green
# and a deep maroon against the farmland blue, and the weakest of the three
# separations -- each tone from its own ground, and the two from each other --
# is 47 in Lab, against 36 for the obvious assignment the other way round.
CONV_FOR, CONV_FARM = "#F0A3BD", "#6E1F3D"

SITES = []   # filled from the data below, once the grid exists


def unmerc(a):
    """Rows from Web Mercator to plain lon/lat, nearest-neighbor."""
    m = lambda d: math.log(math.tan(math.pi / 4 + math.radians(d) / 2))
    mN, mS = m(NORTH), m(SOUTH)
    h = int(round(a.shape[0] * ((NORTH - SOUTH) / (EAST - WEST))
                  / (a.shape[0] / a.shape[1])))
    lat = NORTH - (np.arange(h) + 0.5) * (NORTH - SOUTH) / h
    v = (mN - np.array([m(x) for x in lat])) / (mN - mS) * a.shape[0]
    return a[np.clip(v.astype(int), 0, a.shape[0] - 1)]


print("  reading frames", flush=True)
c85 = unmerc(np.array(Image.open(FRAMES / "m5_cover_1985.png").convert("RGBA")))
H, W = c85.shape[:2]
by, bx = H // NY, W // NX

rgb, al = c85[:, :, :3], c85[:, :, 3]
inside85 = al > 40
dev85 = np.all(rgb == DEVRGB, axis=2) & inside85
cls = np.zeros((H, W), np.uint8)
cls[inside85] = 3
cls[np.all(rgb == (0x23, 0x84, 0x43), axis=2) & inside85] = 1
cls[np.all(rgb == (0xE6, 0xC8, 0x4F), axis=2) & inside85] = 2

blk = lambda m: m[:NY * by, :NX * bx].reshape(NY, by, NX, bx)
frac_in = blk(inside85).mean(axis=(1, 3))
INSIDE = frac_in > 0.35
# Each column stands where its cover actually dominates, found from the grid
# rather than chosen by eye. The first pass used two places picked off a
# screenshot: the "farmland" one turned out to sit on a cell that is 48%
# forest and 41% farmland, which is precisely the wrong ground for a column
# about farmland. Smoothed over a 15-cell window so a column sits on a
# region, and kept clear of the coast and the state line so it does not
# float over the edge of the slab.
def _smooth(a, r=7):
    pad = np.pad(a, r, mode="constant"); out = np.zeros_like(a, dtype=float)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out += pad[r + dy:r + dy + NY, r + dx:r + dx + NX]
    return out / ((2 * r + 1) ** 2)

_fFor = _smooth(blk(cls == 1).mean(axis=(1, 3)))
_fFarm = _smooth(blk(cls == 2).mean(axis=(1, 3)))
_core = INSIDE & (_smooth(INSIDE.astype(float)) > 0.92)
def _anchor(field, label, name):
    f = np.where(_core, field, -1.0)
    iy, ix = np.unravel_index(f.argmax(), f.shape)
    lo = WEST + (ix + 0.5) * (EAST - WEST) / NX
    la = NORTH - (iy + 0.5) * (NORTH - SOUTH) / NY
    print(f"    {name} column at {la:.2f}N {abs(lo):.2f}W "
          f"({100*f[iy, ix]:.0f}% {name} around it)", flush=True)
    return (round(la, 2), round(lo, 2), name, label)
SITES = [_anchor(_fFor, "FOREST \u2192 DEVELOPED", "forest"),
         _anchor(_fFarm, "FARMLAND \u2192 DEVELOPED", "farmland")]


# ------------------------------------------- the statewide series --------
# The columns are driven by the Earth Engine reductions, not by the raster
# grid above. The grid is a 2.6 km generalization built for drawing; the
# cumulative-by-origin checkpoints are the numbers the rest of the article
# quotes, so the figure and the prose cannot disagree.
ANN = CACHE / "cumulative_annual"
base85 = {"forest": 0.0, "farm": 0.0}
with (DATA / "county_cover_by_year.csv").open() as fh:
    for r in csv.DictReader(fh):
        if int(r["year"]) == 1985:
            base85["forest"] += float(r["forest"] or 0)
            base85["farm"] += float(r["ag"] or 0)

ac_for, ac_farm = {}, {}
for y in YEARS:
    src = json.loads((ANN / f"{y}.json").read_text())["cum_src"]
    ac_for[y] = sum(v[0] for v in src.values())
    ac_farm[y] = sum(v[1] for v in src.values())
st_for = [ac_for[y] for y in SNAPS]
st_farm = [ac_farm[y] for y in SNAPS]
rate_for = [100 * a / base85["forest"] for a in st_for]
rate_farm = [100 * a / base85["farm"] for a in st_farm]
assert abs(rate_for[-1] - 2.57) < 0.02 and abs(rate_farm[-1] - 7.13) < 0.02, \
    (rate_for[-1], rate_farm[-1])

# ------------------------------------------------- the draped ground ----
# One image per snapshot, the way Figure 3 does it, instead of the 2.6 km
# voxel grid this figure used to draw. The grid animated the cover cheaply
# and looked like what it was: a mosaic of flat tiles. A drape carries the
# 30-meter classification, so the Valley reads as fields and the Blue Ridge
# as ridges, and the two figures now share a basemap technique.
DRAPE_W = 1100
# Figure 3's basemap, made the same way and with the same numbers, so the two
# figures are the same picture of Virginia. 16_maps_3d.basemap_uri() is not
# imported because it has no year loop and no development layer; the constants
# below are the ones it uses, and they are meant to track it.
COVER_LUT = {(0x23, 0x84, 0x43): "#2E7D5B",   # forest
             (0xE6, 0xC8, 0x4F): "#3E5FA3",   # farmland
             (0x8A, 0x6F, 0x5C): "#B5527A",   # developed
             (0xB8, 0xAA, 0x78): "#D9C23A",   # shrub and grass
             (0x55, 0xA8, 0xA2): "#2FA89B",   # wetland
             (0x47, 0x7B, 0xAC): "#3FBEDC",   # open water
             (0x96, 0x96, 0x96): "#D98FB4"}   # bare ground
HOLD = 0.78          # how far everything but the subject goes toward the plate
# Figure 3 then washes the whole base another 20% toward the plate, because
# what has to stand out there is the prisms. Here the base IS the subject --
# the green and the blue are the finding -- and at that mute the two covers
# blended into one teal at a glance. Only enough to take the edge off.
MUTE = 0.06
HS = unmerc(np.array(Image.open(FRAMES / "m7_hillshade.png").convert("L"))).astype(float)


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


# The 1985 ground, fixed. An earlier version redrew the surface each year
# from that year's classification, which showed forest and farmland
# shrinking but could not say why: a reader watching green disappear had no
# way to know whether it went to development, to shrub after a harvest, or
# back again. So the base is 1985 and never moves, and the only thing the
# years change is the conversion layer on top of it -- which is the one
# quantity this figure is about.
_c85rgb = c85[:, :, :3]
_IS_FOR85 = np.all(_c85rgb == (0x23, 0x84, 0x43), axis=2) & inside85
_IS_FARM85 = np.all(_c85rgb == (0xE6, 0xC8, 0x4F), axis=2) & inside85


def _base85():
    out = _c85rgb.astype(float).copy()
    for src, dst in COVER_LUT.items():
        out[np.all(_c85rgb == src, axis=2)] = hexrgb(dst)
    plate = np.array(hexrgb(PLATE), float)
    held = inside85 & ~(_IS_FOR85 | _IS_FARM85)
    out[held] = out[held] * (1 - HOLD) + plate * HOLD
    return out


BASE85 = _base85()


def _down(arr, mode):
    """Full-resolution array to DRAPE_W, as float."""
    h = round(arr.shape[0] * DRAPE_W / arr.shape[1])
    if arr.ndim == 3:
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    else:
        im = Image.fromarray((arr * 255).astype(np.uint8), "L")
    im = im.resize((DRAPE_W, h), mode)
    return np.asarray(im, float) if arr.ndim == 3 else np.asarray(im, float) / 255.0


SHADE = np.clip(HS / 160.0, 0.58, 1.20)
_PLATE = np.array(hexrgb(PLATE), float)
BASE_DS = _down(np.clip(BASE85 * SHADE[:, :, None], 0, 255),
                Image.Resampling.LANCZOS)
BASE_DS = BASE_DS * (1 - MUTE) + _PLATE * MUTE
SHADE_DS = _down(SHADE / 1.20, Image.Resampling.BOX) * 1.20
ALPHA_DS = _down(inside85.astype(float), Image.Resampling.BOX)
# How much of an output pixel converted, not whether any of it did. At this
# width one output pixel covers about 700 m, so a nearest-neighbor or a
# max-filter read would paint a whole 700 m cell for a single converted acre
# -- the same error that made the dilated m7_newdev frames put 14% of the
# state under rose. BOX gives the true fraction; GAMMA then lifts the small
# fractions enough to survive, which is a drawing decision and is why the
# layer is read as "where conversion happened", never as an area.
GAMMA = 0.55


def drape(year):
    cy = unmerc(np.array(Image.open(FRAMES / f"m5_cover_{year}.png").convert("RGBA")))
    rgb = cy[:, :, :3]
    # Not "everything developed by now", which would include the land already
    # built on in 1985 and anything that came out of shrub or wetland. Only
    # the two conversions the figure is about, each in its own tone of the
    # developed color so a reader can see which cover a patch came from.
    devnow = np.all(rgb == DEVRGB, axis=2) & inside85 & (~dev85)
    out = BASE_DS.copy()
    for mask, color in ((devnow & _IS_FOR85, CONV_FOR),
                        (devnow & _IS_FARM85, CONV_FARM)):
        w = np.clip(_down(mask.astype(float), Image.Resampling.BOX), 0, 1) ** GAMMA
        lit = np.clip(np.array(hexrgb(color), float)[None, None, :]
                      * SHADE_DS[:, :, None], 0, 255)
        lit = lit * (1 - MUTE) + _PLATE * MUTE
        out = out * (1 - w[:, :, None]) + lit * w[:, :, None]
    al = (np.clip(ALPHA_DS, 0, 1) * 255).astype(np.uint8)
    im = Image.fromarray(np.dstack([np.clip(out, 0, 255).astype(np.uint8), al]), "RGBA")
    im = im.quantize(colors=64, method=Image.FASTOCTREE)
    buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
    return ("data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
            len(buf.getvalue()))


# What the view has to fit is Virginia, not the rectangle the frames were cut
# from: a third of that rectangle is ocean and North Carolina, and fitting to
# it left the state small and sitting low. The silhouette is rotated here with
# the same angle the renderer uses and only its extent is sent.
_ANG = -0.17
_cs, _sn = math.cos(_ANG), math.sin(_ANG)
_yy, _xx = np.nonzero(inside85[::8, ::8])
_lo = WEST + (_xx * 8 + 0.5) * (EAST - WEST) / W
_la = NORTH - (_yy * 8 + 0.5) * (NORTH - SOUTH) / H
_px = (_lo + 79.5) * math.cos(math.radians(37.8))
_py = _la - 37.8
_rx, _ry = _px * _cs - _py * _sn, _px * _sn + _py * _cs
EXT = [float(_rx.min()), float(_rx.max()), float(_ry.min()), float(_ry.max())]

GROUND, gsz = {}, 0
for y in SNAPS:
    GROUND[y], n = drape(y); gsz += n
print(f"  {len(SNAPS)} draped frames, {gsz//1024} KB", flush=True)

PAY = json.dumps({"forAc": [round(a) for a in st_for],
                  "farmAc": [round(a) for a in st_farm],
                  "forPc": [round(v, 2) for v in rate_for],
                  "farmPc": [round(v, 2) for v in rate_farm],
                  "sites": SITES, "snaps": SNAPS,
                  "base": [round(base85["forest"]), round(base85["farm"])],
                  "ground": GROUND, "ext": EXT,
                  "bbox": [WEST, SOUTH, EAST, NORTH]}, separators=(",", ":"))

html = f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>What development replaced</title>
<style>
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:transparent;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}}
.fig{{position:relative;background:transparent;color:{INK};padding:0 0 4px}}
.figname{{text-transform:none;letter-spacing:0;font-weight:600;color:{INK}}}
.figname::before{{content:"·";padding:0 9px;opacity:.5}}
.figrub{{font:800 17px/1.15 "Libre Franklin",sans-serif;letter-spacing:.045em;
  text-transform:uppercase;color:{RULE};margin-bottom:5px}}
.wrap{{position:relative;width:100%}}
canvas{{display:block;width:100%;height:480px}}  /* replaced at runtime */
.yr{{position:absolute;right:2px;top:0;font:800 30px/1 "Libre Franklin",sans-serif;
  color:{RULE};font-variant-numeric:tabular-nums}}
.key{{display:flex;flex-wrap:wrap;gap:6px 22px;padding:9px 0 2px;
  font-size:11px;color:{DIM};border-top:1px solid {HAIR}}}
.key span{{white-space:nowrap}}
.key b{{color:{INK};font-weight:600;font-variant-numeric:tabular-nums;
  margin-left:5px}}
.key i{{display:inline-block;width:10px;height:10px;border-radius:2px;
  margin-right:6px;vertical-align:-1px}}
.ctl{{display:flex;align-items:center;gap:11px;padding:10px 0 0}}
.ctl button{{font:600 10.5px/1 "Libre Franklin",sans-serif;letter-spacing:.05em;
  text-transform:uppercase;padding:7px 12px;border:1px solid {HAIR};
  background:{PLATE};color:{DIM};cursor:pointer}}
.ctl input{{flex:1;accent-color:{RULE}}}
.ctl .note{{font-size:11px;color:{DIM}}}
</style></head><body>
<div class="fig">
<div class="figrub">Figure 4<span class="figname">7.1% of farmland converted, against
  2.6% of forest</span></div>
<div class="wrap">
  <canvas id="cv"></canvas>
  <div class="yr" id="yr">2025</div>
</div>

<div class="key">
  <span><i style="background:{FOREST85}"></i>Forest in 1985
    <b>{round(base85['forest']):,} acres</b></span>
  <span><i style="background:{FARM85}"></i>Farmland in 1985
    <b>{round(base85['farm']):,} acres</b></span>
  <span><i style="background:{CONV_FOR}"></i>Forest → developed
    <b id="mDevF">398,132 acres</b></span>
  <span><i style="background:{CONV_FARM}"></i>Farmland → developed
    <b id="mDevA">394,539 acres</b></span>
</div>
<div class="ctl">
  <button id="pl" type="button">Pause</button>
  <input id="sl" type="range" min="0" max="{len(SNAPS)-1}" value="{len(SNAPS)-1}" step="1"
         aria-label="Year">
  <span class="note">1985&ndash;2025</span>
</div>
</div>

<script id="d" type="application/json">{PAY}</script>
<script>
'use strict';
const D=JSON.parse(document.getElementById('d').textContent);
const $=function(i){{return document.getElementById(i);}};
const fmt=function(n){{return Math.round(n).toLocaleString('en-US');}};
const [W0,S0,E0,N0]=D.bbox;
const IMG={{}};
D.snaps.forEach(function(y){{ const im=new Image(); im.src=D.ground[y]; IMG[y]=im; }});
// the same view Figure 3 uses, so the two read as the same place
const ANG=-0.17, TILT=0.66;
const RMAX=8.0, HMAX=1.55;
const cv=$('cv'), ctx=cv.getContext('2d');
let k=D.snaps.length-1, timer=null, VIEW=null;

function toXY(lo,la){{ return [(lo+79.5)*Math.cos(37.8*Math.PI/180), la-37.8]; }}
function buildView(){{
  const r=cv.getBoundingClientRect(), dpr=Math.min(devicePixelRatio||1,2);
  cv.width=Math.round(r.width*dpr); cv.height=Math.round(r.height*dpr);
  ctx.setTransform(dpr,0,0,dpr,0,0);
  const cs=Math.cos(ANG), sn=Math.sin(ANG);
  const x0=D.ext[0], x1=D.ext[1], y0=D.ext[2], y1=D.ext[3];
  // Scale comes from the width alone and the canvas is then given exactly the
  // height that scale needs. Fixing the height instead left a band of empty
  // canvas under the state at any column narrower than the one it was tuned
  // for, and the figure is read at several widths.
  const sc=(r.width-40)/(x1-x0);
  const rot=function(lo,la){{ const q=toXY(lo,la);
    return [q[0]*cs-q[1]*sn, q[0]*sn+q[1]*cs]; }};
  const mapH=(y1-y0)*TILT*sc;
  // headroom: the tallest a column ever gets, over its own foot, plus labels
  let top=0;
  D.sites.forEach(function(site,i){{
    const pc=Math.max.apply(null, i ? D.farmPc : D.forPc);
    const footRel=(y1-rot(site[1],site[0])[1])*TILT*sc;
    top=Math.max(top, (pc/RMAX)*HMAX*sc + 64 - footRel);
  }});
  top=Math.ceil(top);
  const need=Math.round(top+mapH+14);
  if(cv.style.height !== need+'px'){{
    cv.style.height=need+'px';
    const r2=cv.getBoundingClientRect();
    cv.width=Math.round(r2.width*dpr); cv.height=Math.round(r2.height*dpr);
    ctx.setTransform(dpr,0,0,dpr,0,0);
  }}
  VIEW={{w:r.width,h:need,sc:sc,dpr:dpr,
    proj:function(lo,la,z){{
      const q=rot(lo,la);
      return [r.width/2+(q[0]-(x0+x1)/2)*sc,
              top+(y1-q[1])*TILT*sc-(z||0)*sc];
    }}}};
}}
// The frames were un-Mercatored when they were built, so pixel -> lon/lat is
// linear and lon/lat -> screen is a rotation, a scale and a tilt: one affine
// transform, and the whole drape goes down in a single drawImage.
function ground(){{
  const im=IMG[D.snaps[k]];
  if(!(im.complete && im.naturalWidth)) return;
  const dx=(E0-W0)/im.naturalWidth, dy=(N0-S0)/im.naturalHeight;
  const P=VIEW.proj;
  const P00=P(W0,N0,0), P10=P(W0+dx,N0,0), P01=P(W0,N0-dy,0), d=VIEW.dpr;
  ctx.save();
  ctx.setTransform(d*(P10[0]-P00[0]), d*(P10[1]-P00[1]),
                   d*(P01[0]-P00[0]), d*(P01[1]-P00[1]), d*P00[0], d*P00[1]);
  ctx.imageSmoothingEnabled=true; ctx.imageSmoothingQuality='high';
  ctx.drawImage(im,0,0);
  ctx.restore();
}}

function cyl(x,yBase,rx,h,top,bot,label,value,sub){{
  const ry=rx*0.42, yTop=yBase-h;
  const g=ctx.createLinearGradient(x-rx,0,x+rx,0);
  g.addColorStop(0,bot); g.addColorStop(0.45,top); g.addColorStop(1,bot);
  ctx.beginPath();
  ctx.moveTo(x-rx,yTop); ctx.lineTo(x-rx,yBase);
  ctx.ellipse(x,yBase,rx,ry,0,Math.PI,0,true);
  ctx.lineTo(x+rx,yTop); ctx.ellipse(x,yTop,rx,ry,0,0,Math.PI,false);
  ctx.closePath(); ctx.fillStyle=g; ctx.globalAlpha=0.93; ctx.fill(); ctx.globalAlpha=1;
  ctx.beginPath(); ctx.ellipse(x,yTop,rx,ry,0,0,2*Math.PI);
  ctx.fillStyle=top; ctx.fill();
  ctx.strokeStyle='rgba(34,42,36,.30)'; ctx.lineWidth=1; ctx.stroke();
  ctx.beginPath(); ctx.ellipse(x,yBase,rx,ry,0,0,Math.PI);
  ctx.strokeStyle='rgba(34,42,36,.22)'; ctx.stroke();
  ctx.textAlign='center';
  ctx.shadowColor='rgba(251,250,246,.95)'; ctx.shadowBlur=7;
  ctx.font='700 10px "Libre Franklin",sans-serif'; ctx.fillStyle='{DIM}';
  ctx.fillText(label, x, yTop-ry-50);
  ctx.font='800 26px "Libre Franklin",sans-serif'; ctx.fillStyle='{INK}';
  ctx.fillText(value, x, yTop-ry-24);
  ctx.font='400 10.5px "Libre Franklin",sans-serif'; ctx.fillStyle='{DIM}';
  ctx.fillText(sub, x, yTop-ry-9);
  ctx.shadowBlur=0; ctx.textAlign='start';
}}
function columns(){{
  const P=VIEW.proj, rx=VIEW.sc*0.085;
  const spec=[
    {{pc:D.forPc[k], ac:D.forAc[k], lab:'STATEWIDE \\u00b7 FOREST \\u2192 DEVELOPED'}},
    {{pc:D.farmPc[k], ac:D.farmAc[k], lab:'STATEWIDE \\u00b7 FARMLAND \\u2192 DEVELOPED'}}
  ];
  D.sites.forEach(function(s,si){{
    const d=spec[si], foot=P(s[1], s[0], 0);
    const h=Math.max(2,(d.pc/RMAX)*HMAX*VIEW.sc);
    cyl(foot[0], foot[1], rx, h, '{NEWDEV}', '{WALL}',
        d.lab, d.pc.toFixed(1)+'%', fmt(d.ac)+' acres');
  }});
}}
function meta(){{
  $('mDevF').textContent=fmt(D.forAc[k])+' acres';
  $('mDevA').textContent=fmt(D.farmAc[k])+' acres';
}}
function draw(){{
  if(!VIEW) buildView();
  ctx.clearRect(0,0,VIEW.w,VIEW.h);
  ground(); columns();
  $('yr').textContent=D.snaps[k]; meta();
}}

const SLOW=matchMedia('(prefers-reduced-motion: reduce)').matches;
function step(){{
  k = k>=D.snaps.length-1 ? 0 : k+1;
  $('sl').value=k; draw();
  if(timer) timer=setTimeout(step, k===D.snaps.length-1 ? 2800 : 620);
}}
function play(){{ if(timer) return; timer=setTimeout(step,620); $('pl').textContent='Pause'; }}
function pause(){{ clearTimeout(timer); timer=null; $('pl').textContent='Play'; }}
$('pl').onclick=function(){{ timer?pause():play(); }};
$('sl').oninput=function(e){{ pause(); k=+e.target.value; draw(); }};
addEventListener('resize', function(){{ VIEW=null; draw(); }});
let ready=0;
function go(){{ if(++ready<2) return; draw(); if(!SLOW) play(); }}
const last=IMG[D.snaps[D.snaps.length-1]];
if(last.complete) go(); else {{ last.onload=go; last.onerror=go; }}
const first=IMG[D.snaps[0]];
if(first.complete) go(); else {{ first.onload=go; first.onerror=go; }}
draw();

function post(){{
  try{{ const f=document.querySelector('.fig');
    parent.postMessage({{vvnMapHeight: Math.ceil(
      f.getBoundingClientRect().bottom+(window.pageYOffset||0)+2)}},'*'); }}catch(e){{}}
}}
addEventListener('load',post); addEventListener('resize',post);
if(typeof ResizeObserver==='function') new ResizeObserver(post).observe(document.documentElement);
[0,200,800,1600].forEach(function(t){{setTimeout(post,t);}});
</script>
</body></html>"""

OUT.write_text(html)
print(f"wrote {OUT.name}  ({len(html)//1024} KB)")
print(f"  2025: forest {rate_for[-1]:.2f}%, farmland {rate_farm[-1]:.2f}%, "
      f"ratio {rate_farm[-1]/rate_for[-1]:.2f}x")
