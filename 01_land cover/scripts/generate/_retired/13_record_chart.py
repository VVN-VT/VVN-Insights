"""RETIRED at v2. This built Figure 8, "Forty years of land-cover change",
for the section the v2 brief removed ("Virginia's changing landscape at a
glance"). It repeated findings the other figures already carry, and that
reading now lives in the dashboard. Nothing in the article references it
and the build no longer runs it; it is kept because the reductions it
reads are still current and the chart may be wanted again.

Figure 5 -- the whole record, as two pictures instead of a table.

The article ended on a seven-column table. The table is exact and stays, but a
table makes the reader do the shape-finding; these two panels do it for them.

LEFT, change since 1985. Plotting the stocks themselves would be useless --
forest is 15.5M acres and developed 2.3M, so on one axis the developed line is
flat and the forest line is the only thing visible. Plotted as change from
1985 they share a scale and the comparison is the point: forest falls away
from zero far faster than anything else rises.

RIGHT, where the new development came from. A stacked area of the cumulative
footprint by its 1985 cover, which is the last three columns of the table. The
forest and farmland bands end at almost exactly the same height -- 398,153
against 394,500 -- which is the article's central finding and is much easier to
see as two bands converging than as two numbers in a row.

Forest and farmland are annual (the county cover file carries all 41 years);
developed is reduced at the nine snapshots only, so its line is drawn on those
and says so.

Built from the same reductions as everything else on the page.
"""
import csv, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent / "assets"
ANN = ROOT / "_checkpoints" / "cumulative_annual"
CUM = ROOT / "_checkpoints" / "cumulative"
OUT = ROOT / "maps" / "05_v8_fig5_record.html"
SNAPS = list(range(1985, 2026, 5))
YEARS = list(range(1985, 2026))

CARD, FOOT = "#232A26", "#1B211D"
INK, MUTED, HAIR = "#F4F3EE", "#9AA39C", "#3A443D"
RULE = "#E8A33D"                               # the rubric, as on the pace chart
# the cover colors lift a little to hold their hue against the dark ground
FOREST, FARM, SHRUB, WET, OTHER = "#4E9E73", "#E0B155", "#B9A37C", "#7FBFC2", "#ADA5B6"
DEVLINE = "#C2577A"

cov = {}
with (ROOT.parent / "datasets" / "county_cover_by_year.csv").open() as fh:
    for r in csv.DictReader(fh):
        y = int(r["year"]); d = cov.setdefault(y, [0.0, 0.0])
        d[0] += float(r["forest"] or 0); d[1] += float(r["ag"] or 0)
dev = {y: sum(sum(v) for v in json.loads((CUM / f"{y}.json").read_text())["alldev"].values())
       for y in SNAPS}
src = {y: [sum(v[i] for v in json.loads((ANN / f"{y}.json").read_text())["cum_src"].values())
           for i in range(5)] for y in YEARS}

W, H = 1000, 330
PT, PB = 26, 44
PANEL_GAP = 62
pw = (W - 56 - 18 - PANEL_GAP) / 2
L1, L2 = 56, 56 + pw + PANEL_GAP
gh = H - PT - PB

# ---------------- left: change since 1985 ----------------
AMIN, AMAX = -1_600_000, 900_000
def ax(y):  return L1 + pw * (y - 1985) / 40
def ay(v):  return PT + gh * (AMAX - v) / (AMAX - AMIN)

def series(pts, col, dashed=False):
    d = " ".join(("M" if i == 0 else "L") + f"{ax(y):.1f},{ay(v):.1f}"
                 for i, (y, v) in enumerate(pts))
    dash = ' stroke-dasharray="1 5" stroke-linecap="round"' if dashed else ""
    return (f'<path class="ln" d="{d}" fill="none" stroke="{col}" stroke-width="2.6" '
            f'stroke-linejoin="round"{dash}/>')

left_grid = "".join(
    f'<line x1="{L1}" y1="{ay(v):.1f}" x2="{L1+pw:.1f}" y2="{ay(v):.1f}" '
    f'stroke="{"#7A8A80" if v == 0 else HAIR}" stroke-width="{1.4 if v == 0 else 1}"/>'
    f'<text x="{L1-9}" y="{ay(v)+3.5:.1f}" text-anchor="end" font-size="9.5" fill="{MUTED}">'
    f'{"0" if v == 0 else f"{v/1e6:+.1f}M"}</text>'
    for v in range(-1_600_000, 900_001, 400_000))

f_pts = [(y, cov[y][0] - cov[1985][0]) for y in YEARS]
a_pts = [(y, cov[y][1] - cov[1985][1]) for y in YEARS]
d_pts = [(y, dev[y] - dev[1985]) for y in SNAPS]

left = (left_grid + series(f_pts, FOREST) + series(a_pts, FARM) + series(d_pts, DEVLINE)
        + f'<text x="{ax(2025)-4:.1f}" y="{ay(f_pts[-1][1])+13:.1f}" text-anchor="end" '
          f'font-size="11" font-weight="700" fill="{FOREST}">Forest &minus;1.42M</text>'
        + f'<text x="{ax(2025)-4:.1f}" y="{ay(d_pts[-1][1])-8:.1f}" text-anchor="end" '
          f'font-size="11" font-weight="700" fill="{DEVLINE}">Developed +0.80M</text>'
        + f'<text x="{ax(2025)-4:.1f}" y="{ay(a_pts[-1][1])+15:.1f}" text-anchor="end" '
          f'font-size="11" font-weight="700" fill="{FARM}">Farmland &minus;0.27M</text>')
for y in (1985, 1995, 2005, 2015, 2025):
    left += (f'<text x="{ax(y):.1f}" y="{H-PB+19:.1f}" text-anchor="middle" font-size="10" '
             f'fill="{MUTED}">{y}</text>')

# ---------------- right: cumulative new development by 1985 cover ----------
SMAX = 900_000
def sx(y):  return L2 + pw * (y - 1985) / 40
def sy(v):  return PT + gh * (1 - v / SMAX)

bands, base = [], [0.0] * len(YEARS)
for idx, col in enumerate([FOREST, FARM, SHRUB, WET, OTHER]):
    top = [base[i] + src[y][idx] for i, y in enumerate(YEARS)]
    d = ("M" + " L".join(f"{sx(y):.1f},{sy(top[i]):.1f}" for i, y in enumerate(YEARS))
         + " L" + " L".join(f"{sx(y):.1f},{sy(base[i]):.1f}"
                            for i, y in reversed(list(enumerate(YEARS)))) + " Z")
    bands.append(f'<path class="bd" d="{d}" fill="{col}" fill-opacity="0.92"/>')
    base = top

right_grid = "".join(
    f'<line x1="{L2:.1f}" y1="{sy(v):.1f}" x2="{L2+pw:.1f}" y2="{sy(v):.1f}" '
    f'stroke="{HAIR}" stroke-width="1"/>'
    f'<text x="{L2-9:.1f}" y="{sy(v)+3.5:.1f}" text-anchor="end" font-size="9.5" '
    f'fill="{MUTED}">{0 if v == 0 else f"{v//1000}K"}</text>'
    for v in range(0, SMAX + 1, 200_000))
right = right_grid + "".join(bands)
for y in (1985, 1995, 2005, 2015, 2025):
    right += (f'<text x="{sx(y):.1f}" y="{H-PB+19:.1f}" text-anchor="middle" font-size="10" '
              f'fill="{MUTED}">{y}</text>')
f25, a25 = src[2025][0], src[2025][1]
right += (f'<text x="{sx(2025)-5:.1f}" y="{sy(f25/2):.1f}" text-anchor="end" font-size="11" '
          f'font-weight="700" fill="#0E2B1B">Forest 398K</text>'
          f'<text x="{sx(2025)-5:.1f}" y="{sy(f25 + a25/2):.1f}" text-anchor="end" '
          f'font-size="11" font-weight="700" fill="#3A2C0C">Farmland 394K</text>')

html = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>The whole record</title>
<style>
*{{box-sizing:border-box}}
/* Transparent, so the figure sits on whatever ground the page gives it.
   What is NOT transparent is each figure's own content: the land-cover
   base and the extruded blocks in Figures 3 and 6 are drawn solid onto
   the canvas and do not depend on this. */
html,body{{margin:0;padding:0;background:transparent;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}}
.card{{background:{CARD};color:{INK};border-radius:3px;overflow:hidden}}
.pad{{padding:19px 22px 6px}}
.figname{{text-transform:none;letter-spacing:0;font-weight:600;color:{INK}}}
.figname::before{{content:"·";padding:0 9px;opacity:.5}}
.figrub{{font:800 17px/1.15 "Libre Franklin",sans-serif;letter-spacing:.045em;
  text-transform:uppercase;color:{RULE};margin-bottom:6px}}
.figsub{{font-size:12.5px;color:{MUTED};margin-top:5px;margin-bottom:14px}}
svg{{display:block;width:100%;height:auto;overflow:visible}}
.ptitle{{font:700 11px/1 "Libre Franklin",sans-serif;fill:{INK};letter-spacing:.01em}}
.src{{background:{FOOT};padding:11px 22px;font-size:10.5px;color:{MUTED};line-height:1.5}}
.src b{{color:{INK};font-weight:600}}
.ln{{stroke-dasharray:var(--len);stroke-dashoffset:var(--len);
  animation:draw 1.8s cubic-bezier(.4,0,.25,1) forwards}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
.bd{{opacity:0;animation:fade .8s ease-out forwards}}
@keyframes fade{{to{{opacity:1}}}}
@media (prefers-reduced-motion: reduce){{
  .ln{{animation:none;stroke-dashoffset:0}} .bd{{animation:none;opacity:1}}
}}
</style></head><body>
<div class="fig"><div class="card">
  <div class="pad"><div class="figrub">Figure 8<span class="figname">Forty years of land-cover change</span></div></div>
  <div class="pad" style="padding-top:0"><svg viewBox="0 0 {W} {H}" role="img"
       aria-label="Two panels. Left: change since 1985 — forest falls 1.42 million acres,
                   farmland 0.27 million, developed land rises 0.80 million. Right: a
                   stacked area of cumulative new development by its 1985 cover, in which
                   the forest and farmland bands finish at almost the same size, 398,000
                   and 394,000 acres.">
    <text class="ptitle" x="{L1}" y="14">CHANGE SINCE 1985, ACRES</text>
    <text class="ptitle" x="{L2:.1f}" y="14">NEW DEVELOPMENT BY ITS 1985 COVER</text>
    {left}
    {right}
  </svg></div>
</div></div>
<script>
// Each line's dash has to be its own measured length. The whole thing waits
// for the figure to be on screen: armed on load it drew itself while the
// reader was still three screens above it.
function prep(){{
  document.querySelectorAll('.ln').forEach(function(el, i){{
    el.style.setProperty('--len', el.getTotalLength());
    el.style.animationDelay = (0.15 * i) + 's';
  }});
  document.querySelectorAll('.bd').forEach(function(el, i){{
    el.style.animationDelay = (0.5 + 0.12 * i) + 's';
  }});
}}
function run(){{
  document.querySelectorAll('.ln,.bd').forEach(function(el){{
    el.style.animation='none'; void el.getBoundingClientRect(); el.style.animation='';
  }});
}}
prep();
{{
  const hold=()=>document.querySelectorAll('.ln,.bd').forEach(function(el){{
    el.style.animation='none'; void el.getBoundingClientRect(); }});
  // no disconnect: the chart redraws itself each time it is scrolled back to
  // It replays on a loop rather than once: ~2.1s to draw, then the finished
  // chart holds for the rest of the cycle before redrawing. The loop is stopped
  // while the figure is off screen, so nothing animates unwatched.
  const CYCLE=4600;
  const slow=matchMedia('(prefers-reduced-motion: reduce)').matches;
  let timer=null;
  function loop(){{ prep(); run(); if(!slow) timer=setTimeout(loop, CYCLE); }}
  function stopLoop(){{ if(timer){{ clearTimeout(timer); timer=null; }} }}
  // It just runs, from load. It used to wait on an IntersectionObserver and
  // stop again whenever the figure left the viewport, but inside a srcdoc
  // iframe that observer measures against the IFRAME's viewport rather than
  // the reader's, so whether it ever fired depended on how the embed was
  // sized. Two seconds of CSS is not worth gating.
  if(!slow) loop(); else {{ prep(); run(); }}
}}
(function(){{
  function h(){{var f=document.querySelector('.card');
    return Math.ceil(f.getBoundingClientRect().bottom+(window.pageYOffset||0)+2);}}
  function post(){{try{{parent.postMessage({{vvnMapHeight:h()}},'*');}}catch(e){{}}}}
  if(document.readyState==='complete')post();
  window.addEventListener('load',post);
  [200,800,1600].forEach(function(t){{setTimeout(post,t);}});
  window.addEventListener('resize',post);
  try{{ if(typeof ResizeObserver==='function'){{ new ResizeObserver(post).observe(document.querySelector('.fig')||document.body); }} }}catch(e){{}}
}})();
</script>
</body></html>"""
OUT.write_text(html)
print(f"wrote {OUT.name} ({OUT.stat().st_size/1024:.0f} KB)")
print(f"  forest {cov[2025][0]-cov[1985][0]:+,.0f}  farmland {cov[2025][1]-cov[1985][1]:+,.0f}"
      f"  developed {dev[2025]-dev[1985]:+,.0f}")
print(f"  2025 origins: forest {src[2025][0]:,.0f}  farmland {src[2025][1]:,.0f}"
      f"  other three {sum(src[2025][2:]):,.0f}")
