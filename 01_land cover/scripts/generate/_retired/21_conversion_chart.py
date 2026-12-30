"""RETIRED. This drew the two conversion rates as lines with the gap
between them shaded. Figure 5 (22_conversion_3d.py) now makes the same
comparison as two hundred-cell panels beside the map, which shows what
the rates are shares OF -- the denominators are the reason farmland's
rate is the higher one, and a line chart cannot draw a denominator.
Nothing builds this; the code is kept because the series is current.

Figure 6 -- the two conversion rates, and the gap between them.

The finding in section 3 is a ratio, and a ratio is the one thing the acreage
figures cannot show: farmland and forest gave up almost exactly the same
number of acres, so any chart of acres draws two lines on top of each other
and says "these are the same". Dividing each by what it started with separates
them immediately, and the distance between the two lines IS the finding --
which is why the gap is shaded rather than left as empty paper.

Annual, not the nine snapshots. The rates are smooth and the series exists for
every year, so there is no reason to step it.

Both lines are revealed together by one clip wiping left to right. Drawing
them as two independent dash animations was the first approach and it is worse
for this chart: the moment the two fall a frame out of step the gap between
them -- the subject -- is wrong.
"""
import csv
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent / "assets"
ANN = ROOT / "_checkpoints" / "cumulative_annual"
DATA = ROOT.parent / "datasets"
OUT = ROOT / "maps" / "10_v8_fig6_conversion.html"
YEARS = list(range(1985, 2026))

SURFACE, INK, MUTED, RULE, HAIR, PLATE = (
    "#FBFAF6", "#222A24", "#656B62", "#861F41", "#DFDCD2", "#F3F1EA")
FOREST, FARM = "#2E7D5B", "#3E5FA3"
GAP = "#8E8AA8"            # the shading between them: neither cover's color

# ---------------------------------------------------------------- the data
base = {"forest": 0.0, "farm": 0.0}
with (DATA / "county_cover_by_year.csv").open() as fh:
    for r in csv.DictReader(fh):
        if int(r["year"]) == 1985:
            base["forest"] += float(r["forest"] or 0)
            base["farm"] += float(r["ag"] or 0)

ac_for, ac_farm = [], []
for y in YEARS:
    src = json.loads((ANN / f"{y}.json").read_text())["cum_src"]
    ac_for.append(sum(v[0] for v in src.values()))
    ac_farm.append(sum(v[1] for v in src.values()))
rate_for = [100 * a / base["forest"] for a in ac_for]
rate_farm = [100 * a / base["farm"] for a in ac_farm]
assert abs(rate_for[-1] - 2.57) < 0.02 and abs(rate_farm[-1] - 7.13) < 0.02, \
    (rate_for[-1], rate_farm[-1])
RATIO = rate_farm[-1] / rate_for[-1]

W, H = 1000, 400
PAD_L, PAD_R, PAD_T, PAD_B = 52, 128, 30, 48
gw, gh = W - PAD_L - PAD_R, H - PAD_T - PAD_B
YMAX = 8.0


def X(i):
    return PAD_L + gw * i / (len(YEARS) - 1)


def Y(v):
    return PAD_T + gh * (1 - v / YMAX)


grid = "".join(
    f'<line x1="{PAD_L}" y1="{Y(v):.1f}" x2="{W-PAD_R}" y2="{Y(v):.1f}" '
    f'stroke="{HAIR}" stroke-width="1"/>'
    f'<text x="{PAD_L-9}" y="{Y(v)+3.5:.1f}" text-anchor="end" font-size="10.5" '
    f'fill="{MUTED}">{v:.0f}%</text>'
    for v in range(0, int(YMAX) + 1, 2))

ticks = "".join(
    f'<text x="{X(YEARS.index(y)):.1f}" y="{H-PAD_B+19:.1f}" text-anchor="middle" '
    f'font-size="10.5" fill="{MUTED}">{y}</text>'
    for y in range(1985, 2026, 5))

line = lambda s: " ".join(("M" if i == 0 else "L") + f"{X(i):.1f},{Y(v):.1f}"
                          for i, v in enumerate(s))
# the gap, as one closed shape: out along farmland, back along forest
band = (" ".join(("M" if i == 0 else "L") + f"{X(i):.1f},{Y(v):.1f}"
                 for i, v in enumerate(rate_farm))
        + " " + " ".join(f"L{X(i):.1f},{Y(v):.1f}"
                         for i, v in reversed(list(enumerate(rate_for)))) + " Z")

# per-year hit strips for the hover, and the guide that follows them
hits = "".join(
    f'<rect class="hit" data-i="{i}" x="{X(i)-gw/(len(YEARS)-1)/2:.1f}" y="{PAD_T}" '
    f'width="{gw/(len(YEARS)-1):.1f}" height="{gh}" fill="transparent"/>'
    for i in range(len(YEARS)))

html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Figure 6</title>
<style>
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:transparent;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}}
.card{{background:{SURFACE};color:{INK};position:relative}}
.figname{{text-transform:none;letter-spacing:0;font-weight:600;color:{INK}}}
.figname::before{{content:"·";padding:0 9px;opacity:.5}}
.figrub{{font:800 17px/1.15 "Libre Franklin",sans-serif;letter-spacing:.045em;
  text-transform:uppercase;color:{RULE};margin-bottom:6px}}
.figsub{{font-size:12.5px;color:{MUTED};margin:0 0 2px}}
svg{{display:block;width:100%;height:auto;overflow:visible}}

/* The animated state is opt-in, added by script, so the chart's DEFAULT is
   the finished chart. A figure whose resting style is "not yet drawn" renders
   blank for anyone whose animation never runs. */
.card.anim .reveal{{clip-path:url(#revclip)}}
.card.anim .rev{{transform:scaleX(0);transform-origin:{PAD_L}px 0;
  animation:wipe 2.2s cubic-bezier(.35,0,.25,1) .15s forwards}}
@keyframes wipe{{to{{transform:scaleX(1)}}}}
.card.anim .late{{opacity:0;animation:fadein .5s ease-out 2.25s forwards}}
@keyframes fadein{{to{{opacity:1}}}}

.hit{{cursor:crosshair}}
#guide{{opacity:0;transition:opacity .1s}}
#guide.on{{opacity:1}}
.callout{{display:flex;align-items:baseline;gap:14px;padding:6px 0 2px}}
.callout b{{font:800 29px/1 "Libre Franklin",sans-serif;color:{RULE};
  font-variant-numeric:tabular-nums;letter-spacing:-.02em}}
.callout span{{font-size:12.5px;color:{MUTED};line-height:1.45}}
.key{{display:flex;flex-wrap:wrap;gap:6px 18px;padding:9px 0 2px;
  font-size:12px;color:{MUTED}}}
.key i{{display:inline-block;width:12px;height:12px;border-radius:2px;
  margin-right:6px;vertical-align:-2px}}
.foot{{margin-top:11px;padding:9px 11px;font-size:11px;color:{MUTED};
  line-height:1.5;border:1px dashed {HAIR};border-left:3px solid {RULE};
  background:rgba(134,31,65,.03)}}
.foot a{{color:{RULE};font-weight:700;text-decoration:none;
  border-bottom:1px solid rgba(134,31,65,.35)}}
.tip{{position:absolute;z-index:9;pointer-events:none;opacity:0;
  transition:opacity .1s;background:{SURFACE};border:1px solid {HAIR};
  border-left:3px solid {RULE};padding:.55rem .7rem;font-size:12px;
  line-height:1.55;color:{INK};min-width:200px;
  box-shadow:0 8px 24px rgba(34,42,36,.18)}}
.tip.on{{opacity:1}}
.tip b{{display:block;font-size:12.5px;margin-bottom:.3rem}}
.tip .r{{display:flex;align-items:baseline;gap:6px}}
.tip .r i{{width:9px;height:9px;border-radius:2px;flex:none}}
.tip .n{{font-variant-numeric:tabular-nums;font-weight:700;margin-left:auto}}
</style></head><body>
<div class="card" id="card">
  <div class="figrub">Figure 6<span class="figname">Conversion rates, 1985–2025</span></div>
  <p class="figsub">The share of Virginia's 1985 farmland, and of its 1985
    forest, that had been classified as developed by each year.</p>

  <svg id="chart" viewBox="0 0 {W} {H}" role="img"
       aria-label="Two line chart, 1985 to 2025, of the share of Virginia's 1985
                   farmland and 1985 forest since classified as developed. Farmland
                   rises to {rate_farm[-1]:.1f} percent and forest to
                   {rate_for[-1]:.1f} percent, a gap that widens throughout and ends
                   at {RATIO:.1f} times.">
    <defs><clipPath id="revclip">
      <rect class="rev" x="{PAD_L}" y="0" width="{gw}" height="{H}"/>
    </clipPath></defs>
    {grid}
    <g class="reveal">
      <path d="{band}" fill="{GAP}" fill-opacity="0.16"/>
      <path d="{line(rate_farm)}" fill="none" stroke="{FARM}" stroke-width="2.6"
            stroke-linejoin="round" stroke-linecap="round"/>
      <path d="{line(rate_for)}" fill="none" stroke="{FOREST}" stroke-width="2.6"
            stroke-linejoin="round" stroke-linecap="round"/>
    </g>
    <line x1="{PAD_L}" y1="{Y(0):.1f}" x2="{W-PAD_R}" y2="{Y(0):.1f}"
          stroke="{MUTED}" stroke-width="1.2"/>
    {ticks}

    <!-- the two endpoints and the ratio, which only mean anything once the
         lines have arrived, so they wait for them -->
    <g class="late">
      <circle cx="{X(len(YEARS)-1):.1f}" cy="{Y(rate_farm[-1]):.1f}" r="4.5"
              fill="{FARM}" stroke="{SURFACE}" stroke-width="2"/>
      <circle cx="{X(len(YEARS)-1):.1f}" cy="{Y(rate_for[-1]):.1f}" r="4.5"
              fill="{FOREST}" stroke="{SURFACE}" stroke-width="2"/>
      <text x="{X(len(YEARS)-1)+10:.1f}" y="{Y(rate_farm[-1])-1:.1f}"
            font-size="13" font-weight="800" fill="{FARM}">{rate_farm[-1]:.1f}%</text>
      <text x="{X(len(YEARS)-1)+10:.1f}" y="{Y(rate_farm[-1])+13:.1f}"
            font-size="10.5" fill="{MUTED}">of 1985 farmland</text>
      <text x="{X(len(YEARS)-1)+10:.1f}" y="{Y(rate_for[-1])+4:.1f}"
            font-size="13" font-weight="800" fill="{FOREST}">{rate_for[-1]:.1f}%</text>
      <text x="{X(len(YEARS)-1)+10:.1f}" y="{Y(rate_for[-1])+18:.1f}"
            font-size="10.5" fill="{MUTED}">of 1985 forest</text>
      <!-- the gap itself, measured -->
      <line x1="{X(len(YEARS)-1)-26:.1f}" y1="{Y(rate_farm[-1]):.1f}"
            x2="{X(len(YEARS)-1)-26:.1f}" y2="{Y(rate_for[-1]):.1f}"
            stroke="{RULE}" stroke-width="1.2"/>
      <text x="{X(len(YEARS)-1)-32:.1f}"
            y="{(Y(rate_farm[-1])+Y(rate_for[-1]))/2+4:.1f}" text-anchor="end"
            font-size="13" font-weight="800" fill="{RULE}">{RATIO:.1f}×</text>
      <text x="{X(len(YEARS)-1)-32:.1f}"
            y="{(Y(rate_farm[-1])+Y(rate_for[-1]))/2+18:.1f}" text-anchor="end"
            font-size="10.5" fill="{MUTED}">the rate</text>
    </g>

    <g id="guide">
      <line id="gline" y1="{PAD_T}" y2="{PAD_T+gh}" stroke="{INK}"
            stroke-width="1" stroke-dasharray="2 2" opacity=".45"/>
      <circle id="gfarm" r="4" fill="{FARM}" stroke="{SURFACE}" stroke-width="1.6"/>
      <circle id="gfor" r="4" fill="{FOREST}" stroke="{SURFACE}" stroke-width="1.6"/>
    </g>
    {hits}
  </svg>

  <div class="callout"><b>{RATIO:.1f}&times;</b>
    <span>Virginia has developed {rate_farm[-1]:.1f}% of the farmland it had in
    1985 and {rate_for[-1]:.1f}% of the forest &mdash; nearly the same acreage
    from each, out of very different starting stocks.</span></div>

  <div class="key">
    <span><i style="background:{FARM}"></i>Share of 1985 farmland developed</span>
    <span><i style="background:{FOREST}"></i>Share of 1985 forest developed</span>
    <span><i style="background:{GAP};opacity:.3"></i>The gap between them</span>
  </div>

  <div class="tip" id="tip" role="status" aria-live="polite"></div>
</div>
<script>
'use strict';
const YEARS={json.dumps(YEARS)};
const ACF={json.dumps([round(a) for a in ac_for])};
const ACA={json.dumps([round(a) for a in ac_farm])};
const RF={json.dumps([round(v, 3) for v in rate_for])};
const RA={json.dumps([round(v, 3) for v in rate_farm])};
const PX={json.dumps([round(X(i), 1) for i in range(len(YEARS))])};
const PYF={json.dumps([round(Y(v), 1) for v in rate_for])};
const PYA={json.dumps([round(Y(v), 1) for v in rate_farm])};
const card=document.getElementById('card'), tip=document.getElementById('tip');
const guide=document.getElementById('guide'), svg=document.getElementById('chart');
const fmt=n=>n.toLocaleString('en-US');

function show(i){{
  document.getElementById('gline').setAttribute('x1',PX[i]);
  document.getElementById('gline').setAttribute('x2',PX[i]);
  const gf=document.getElementById('gfor'), ga=document.getElementById('gfarm');
  gf.setAttribute('cx',PX[i]); gf.setAttribute('cy',PYF[i]);
  ga.setAttribute('cx',PX[i]); ga.setAttribute('cy',PYA[i]);
  guide.classList.add('on');
  tip.innerHTML='<b>'+YEARS[i]+'</b>'
    +'<div class="r"><i style="background:{FARM}"></i>Former farmland developed'
      +'<span class="n">'+fmt(ACA[i])+' ac</span></div>'
    +'<div class="r" style="color:{MUTED}">share of 1985 farmland'
      +'<span class="n">'+RA[i].toFixed(2)+'%</span></div>'
    +'<div class="r" style="margin-top:.3rem"><i style="background:{FOREST}"></i>'
      +'Former forest developed<span class="n">'+fmt(ACF[i])+' ac</span></div>'
    +'<div class="r" style="color:{MUTED}">share of 1985 forest'
      +'<span class="n">'+RF[i].toFixed(2)+'%</span></div>';
  tip.classList.add('on');
  // placed from the guide's position in the SVG's own box, scaled to the page
  const r=svg.getBoundingClientRect(), b=card.getBoundingClientRect();
  const k=r.width/{W};
  // past the middle it opens to the LEFT, not just when it would overflow:
  // the right of this chart is where the endpoint labels and the ratio live,
  // which is the one part a tooltip must not cover.
  const right = i < YEARS.length*0.55;
  let left = right ? r.left-b.left+PX[i]*k+12
                   : r.left-b.left+PX[i]*k-tip.offsetWidth-12;
  if(left+tip.offsetWidth>b.width-8) left=b.width-tip.offsetWidth-8;
  tip.style.left=Math.max(8,left)+'px';
  tip.style.top=(r.top-b.top+Math.min(PYF[i],PYA[i])*k-10)+'px';
}}
function hide(){{ tip.classList.remove('on'); guide.classList.remove('on'); }}
document.querySelectorAll('.hit').forEach(function(h){{
  const i=+h.dataset.i;
  h.addEventListener('mouseenter',()=>show(i));
  h.addEventListener('click',()=>show(i));
}});
svg.addEventListener('mouseleave',hide);

// Replays on the pace chart's cadence, so the three charts in this article
// behave the same way. Clearing the class is not optional: re-adding one that
// is already present never restarts a CSS animation.
const SLOW=matchMedia('(prefers-reduced-motion: reduce)').matches;
function replay(){{
  card.classList.remove('anim');
  void card.getBoundingClientRect();
  card.classList.add('anim');
}}
if(!SLOW){{ replay(); setInterval(replay, 5600); }}

function post(){{
  // the card's box only -- see the note in 20_composition_chart.py: maxing
  // this against scrollHeight is a ratchet the frame can never climb down
  try{{ const f=document.querySelector('.card');
    if(!f) return;
    parent.postMessage({{vvnMapHeight: Math.ceil(
      f.getBoundingClientRect().bottom + (window.pageYOffset||0) + 2)}},'*');
  }}catch(e){{}}
}}
window.addEventListener('load',post);
window.addEventListener('resize',post);
if(typeof ResizeObserver==='function') new ResizeObserver(post).observe(document.documentElement);
[0,200,800,1600].forEach(t=>setTimeout(post,t));
</script>
</body></html>"""

OUT.write_text(html)
print(f"wrote {OUT.name}  ({len(html)//1024} KB)")
print(f"  1985 base: forest {base['forest']:,.0f} ac, farmland {base['farm']:,.0f} ac")
print(f"  2025: forest {rate_for[-1]:.2f}% ({ac_for[-1]:,.0f} ac), "
      f"farmland {rate_farm[-1]:.2f}% ({ac_farm[-1]:,.0f} ac), ratio {RATIO:.2f}x")
