"""Figure 5 -- what the new development is made of, as a 100% stacked bar.

The one claim the maps cannot make. Every other figure in Section 2 answers
"how much" or "where"; this answers "of what kind", and it has to answer it for
all four classes at once, because the finding is about their proportions. A
reader who only sees the open-space map learns that open space is everywhere,
not that it is half of everything.

100% stacked rather than absolute. The absolute version is a cumulative curve
that keeps climbing in every class, which buries the actual movement: open
space fell from 71% to 51% in the first twenty years while the total was still
tripling. Normalizing to the full bar height puts the composition on the
vertical axis and the total in the label above each bar, so neither hides the
other. The ggplot reference in references/reference is the same treatment.

1985 is left off the axis. It is the baseline for "newly developed", so its
bar is zero by construction and a 100% stack of nothing is undefined.

Built from assets/_checkpoints/cumdev_class_annual, the same nine-snapshot
reduction behind the article's intensity table, so the numbers in the tooltips
are the numbers in the text.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
(ROOT / "maps").mkdir(parents=True, exist_ok=True)   # a fresh checkout has no assets/maps yet
CLS = ROOT / "_checkpoints" / "cumdev_class_annual"
OUT = ROOT / "maps" / "05_v8_fig5_composition.html"
SNAPS = list(range(1985, 2026, 5))

# Light, like the maps on either side of it. It was dark for a while, after
# the pace chart, which is the article's other non-map -- but the pace chart
# is one line and this is four stacked bands, and four bands of one hue need
# the full light-to-dark range to separate. On the dark card the densest class
# was a dark sliver on a dark ground, and the four legend swatches read as
# three. Two tonal flips inside one section was also one too many.
# Transparent, like Figure 5: the two charts share one format, and a card
# painted the same color as the page was only pretending not to be one.
# PLATE stays, for the few shapes that genuinely have to cover what is
# behind them -- the tooltips and the key's hover box.
CARD, FOOT = "transparent", "#F3F1EA"
PLATE = "#FBFAF6"
PAPER, DIM, LINE = "#222A24", "#656B62", "#DFDCD2"
AMBER = "#861F41"

# Four bands of one hue, walked in Lab so they stay apart. Lifted with the
# rest of the development palette, which costs a little separation and is
# worth it: the closest pair is 15.2 CIEDE2000 on normal vision, 13.7
# simulated protan and 12.1 deutan, against 16.2 / 15.8 / 13.4 before the
# lift -- and against 8.1 / 8.0 / 8.4 for the four-step ramp the maps used
# to use, which is the separation that actually failed on a stacked bar.
COL = ["#F7E2E9", "#D6A7B6", "#B36D85", "#8E3357"]
# Plain name first, example second, threshold only on hover (brief item 5).
NAME = ["Open space", "Low intensity", "Medium intensity", "High intensity"]
EG = ["golf courses, parks and lawns",
      "lower-density residential neighborhoods",
      "more densely developed neighborhoods",
      "commercial centers and large paved parking areas"]
TECH = ["under 20% of the ground is covered by hard surfaces",
        "20–49% of the ground is covered by hard surfaces",
        "50–79% of the ground is covered by hard surfaces",
        "80–100% of the ground is covered by hard surfaces"]

# ---------------------------------------------------------------- the data
acres = {}
for y in SNAPS:
    d = json.loads((CLS / f"{y}.json").read_text())
    acres[y] = [sum(v[i] for v in d.values()) for i in range(4)]

bars = [y for y in SNAPS if sum(acres[y]) > 0]
assert bars[0] == 1990 and bars[-1] == 2025, bars
TOT = {y: sum(acres[y]) for y in bars}
SHARE = {y: [100 * a / TOT[y] for a in acres[y]] for y in bars}

# the two numbers the chart is built to carry, read off the data not typed in
first, last = bars[0], bars[-1]
os_first, os_last = SHARE[first][0], SHARE[last][0]

W, H = 1000, 420
PAD_L, PAD_R, PAD_T, PAD_B = 54, 20, 46, 30
gw, gh = W - PAD_L - PAD_R, H - PAD_T - PAD_B
BW = gw / len(bars) * 0.62


def X(i):
    return PAD_L + gw * (i + 0.5) / len(bars) - BW / 2


def Y(pct):
    return PAD_T + gh * (1 - pct / 100)


grid = "".join(
    f'<line x1="{PAD_L}" y1="{Y(v):.1f}" x2="{W-PAD_R}" y2="{Y(v):.1f}" '
    f'stroke="{LINE}" stroke-width="1"/>'
    f'<text x="{PAD_L-10}" y="{Y(v)+3.5:.1f}" text-anchor="end" font-size="10.5" '
    f'fill="{DIM}">{v}%</text>'
    for v in range(0, 101, 25))

# The bars grow out of the axis in the order the years came, which is the
# only animation this chart has any business doing: the finding is that the
# mix moved early and then stopped moving, and watching the stacks arrive
# left to right is that sentence. Nothing morphs and nothing reorders -- each
# bar simply rises to the height it already had.
#
# Each year is one <g> scaled about the baseline, so a single transform
# carries all four of its segments. The labels are a separate <g> that fades
# in after its bar has landed: scaling text looks like a zoom, not a bar.
STAGGER, GROW = 0.085, 0.52          # seconds per bar, and how long one takes

segs, ticks, totals = [], [], []
for i, y in enumerate(bars):
    base = 0.0
    rects, inlabs = [], []
    delay = 0.12 + i * STAGGER
    for c in range(4):
        pct = SHARE[y][c]
        y0, y1 = Y(base + pct), Y(base)
        rects.append(
            f'<rect class="seg" data-y="{y}" data-c="{c}" '
            f'x="{X(i):.1f}" y="{y0:.1f}" width="{BW:.1f}" height="{y1-y0:.1f}" '
            f'fill="{COL[c]}" tabindex="0" role="button" '
            f'aria-label="{y}, {NAME[c]}: {acres[y][c]:,.0f} acres, '
            f'{pct:.1f} percent of new development"/>')
        # the label only fits inside a segment that is tall enough for it
        if pct >= 9:
            inlabs.append(
                f'<text x="{X(i)+BW/2:.1f}" y="{(y0+y1)/2+4:.1f}" '
                f'text-anchor="middle" font-size="11.5" font-weight="700" '
                f'fill="{"#FFFFFF" if c == 3 else "#4A2030"}">{pct:.0f}%</text>')
        base += pct
    segs.append(
        f'<g class="bar" style="--d:{delay:.3f}s;'
        f'transform-origin:{X(i)+BW/2:.1f}px {Y(0):.1f}px">'
        + "".join(rects) + '</g>'
        + f'<g class="inlab" style="--d:{delay+GROW*0.55:.3f}s">'
        + "".join(inlabs) + '</g>')
    ticks.append(f'<text x="{X(i)+BW/2:.1f}" y="{H-PAD_B+20:.1f}" text-anchor="middle" '
                 f'font-size="11" fill="{DIM}">{y}</text>')
    totals.append(f'<text class="tot" style="--d:{delay+GROW*0.55:.3f}s" '
                  f'x="{X(i)+BW/2:.1f}" y="{PAD_T-11:.1f}" text-anchor="middle" '
                  f'font-size="11" font-weight="700" fill="{PAPER}">'
                  f'{TOT[y]/1000:.0f}K</text>')
LAST = 0.12 + (len(bars) - 1) * STAGGER + GROW      # when the chart is whole

key = "".join(
    f'<span class="k" data-c="{c}" tabindex="0">'
    f'<i style="background:{COL[c]}"></i>{NAME[c]}'
    f'<em> — {EG[c]}</em>'
    f'<span class="kt">{NAME[c]}: {TECH[c]}.</span></span>'
    for c in range(4))

html = f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Figure 5</title>
<style>
*{{box-sizing:border-box}}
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
.seg{{cursor:pointer;outline:none;transition:opacity .12s}}
.card.dim .seg{{opacity:.22}}
.card.dim .seg.on{{opacity:1}}
.seg:focus-visible{{stroke:{AMBER};stroke-width:2}}
.inlab{{pointer-events:none;transition:opacity .12s}}
.card.dim .inlab{{opacity:.25}}

/* Each bar grows out of the axis, in year order. The transform is on the
   group, about the baseline, so the four segments of a year rise together
   and keep their proportions the whole way up -- the composition is readable
   before the bar has finished arriving. */
/* The animated state is opt-in, added by script. The chart's DEFAULT is the
   finished chart: putting scaleY(0) in the resting rule means an empty figure
   for anyone whose animation never runs, and a figure that renders blank when
   something goes wrong is a worse failure than one that never moves. */
.card.anim .bar{{transform:scaleY(0);
  animation:grow {GROW}s cubic-bezier(.2,.85,.3,1) var(--d) forwards}}
@keyframes grow{{to{{transform:scaleY(1)}}}}
.card.anim .inlab,.card.anim .tot{{opacity:0;
  animation:fadein .34s ease-out var(--d) forwards}}
@keyframes fadein{{to{{opacity:1}}}}

/* the key doubles as the filter and as the place the thresholds live */
.key{{display:flex;flex-wrap:wrap;gap:6px 20px;padding:10px 0 2px;
  font-size:12px;color:{DIM}}}
.k{{display:flex;align-items:center;gap:7px;cursor:pointer;position:relative;
  outline:none;border-bottom:1px dotted transparent}}
.k:hover,.k:focus-visible{{color:{PAPER};border-bottom-color:{AMBER}}}
.k.on{{color:{PAPER}}}
.k i{{width:11px;height:11px;border-radius:2px;flex:none}}
.k em{{font-style:normal;opacity:.72}}
.kt{{position:absolute;left:0;bottom:1.7em;z-index:5;width:max(210px,100%);
  background:{PLATE};border:1px solid {LINE};border-left:2px solid {AMBER};
  box-shadow:0 8px 22px rgba(34,42,36,.16);
  padding:.5rem .6rem;font-size:11px;line-height:1.45;color:{PAPER};
  opacity:0;visibility:hidden;transition:opacity .12s,visibility .12s;
  pointer-events:none}}
.k:hover .kt,.k:focus-visible .kt{{opacity:1;visibility:visible}}

.tip{{position:absolute;z-index:9;pointer-events:none;opacity:0;
  transition:opacity .1s;background:{PLATE};border:1px solid {LINE};
  border-left:3px solid {AMBER};padding:.55rem .7rem;font-size:12px;
  line-height:1.5;color:{PAPER};min-width:168px;
  box-shadow:0 8px 24px rgba(34,42,36,.18)}}
.tip.on{{opacity:1}}
.tip b{{display:block;font-size:12.5px;margin-bottom:.25rem}}
.tip .n{{font-variant-numeric:tabular-nums;font-weight:700;color:{AMBER}}}

.callout{{display:flex;align-items:baseline;gap:14px;padding:6px 0 2px}}
.callout b{{font:800 29px/1 "Libre Franklin",sans-serif;color:{AMBER};
  font-variant-numeric:tabular-nums;letter-spacing:-.02em}}
.callout span{{font-size:12.5px;color:{DIM};line-height:1.45}}
.foot{{margin-top:11px;padding:9px 11px;font-size:11px;color:{DIM};
  line-height:1.5;border:1px dashed {LINE};border-left:3px solid {AMBER};
  background:rgba(134,31,65,.03)}}
.foot a{{color:{AMBER};font-weight:700;text-decoration:none;
  border-bottom:1px solid rgba(134,31,65,.35)}}
.foot a:hover{{border-bottom-color:{AMBER}}}
@media (max-width:620px){{ .k em{{display:none}} }}
</style></head><body>
<div class="card" id="card">
  <div class="pad">
    <div class="figrub">Figure 6<span class="figname">Developed open space is about half of new development, and the mix has been stable since 2010</span></div>
    <p class="figsub">Each bar is all of the land developed since 1985 as it stood in that
      year, divided into the four classes. The number above the bar is the total.</p>
  </div>
  <div class="pad" style="padding-top:8px">
  <svg id="chart" viewBox="0 0 {W} {H}" role="img"
       aria-label="One hundred percent stacked bar chart of cumulative new development
                   by class, 1990 to 2025. Developed open space falls from
                   {os_first:.0f} percent of the total in {first} to about
                   {os_last:.0f} percent from 2005 onward, while low and medium
                   intensity rise and high intensity stays near 4 percent.">
    {grid}
    {''.join(totals)}
    {''.join(segs)}
    <line x1="{PAD_L}" y1="{Y(0):.1f}" x2="{W-PAD_R}" y2="{Y(0):.1f}"
          stroke="{DIM}" stroke-width="1.2"/>
    {''.join(ticks)}
  </svg>
  </div>
  <div class="callout"><b>{os_last:.0f}%</b>
    <span>of the land Virginia has developed since 1985 is open space &mdash;
    down from {os_first:.0f}% in {first}, and steady since 2005.</span></div>
  <div class="key" id="key">{key}</div>
  <div class="tip" id="tip" role="status" aria-live="polite"></div>
</div>
<script>
'use strict';
const ACRES={json.dumps({str(y): [round(a) for a in acres[y]] for y in bars})};
const SHARE={json.dumps({str(y): [round(p, 1) for p in SHARE[y]] for y in bars})};
const TOT={json.dumps({str(y): round(TOT[y]) for y in bars})};
const NAME={json.dumps(NAME)}, EG={json.dumps(EG)}, TECH={json.dumps(TECH)};
const card=document.getElementById('card'), tip=document.getElementById('tip');
const segs=[].slice.call(document.querySelectorAll('.seg'));
const fmt=n=>n.toLocaleString('en-US');

function show(el){{
  const y=el.dataset.y, c=+el.dataset.c;
  tip.innerHTML='<b>'+y+' &middot; '+NAME[c]+'</b>'
    +'<span class="n">'+fmt(ACRES[y][c])+'</span> acres<br>'
    +'<span class="n">'+SHARE[y][c].toFixed(1)+'%</span> of the '
    +fmt(TOT[y])+' acres developed since 1985<br>'
    +'<span style="opacity:.75">'+TECH[c]+'</span>';
  // placed against the card, from the block's own box, so it follows the
  // bar rather than the pointer and never leaves the figure
  const r=el.getBoundingClientRect(), b=card.getBoundingClientRect();
  tip.classList.add('on');
  const tw=tip.offsetWidth, th=tip.offsetHeight;
  let left=r.left-b.left+r.width/2-tw/2;
  left=Math.max(8, Math.min(b.width-tw-8, left));
  let top=r.top-b.top-th-9;
  if(top<4) top=r.bottom-b.top+9;
  tip.style.left=left+'px'; tip.style.top=top+'px';
}}
function hide(){{ tip.classList.remove('on'); }}
segs.forEach(function(s){{
  s.addEventListener('mouseenter',()=>show(s));
  s.addEventListener('focus',()=>show(s));
  s.addEventListener('mouseleave',hide);
  s.addEventListener('blur',hide);
  // touch: a tap reads the block instead of trying to hover it
  s.addEventListener('click',function(e){{ e.preventDefault(); show(s); }});
}});
card.addEventListener('mouseleave',hide);

// the key filters: hovering a class pulls that band out of all eight bars, so
// a reader can follow one class across time without reading eight stacks
let held=-1;
function band(c){{
  held=c;
  card.classList.toggle('dim', c>=0);
  segs.forEach(s=>s.classList.toggle('on', +s.dataset.c===c));
  document.querySelectorAll('.k').forEach(k=>
    k.classList.toggle('on', +k.dataset.c===c));
}}
document.querySelectorAll('.k').forEach(function(k){{
  const c=+k.dataset.c;
  k.addEventListener('mouseenter',()=>band(c));
  k.addEventListener('focus',()=>band(c));
  k.addEventListener('mouseleave',()=>band(-1));
  k.addEventListener('blur',()=>band(-1));
  k.addEventListener('click',()=>band(held===c?-1:c));
  k.addEventListener('keydown',function(e){{
    if(e.key==='Enter'||e.key===' '){{ e.preventDefault(); band(held===c?-1:c); }}
  }});
}});

// The bars replay on a loop, the way the pace chart in this same section
// does, and on the same 4.6s cycle so the two read as one pair rather than
// two unrelated animations. It runs from load rather than waiting to be
// scrolled into view: inside a srcdoc iframe an IntersectionObserver
// measures against the IFRAME's viewport, not the reader's, so whether it
// ever fires depends on how the embed happens to be sized.
const SLOW=matchMedia('(prefers-reduced-motion: reduce)').matches;
const CYCLE=4600;
function replay(){{
  // clearing is not optional: re-adding a class that is already there never
  // restarts a CSS animation
  card.classList.remove('anim');
  void card.getBoundingClientRect();
  card.classList.add('anim');
}}
if(!SLOW){{ replay(); setInterval(replay, CYCLE); }}

// tell the page how tall the figure is, the way every other figure here does
// vvnMapHeight, not a name of this figure's own: the article listens for the
// one key every other figure sends, and a different one left the frame at its
// declared height with a band of empty page under the chart.
function post(){{
  // The card's own box, and ONLY that. Taking the larger of this and
  // documentElement.scrollHeight looks safer and is a ratchet: once the
  // parent has sized the frame to H, scrollHeight inside it is at least H,
  // so the reported height can never come back down. Content that got
  // shorter -- a footer removed -- left a band of empty frame under the
  // figure that nothing could reclaim.
  try{{ const f=document.querySelector('.card');
    if(!f) return;
    parent.postMessage({{vvnMapHeight: Math.ceil(
      f.getBoundingClientRect().bottom + (window.pageYOffset||0) + 2)}},'*');
  }}catch(e){{}}
}}
window.addEventListener('load',post);
window.addEventListener('resize',post);
if(typeof ResizeObserver==='function')
  new ResizeObserver(post).observe(document.documentElement);
[0,200,800,1600].forEach(t=>setTimeout(post,t));
</script>
</body></html>"""

OUT.write_text(html)
print(f"wrote {OUT.name}  ({len(html)//1024} KB)")
print(f"  bars {bars[0]}–{bars[-1]}  total {TOT[last]:,.0f} acres")
for y in bars:
    print(f"  {y}  {TOT[y]:9,.0f}  " +
          "  ".join(f"{NAME[c].split()[0]:6s}{SHARE[y][c]:5.1f}%" for c in range(4)))
