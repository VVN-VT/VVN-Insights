"""Figure 2 -- the pace of development, as a line that draws itself.

The one figure the design package asks for that v7 did not have. Everything
else on the page is cumulative, which answers "how much has been built" and
hides "is it speeding up" -- a cumulative curve that keeps rising looks like
acceleration even as the increments shrink. This is the increments.

A line rather than bars. Bars compare eight separate quantities; a line says
these are one quantity moving through time, which is the actual claim: it rose
to 2000-05 and then fell to a lower level and stayed there. The line is drawn
on load, left to right, so the shape arrives in the order the years did.

Built from differences of the same annual cumulative reduction every other
number on the page uses, so it cannot drift from the article's table.

It joins the figures' shared timeline: clicking a point moves all three maps to
the end of that interval, and when a map moves, the matching point lights up.
The page relays the message; the chart never talks to the maps directly.

It carries no card. It and Figure 6 are the article's two charts and they are
built to one format -- transparent ground, the page's ink and rules, one
accent on the rubric, the callout and the selected point -- so that moving
between them is not also moving between two designs.
"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
(ROOT / "maps").mkdir(parents=True, exist_ok=True)   # a fresh checkout has no assets/maps yet
ANN = ROOT / "_checkpoints" / "cumulative_annual"
OUT = ROOT / "maps" / "04_v8_fig2_pace.html"
SNAPS = list(range(1985, 2026, 5))

# Figure 6's chrome, so the article's two charts are one format: no card of
# its own, the page's ink and rules, and the same accent on the rubric, the
# callout number and the selected point. The line keeps the developed color
# the maps use, because that is what it is counting.
CARD = "transparent"
PAPER, DIM, LINE = "#222A24", "#656B62", "#DFDCD2"
PLATE = "#FBFAF6"                  # only where a shape has to hide the line
AMBER, MAROON = "#861F41", "#B5527A"

cum = {y: sum(sum(v) for v in json.loads((ANN / f"{y}.json").read_text())["cum_src"].values())
       for y in SNAPS}
pts = [{"a": SNAPS[i], "b": SNAPS[i + 1], "v": cum[SNAPS[i + 1]] - cum[SNAPS[i]]}
       for i in range(len(SNAPS) - 1)]
peak = max(p["v"] for p in pts)
peak_i = next(i for i, p in enumerate(pts) if p["v"] == peak)
last_i = len(pts) - 1
drop = 100 * (1 - pts[last_i]["v"] / peak)

W, H = 1000, 330
PAD_L, PAD_R, PAD_T, PAD_B = 58, 22, 30, 50
gw, gh = W - PAD_L - PAD_R, H - PAD_T - PAD_B
YMAX = 160000

def X(i): return PAD_L + gw * i / (len(pts) - 1)
def Y(v): return PAD_T + gh * (1 - v / YMAX)

grid = "".join(
    f'<line x1="{PAD_L}" y1="{Y(v):.1f}" x2="{W-PAD_R}" y2="{Y(v):.1f}" '
    f'stroke="{LINE}" stroke-width="1"/>'
    f'<text x="{PAD_L-10}" y="{Y(v)+3.5:.1f}" text-anchor="end" font-size="10.5" '
    f'fill="{DIM}">{v//1000}K</text>'
    for v in range(0, YMAX + 1, 40000))

path = " ".join(("M" if i == 0 else "L") + f"{X(i):.1f},{Y(p['v']):.1f}"
                for i, p in enumerate(pts))
area = (f"M{X(0):.1f},{Y(0):.1f} " +
        " ".join(f"L{X(i):.1f},{Y(p['v']):.1f}" for i, p in enumerate(pts)) +
        f" L{X(len(pts)-1):.1f},{Y(0):.1f} Z")

dots, labels = [], []
for i, p in enumerate(pts):
    hot = i in (peak_i, last_i)
    col = AMBER if hot else PAPER
    r = 6.0 if hot else 4.0
    lab = f'{p["a"]}–{p["b"] % 100:02d}'
    dots.append(
        f'<g class="pt{" hot" if hot else ""}" data-i="{i}" data-year="{p["b"]}" '
        f'tabindex="0" role="button" aria-label="{lab}: {p["v"]:,.0f} acres" '
        f'style="--d:{0.9 + i*0.1:.2f}s">'
        f'<circle class="hit" cx="{X(i):.1f}" cy="{Y(p["v"]):.1f}" r="22" fill="transparent"/>'
        f'<circle class="dot" cx="{X(i):.1f}" cy="{Y(p["v"]):.1f}" r="{r}" fill="{col}" '
        f'stroke="{PLATE}" stroke-width="2.5"/>'
        # the first and last labels would sit over the axis numbers and the
        # right edge, so they anchor inward instead of centering
        f'<text class="val" x="{X(i) + (7 if i == 0 else -7 if i == len(pts)-1 else 0):.1f}" '
        f'y="{Y(p["v"])-15:.1f}" '
        f'text-anchor="{"start" if i == 0 else "end" if i == len(pts)-1 else "middle"}" '
        f'font-size="13" font-weight="700" fill="{AMBER if hot else PAPER}">'
        f'{round(p["v"]/1000)}K</text></g>')
    labels.append(
        f'<text x="{X(i):.1f}" y="{H-PAD_B+21:.1f}" text-anchor="middle" font-size="10.5" '
        f'fill="{DIM}">{lab}</text>')

html = f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>The pace has been stable since 2010</title>
<style>
*{{box-sizing:border-box}}
/* Transparent, so the figure sits on whatever ground the page gives it.
   What is NOT transparent is each figure's own content: the land-cover
   base and the extruded blocks in Figures 3 and 6 are drawn solid onto
   the canvas and do not depend on this. */
html,body{{margin:0;padding:0;background:transparent;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}}
.card{{background:{CARD};color:{PAPER};position:relative}}
.pad{{padding:0 0 4px}}
.figname{{text-transform:none;letter-spacing:0;font-weight:600;color:{PAPER}}}
.figname::before{{content:"·";padding:0 9px;opacity:.5}}
.figrub{{font:800 17px/1.15 "Libre Franklin",sans-serif;letter-spacing:.045em;
  text-transform:uppercase;color:{AMBER};margin-bottom:6px}}
.figsub{{font-size:12.5px;color:{DIM};margin:0 0 2px}}
svg{{display:block;width:100%;height:auto;overflow:visible}}
.pt{{cursor:pointer;outline:none}}
.pt .dot{{transition:r .15s}}
.pt:hover .dot,.pt:focus-visible .dot{{r:8}}
.pt.on .dot{{fill:{AMBER}}}
.pt.on .val{{fill:{AMBER}}}
.callout{{display:flex;align-items:baseline;gap:14px;padding:6px 0 2px}}
.callout b{{font:800 29px/1 "Libre Franklin",sans-serif;color:{AMBER};
  font-variant-numeric:tabular-nums;letter-spacing:-.02em}}
.callout span{{font-size:12.5px;color:{DIM};line-height:1.45}}

/* The line draws itself left to right, then the points land in order. The
   dash length is set from the path's own measured length at runtime. */
/* .trace is added by script once --len is known. Declaring the animation in
   the markup let it start a frame early, with an empty dasharray, so the whole
   line flashed in before the draw began. */
.trace{{stroke-dasharray:var(--len);stroke-dashoffset:var(--len);
  animation:draw 1.7s cubic-bezier(.4,0,.25,1) forwards}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
.fill{{opacity:0;animation:fade .9s ease-out 1.1s forwards}}
@keyframes fade{{to{{opacity:1}}}}
.pt{{opacity:0;animation:pop .45s cubic-bezier(.2,1.3,.5,1) var(--d) forwards}}
@keyframes pop{{from{{opacity:0;transform:translateY(7px)}}
                to{{opacity:1;transform:translateY(0)}}}}
/* A reader who has asked for less motion gets the finished chart, not the show. */
@media (prefers-reduced-motion: reduce){{
  .trace{{animation:none;stroke-dashoffset:0}}
  .fill{{animation:none;opacity:1}}
  .pt{{animation:none;opacity:1}}
}}
</style></head><body>
<div class="card">
  <div class="pad">
    <div class="figrub">Figure 5<span class="figname">New development peaked in 2000–2005 and stabilized after 2010</span></div>
  </div>
  <div class="pad" style="padding-top:8px">
  <svg id="chart" viewBox="0 0 {W} {H}" role="img"
       aria-label="Line chart of acres first classified as developed in each five-year
                   interval from 1985 to 2025. The series rises to a peak of 141,000 acres
                   in 2000 to 2005, falls sharply to 79,000 in 2010 to 2015, and stays near
                   that level through 2025.">
    {grid}
    <line x1="{PAD_L}" y1="{Y(0):.1f}" x2="{W-PAD_R}" y2="{Y(0):.1f}"
          stroke="{DIM}" stroke-width="1.2"/>
    <path class="fill" d="{area}" fill="{MAROON}" fill-opacity="0.13"/>
    <path id="trace" d="{path}" fill="none" stroke="{MAROON}"
          stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
    {''.join(dots)}
    {''.join(labels)}
  </svg>
  </div>
  <div class="callout"><b>&minus;{drop:.0f}%</b>
    <span>fewer acres were first classified as developed in
    {pts[last_i]['a']}&ndash;{pts[last_i]['b'] % 100:02d} than at the
    {pts[peak_i]['a']}&ndash;{pts[peak_i]['b'] % 100:02d} peak.</span></div>
</div>
<script>
const SNAPS={json.dumps(SNAPS)};
const trace=document.getElementById('trace');
// the dash length has to be the path's real length, which only the browser knows
function arm(el){{
  el.style.setProperty('--len', el.getTotalLength());
  // read back before adding the class, so the dash is in effect when it starts
  void el.getBoundingClientRect();
  el.classList.add('trace');
}}
// The chart is in an iframe partway down a long article. Armed on load it
// finished drawing long before the reader scrolled to it, so the animation
// was real but nobody ever saw it. It now waits until the figure is actually
// on screen, and replays if the reader scrolls away and back.
function hold(el){{ el.classList.remove('trace'); el.style.strokeDashoffset=''; }}
function playIn(){{
  const t=document.getElementById('trace');
  // clear first, or a repeat does nothing: re-adding a class already present
  // never restarts a CSS animation
  hold(t);
  arm(t);
  document.querySelectorAll('.fill').forEach(function(f){{
    f.style.animation='none'; void f.offsetWidth; f.style.animation='';
  }});
  document.querySelectorAll('.pt').forEach(function(p){{
    p.style.animation='none'; void p.offsetWidth; p.style.animation='';
  }});
}}
// It replays on a loop rather than once: ~2.1s to draw, then the finished
// chart holds for the rest of the cycle before redrawing. The loop is stopped
// while the figure is off screen, so nothing animates unwatched.
const CYCLE=4600;
const slow=matchMedia('(prefers-reduced-motion: reduce)').matches;
let timer=null;
function loop(){{ playIn(); if(!slow) timer=setTimeout(loop, CYCLE); }}
function stopLoop(){{ if(timer){{ clearTimeout(timer); timer=null; }} }}
// It just runs, from load, for as long as the page is open.
//
// It used to wait on an IntersectionObserver and stop again whenever the
// figure left the viewport. Inside a srcdoc iframe that is a bad bet: the
// observer measures against the IFRAME's viewport, not the reader's, so
// whether it ever fires depends on how the embed happens to be sized. The
// animation is two seconds of CSS; it is not worth gating.
if(!slow) loop(); else arm(trace);

const SNAPSET=SNAPS;
let _remote=false;
function mark(year){{
  document.querySelectorAll('.pt').forEach(p=>
    p.classList.toggle('on', Number(p.dataset.year)===year));
}}
function pick(p){{
  const year=Number(p.dataset.year);
  mark(year);
  if(_remote) return;
  // the maps index their slider by offset from 1985, not by year
  try{{ parent.postMessage({{vvnMap:1, vvnMapYear:year-1985, vvnMapPlay:false}},'*'); }}catch(e){{}}
}}
function wire(){{
  document.querySelectorAll('.pt').forEach(p=>{{
    p.addEventListener('click',()=>pick(p));
    p.addEventListener('keydown',e=>{{
      if(e.key==='Enter'||e.key===' '){{e.preventDefault();pick(p);}} }});
  }});
}}
wire();
window.addEventListener('message',e=>{{
  const d=e.data; if(!d||!d.vvnMap) return;
  if(typeof d.vvnMapYear==='number'){{
    _remote=true;
    const y=1985+d.vvnMapYear;
    const close=SNAPSET.find(s=>s>=y && s>1985);
    mark(close===undefined?2025:close);
    _remote=false;
  }}
}});
(function(){{
  function h(){{var c=document.querySelector('.card');
    return Math.ceil(c.getBoundingClientRect().bottom+(window.pageYOffset||0)+2);}}
  function post(){{try{{parent.postMessage({{vvnMapHeight:h()}},'*');}}catch(e){{}}}}
  if(document.readyState==='complete')post();
  window.addEventListener('load',post);
  [200,800,1600,2600].forEach(t=>setTimeout(post,t));
  window.addEventListener('resize',post);
  try{{ if(typeof ResizeObserver==='function'){{ new ResizeObserver(post).observe(document.querySelector('.fig')||document.body); }} }}catch(e){{}}
}})();
</script>
</body></html>"""

OUT.write_text(html)
print(f"wrote {OUT.name} ({OUT.stat().st_size/1024:.0f} KB)")
print(f"  peak {pts[peak_i]['a']}-{pts[peak_i]['b']}: {peak:,.0f} ac")
print(f"  last {pts[last_i]['a']}-{pts[last_i]['b']}: {pts[last_i]['v']:,.0f} ac ({drop:.1f}% below)")
