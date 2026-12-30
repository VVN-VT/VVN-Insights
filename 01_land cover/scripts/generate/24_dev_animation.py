"""Figure 5 -- where land entered development, year by year, in gold.

After references/reference/new_developed_gold: a year counter, a map on
which the current year's new development lights up and earlier years stay
behind it, and an annual bar chart under it with the running year picked out.

Two departures from that reference, both asked for. The ground is Virginia's
forest and farmland in 1985 rather than a dark relief, which puts the gold
against the two covers it is taking; and the article's light surface is kept,
so this figure sits beside the other five instead of being the one dark panel
on the page. Switching the ground back to dark is the PAPER/INK pair below
and nothing else.

The circles are counties, not pixels. The annual record is a county-level
reduction -- the rasters exist only at five-year snapshots -- so a circle is
placed at a representative point inside its jurisdiction and sized by that
jurisdiction's acreage for the year. It says how much and roughly where, and
the note says so; it does not claim to locate individual development.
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
ANN = ROOT / "_checkpoints" / "cumulative_annual"
OUT = ROOT / "maps" / "12_v8_fig_dev_animation.html"

YEARS = list(range(1985, 2026))
WEST, SOUTH, EAST, NORTH = -83.9, 36.35, -75.15, 39.55

PAPER, INK, DIM, RULE, HAIR, PLATE = (
    "#FBFAF6", "#222A24", "#656B62", "#861F41", "#DFDCD2", "#F3F1EA")
FOREST85, FARM85 = "#2E7D5B", "#3E5FA3"
# The gold, and the amber the earlier years settle to. Measured against the
# ground they sit on: the gold is 58 from the forest green and 54 from the
# farmland blue in Lab, the amber 44 and 41 -- far enough that a circle is
# never mistaken for the cover under it, close enough to each other that
# they read as one series seen at two moments.
GOLD, AMBER = "#F2B52C", "#C98A2E"
COVER_LUT = {(0x23, 0x84, 0x43): FOREST85, (0xE6, 0xC8, 0x4F): FARM85,
             (0x8A, 0x6F, 0x5C): "#B5527A", (0xB8, 0xAA, 0x78): "#D9C23A",
             (0x55, 0xA8, 0xA2): "#2FA89B", (0x47, 0x7B, 0xAC): "#3FBEDC",
             (0x96, 0x96, 0x96): "#D98FB4"}
HOLD, MUTE, BASE_W = 0.80, 0.10, 1500


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def unmerc(a):
    """Rows from Web Mercator to plain lon/lat, nearest-neighbor."""
    m = lambda d: math.log(math.tan(math.pi / 4 + math.radians(d) / 2))
    mN, mS = m(NORTH), m(SOUTH)
    h = int(round(a.shape[0] * ((NORTH - SOUTH) / (EAST - WEST))
                  / (a.shape[0] / a.shape[1])))
    lat = NORTH - (np.arange(h) + 0.5) * (NORTH - SOUTH) / h
    v = (mN - np.array([m(x) for x in lat])) / (mN - mS) * a.shape[0]
    return a[np.clip(v.astype(int), 0, a.shape[0] - 1)]


def basemap():
    """The 1985 cover, forest and farmland kept, everything else held back."""
    c = unmerc(np.array(Image.open(FRAMES / "m5_cover_1985.png").convert("RGBA")))
    rgb, al = c[:, :, :3], c[:, :, 3]
    ins = al > 40
    out = rgb.astype(float).copy()
    for src, dst in COVER_LUT.items():
        out[np.all(rgb == src, axis=2)] = hexrgb(dst)
    keep = ((np.all(rgb == (0x23, 0x84, 0x43), axis=2)
             | np.all(rgb == (0xE6, 0xC8, 0x4F), axis=2)) & ins)
    plate = np.array(hexrgb(PLATE), float)
    held = ins & ~keep
    out[held] = out[held] * (1 - HOLD) + plate * HOLD
    hs = unmerc(np.array(Image.open(FRAMES / "m7_hillshade.png").convert("L")))
    lit = np.clip(out * np.clip(hs.astype(float) / 160.0, 0.58, 1.20)[:, :, None], 0, 255)
    out = lit * (1 - MUTE) + plate * MUTE
    im = Image.fromarray(np.dstack([out.astype(np.uint8), al]), "RGBA")
    im = im.resize((BASE_W, round(im.height * BASE_W / im.width)),
                   Image.Resampling.LANCZOS).quantize(colors=64, method=Image.FASTOCTREE)
    buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
    print(f"  basemap {im.width}x{im.height}, {len(buf.getvalue())//1024} KB")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def pole_of_inaccessibility(ring):
    """A point comfortably inside the polygon, not its centroid.

    A centroid leaves the shape on the crescent-shaped jurisdictions along
    the rivers -- Accomack and the Northern Neck put theirs in open water.
    This grids the bounding box and keeps the interior point furthest from
    any edge, which is slower and always lands on land.
    """
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)

    def inside(px, py):
        c = False
        n = len(ring)
        for i in range(n):
            ax, ay = ring[i][:2]; bx, by = ring[(i + 1) % n][:2]
            if (ay > py) != (by > py) and px < ax + (py - ay) / (by - ay) * (bx - ax):
                c = not c
        return c

    def edge_dist(px, py):
        best = 1e9
        n = len(ring)
        for i in range(n):
            ax, ay = ring[i][:2]; bx, by = ring[(i + 1) % n][:2]
            dx, dy = bx - ax, by - ay
            t = 0.0 if dx == dy == 0 else max(0.0, min(
                1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
            best = min(best, math.hypot(px - (ax + t * dx), py - (ay + t * dy)))
        return best

    best, bd = None, -1.0
    for i in range(1, 12):
        for j in range(1, 12):
            px = x0 + (x1 - x0) * i / 12.0
            py = y0 + (y1 - y0) * j / 12.0
            if inside(px, py):
                d = edge_dist(px, py)
                if d > bd:
                    bd, best = d, (round(px, 4), round(py, 4))
    return best or (round((x0 + x1) / 2, 4), round((y0 + y1) / 2, 4))


def main():
    geo = json.loads((DATA / "county_outlines.json").read_text())
    pts, names, poly = {}, {}, {}
    for f in geo["features"]:
        g = str(f["properties"]["GEOID"]).zfill(5)
        names[g] = f["properties"]["NAMELSAD"]
        rings = f["geometry"]["coordinates"]
        if f["geometry"]["type"] == "Polygon":
            rings = [rings]
        biggest = max((r[0] for r in rings), key=len)
        pts[g] = pole_of_inaccessibility(biggest)
        # Outlines are carried so prior development can shade the jurisdiction
        # rather than stack another circle on it. Thinned and rounded to about
        # 100 m, which is far finer than this figure draws and keeps the
        # payload near 200 KB.
        poly[g] = [[[round(x, 3), round(y, 3)] for x, y in r[0][::2]] or
                   [[round(x, 3), round(y, 3)] for x, y in r[0]]
                   for r in rings]
    print(f"  {len(pts)} representative points, "
          f"{sum(len(r) for v in poly.values() for r in v):,} outline points")

    # share of its own land, so a small city is not invisible beside a county
    snaps = json.loads((DATA / "county_cover_snapshots.json").read_text())
    wi = snaps["groups"].index("Open water")
    land = {g: sum(v[0]) - v[0][wi] for g, v in snaps["counties"].items()}

    cum = {}
    for y in YEARS:
        rec = json.loads((ANN / f"{y}.json").read_text())["cum_src"]
        cum[y] = {g: sum(v) for g, v in rec.items()}
    geoids = sorted(pts)
    annual = {g: [0.0] + [max(0.0, cum[y].get(g, 0.0) - cum[y - 1].get(g, 0.0))
                          for y in YEARS[1:]] for g in geoids}
    state = [sum(annual[g][i] for g in geoids) for i in range(len(YEARS))]
    total = sum(state)
    peak_i = max(range(1, len(YEARS)), key=lambda i: state[i])
    print(f"  statewide {total:,.0f} ac; busiest single year "
          f"{YEARS[peak_i]} at {state[peak_i]:,.0f} ac")

    PAY = json.dumps({
        "years": YEARS,
        "state": [round(v) for v in state],
        "counties": [{"g": g, "n": names[g], "p": pts[g],
                      "l": round(land.get(g, 0)),
                      "poly": poly[g],
                      "a": [round(v) for v in annual[g]]} for g in geoids],
        "bbox": [WEST, SOUTH, EAST, NORTH],
        "base": basemap(),
    }, separators=(",", ":"))
    OUT.write_text(page(PAY))
    print(f"wrote {OUT.name}  ({OUT.stat().st_size/1024:.0f} KB)")


def page(PAY):
    return f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Where development landed, year by year</title>
<style>
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:transparent;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}}
.fig{{position:relative;background:transparent;color:{INK};padding:0 0 4px}}
.figrub{{font:800 17px/1.15 "Libre Franklin",sans-serif;letter-spacing:.045em;
  text-transform:uppercase;color:{RULE};margin-bottom:12px}}
.figname{{text-transform:none;letter-spacing:0;font-weight:600;color:{INK}}}
.figname::before{{content:"\\00b7";padding:0 9px;opacity:.5}}
.head{{display:flex;align-items:flex-end;justify-content:space-between;gap:18px}}
.yr{{font:800 46px/1 "Libre Franklin",sans-serif;color:{INK};
  font-variant-numeric:tabular-nums;letter-spacing:-.02em}}
.scope{{font:600 10.5px/1 "Libre Franklin",sans-serif;letter-spacing:.07em;
  text-transform:uppercase;color:{DIM};margin-bottom:7px}}
.counts{{display:flex;gap:26px;text-align:right}}
.counts div span{{display:block;font:600 9.5px/1 "Libre Franklin",sans-serif;
  letter-spacing:.07em;text-transform:uppercase;color:{DIM};margin-bottom:4px}}
.counts b{{font:800 25px/1 "Libre Franklin",sans-serif;
  font-variant-numeric:tabular-nums}}
.counts .new b{{color:#B07E10}}
.counts .cum b{{color:{INK}}}
.wrap{{position:relative;width:100%;margin-top:4px}}
canvas{{display:block;width:100%;height:470px}}
.key{{display:flex;flex-wrap:wrap;gap:6px 22px;padding:8px 0 2px;font-size:11px;
  color:{DIM};border-top:1px solid {HAIR}}}
.key i{{display:inline-block;width:10px;height:10px;border-radius:50%;
  margin-right:6px;vertical-align:-1px}}
.key i.sq{{border-radius:2px}}
.bars{{margin-top:10px}}
.bars .lab{{display:flex;justify-content:space-between;align-items:baseline;
  font-size:11px;color:{DIM};margin-bottom:4px}}
.bars .lab b{{color:{INK};font-variant-numeric:tabular-nums}}
#bars{{display:block;width:100%;height:120px;cursor:pointer}}
.ctl{{display:flex;align-items:center;gap:11px;padding:9px 0 0;flex-wrap:wrap}}
.ctl button{{font:600 10.5px/1 "Libre Franklin",sans-serif;letter-spacing:.05em;
  text-transform:uppercase;padding:7px 12px;border:1px solid {HAIR};
  background:{PLATE};color:{DIM};cursor:pointer}}
.ctl select{{font:600 11px/1.2 "Libre Franklin",sans-serif;padding:6px 8px;
  border:1px solid {HAIR};background:{PLATE};color:{INK};cursor:pointer}}
.ctl input[type=range]{{flex:1;min-width:140px;accent-color:{RULE}}}
.ctl .note{{font-size:11px;color:{DIM}}}
</style></head><body>
<div class="fig">
<div class="figrub">Figure 5<span class="figname">New development peaked in
  2000&ndash;2005 and stabilized after 2010</span></div>

<div class="head">
  <div><div class="scope" id="scope">Virginia statewide</div>
       <div class="yr" id="yr">1985</div></div>
  <div class="counts">
    <div class="new"><span>New this year &middot; acres</span><b id="cNew">0</b></div>
    <div class="cum"><span>Cumulative &middot; acres</span><b id="cCum">0</b></div>
  </div>
</div>

<div class="wrap"><canvas id="cv"></canvas></div>
<div class="key">
  <span><i class="sq" style="background:{FOREST85}"></i>Forest in 1985</span>
  <span><i class="sq" style="background:{FARM85}"></i>Farmland in 1985</span>
  <span><i style="background:{GOLD}"></i>Entered development this year</span>
  <span><i class="sq" style="background:{AMBER}"></i>Share developed before that year</span>
</div>

<div class="bars">
  <div class="lab"><span>Acres entering development each year</span>
    <b id="bLab">1985 &middot; 0 acres</b></div>
  <canvas id="bars"></canvas>
</div>

<div class="ctl">
  <button id="pl" type="button">Pause</button>
  <button id="rs" type="button">Restart</button>
  <select id="cty" aria-label="Jurisdiction"></select>
  <input id="sl" type="range" min="0" max="{len(YEARS)-1}" value="0" step="1"
         aria-label="Year">
  <span class="note">click a bar to jump to that year</span>
</div>
</div>

<script id="d" type="application/json">{PAY}</script>
<script>
'use strict';
const D=JSON.parse(document.getElementById('d').textContent);
const $=i=>document.getElementById(i);
const fmt=n=>Math.round(n).toLocaleString('en-US');
const [W0,S0,E0,N0]=D.bbox;
const GOLD='{GOLD}', AMBER='{AMBER}', INK='{INK}', DIM='{DIM}', HAIR='{HAIR}';
const img=new Image(); img.src=D.base;
const cv=$('cv'), ctx=cv.getContext('2d');
const bc=$('bars'), bx=bc.getContext('2d');
let k=0, timer=null, sel='', hover=-1;

D.counties.forEach(c=>{{ const o=document.createElement('option');
  o.value=c.g; o.textContent=c.n; $('cty').appendChild(o); }});
const all=document.createElement('option');
all.value=''; all.textContent='Virginia statewide';
$('cty').insertBefore(all, $('cty').firstChild); $('cty').value='';

// annual series for whatever is selected
function series(){{
  if(!sel) return D.state;
  const c=D.counties.find(x=>x.g===sel);
  return c ? c.a : D.state;
}}
function cumAt(i){{ const s=series(); let t=0; for(let j=0;j<=i;j++) t+=s[j]; return t; }}

function fit(el){{
  const r=el.getBoundingClientRect(), d=Math.min(devicePixelRatio||1,2);
  el.width=Math.round(r.width*d); el.height=Math.round(r.height*d);
  el.getContext('2d').setTransform(d,0,0,d,0,0);
  return [r.width, r.height];
}}

function drawMap(){{
  const [w,h]=fit(cv);
  ctx.clearRect(0,0,w,h);
  if(!(img.complete && img.naturalWidth)) return;
  // the frame is lon/lat after un-Mercatoring, so one contain-fit is exact
  const s=Math.min(w/img.naturalWidth, h/img.naturalHeight);
  const iw=img.naturalWidth*s, ih=img.naturalHeight*s;
  const ox=(w-iw)/2, oy=(h-ih)/2;
  ctx.imageSmoothingQuality='high';
  ctx.drawImage(img, ox, oy, iw, ih);
  const px=lo=>ox+(lo-W0)/(E0-W0)*iw, py=la=>oy+(N0-la)/(N0-S0)*ih;
  // area proportional to acres, so a circle twice the area is twice the land
  const mx=Math.max(...D.counties.map(c=>Math.max(...c.a)))||1;
  const rad=v=>v<=0?0:Math.max(1.3, Math.sqrt(v/mx)*(0.040*Math.min(w,h*2.2)));
  ctx.save();
  // Everything built BEFORE this year shades its jurisdiction. Drawn as a
  // second ring of circles it simply buried the map: by 2010 the cumulative
  // discs covered the state and the forest and farmland underneath them --
  // the thing the gold is supposed to be eating into -- were invisible.
  const shareMax=Math.max(...D.counties.map(c=>{{
    let t=0; for(let j=0;j<c.a.length;j++) t+=c.a[j];
    return c.l>0 ? t/c.l : 0; }}))||1;
  D.counties.forEach(c=>{{
    let prior=0; for(let j=0;j<k;j++) prior+=c.a[j];
    if(prior<=0 || !c.l) return;
    const a=Math.min(0.80, 0.10+Math.sqrt((prior/c.l)/shareMax)*0.70);
    if(a<0.02) return;
    ctx.globalAlpha=a; ctx.fillStyle=AMBER;
    ctx.beginPath();
    c.poly.forEach(r=>{{ r.forEach((pt,i)=>{{ const X=px(pt[0]), Y=py(pt[1]);
      i ? ctx.lineTo(X,Y) : ctx.moveTo(X,Y); }}); ctx.closePath(); }});
    ctx.fill();
  }});
  ctx.globalAlpha=1;
  D.counties.forEach(c=>{{
    const v=c.a[k]; if(v<=0) return;
    const X=px(c.p[0]), Y=py(c.p[1]), r=rad(v);
    const g=ctx.createRadialGradient(X,Y,r*0.6,X,Y,r*1.7);
    g.addColorStop(0,'rgba(242,181,44,.40)'); g.addColorStop(1,'rgba(242,181,44,0)');
    ctx.fillStyle=g; ctx.beginPath(); ctx.arc(X,Y,r*1.7,0,6.2832); ctx.fill();
    ctx.fillStyle=GOLD; ctx.beginPath(); ctx.arc(X,Y,r,0,6.2832); ctx.fill();
    ctx.strokeStyle='rgba(120,80,0,.45)'; ctx.lineWidth=0.8; ctx.stroke();
  }});
  if(sel){{
    const c=D.counties.find(x=>x.g===sel);
    if(c){{ const X=px(c.p[0]), Y=py(c.p[1]);
      ctx.strokeStyle=INK; ctx.lineWidth=1.4;
      ctx.beginPath(); ctx.arc(X,Y,13,0,6.2832); ctx.stroke(); }}
  }}
  ctx.restore();
}}

function drawBars(){{
  const [w,h]=fit(bc);
  bx.clearRect(0,0,w,h);
  const s=series(), n=s.length, mx=Math.max(...s)||1;
  const padL=2, padB=16, gw=w-padL-2, gh=h-padB-4;
  const bw=gw/n;
  bx.strokeStyle=HAIR; bx.lineWidth=1;
  bx.beginPath(); bx.moveTo(padL, h-padB+0.5); bx.lineTo(w-2, h-padB+0.5); bx.stroke();
  s.forEach((v,i)=>{{
    const bh=Math.max(v>0?1:0, (v/mx)*gh);
    const x=padL+i*bw, y=h-padB-bh;
    bx.fillStyle = i===k ? GOLD : (i<k ? AMBER : '#CFD6D0');
    if(i!==k && i>k) bx.globalAlpha=0.55;
    bx.fillRect(x+bw*0.14, y, bw*0.72, bh);
    bx.globalAlpha=1;
  }});
  bx.fillStyle=DIM; bx.font='9.5px "Libre Franklin",sans-serif';
  bx.textAlign='center';
  D.years.forEach((yv,i)=>{{ if(yv%10) return;
    bx.fillText(yv, padL+i*bw+bw/2, h-4); }});
  bx.textAlign='start';
}}

function render(){{
  const s=series();
  $('yr').textContent=D.years[k];
  $('cNew').textContent=fmt(s[k]);
  $('cCum').textContent=fmt(cumAt(k));
  $('bLab').innerHTML=D.years[k]+' &middot; '+fmt(s[k])+' acres';
  $('scope').textContent = sel ? (D.counties.find(x=>x.g===sel)||{{}}).n : 'Virginia statewide';
  $('sl').value=k;
  drawMap(); drawBars();
}}

const SLOW=matchMedia('(prefers-reduced-motion: reduce)').matches;
function step(){{ k = k>=D.years.length-1 ? 0 : k+1; render();
  if(timer) timer=setTimeout(step, k===D.years.length-1 ? 2200 : 420); }}
function play(){{ if(timer) return; timer=setTimeout(step,420); $('pl').textContent='Pause'; }}
function pause(){{ clearTimeout(timer); timer=null; $('pl').textContent='Play'; }}
$('pl').onclick=()=>timer?pause():play();
$('rs').onclick=()=>{{ k=0; render(); }};
$('sl').oninput=e=>{{ pause(); k=+e.target.value; render(); }};
$('cty').onchange=e=>{{ sel=e.target.value; render(); }};
bc.onclick=e=>{{ pause();
  const r=bc.getBoundingClientRect();
  k=Math.max(0, Math.min(D.years.length-1,
      Math.floor((e.clientX-r.left)/r.width*D.years.length)));
  render(); }};
addEventListener('resize', render);
img.onload=render; img.onerror=render;
render();
if(!SLOW) play();

function post(){{ try{{ const f=document.querySelector('.fig');
  parent.postMessage({{vvnMapHeight: Math.ceil(
    f.getBoundingClientRect().bottom+(window.pageYOffset||0)+2)}},'*'); }}catch(e){{}} }}
addEventListener('load',post); addEventListener('resize',post);
if(typeof ResizeObserver==='function') new ResizeObserver(post).observe(document.documentElement);
[0,200,900,1800].forEach(t=>setTimeout(post,t));
</script>
</body></html>"""


if __name__ == "__main__":
    main()
