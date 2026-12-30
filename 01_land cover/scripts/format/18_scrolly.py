"""A scrolling version of the article: the figure stays, the text moves past it.

Built after aquazonia.ambiental.media, which is in ../references/reference/.

It is derived from the finished article rather than written again. Step 15
renders virginia_land_cover_1985_2025.html; this reads that file, cuts it at
its six figures, and re-lays the same pieces as a pinned stage with the prose
scrolling beside it. The figures are the article's own srcdoc iframes, moved
across whole.

Deriving beats duplicating. An earlier version carried its own copy of the
headings and a shortened paragraph for each figure, which meant every edit to
the article had to be made twice and the two drifted apart within a day. Now
there is one source of words and one source of figures, and this file only
decides where they sit.

Every figure is in the DOM at once and crossfaded, rather than swapped into one
frame. Swapping a srcdoc reloads the document, which would restart each
figure's animation from zero every time the reader scrolled back to it.
"""
import html as _html
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
TOPIC = HERE.parent.parent
ARTICLE = TOPIC / "virginia_land_cover_1985_2025.html"
OUT = TOPIC
STEM = "virginia_land_cover_scroll"

INK, MUTED, RULE, HAIR, PAPER = "#222A24", "#656B62", "#861F41", "#DFDCD2", "#FBFAF6"
PLATE = "#F3F1EA"

# One set of measurements for both columns. They are here rather than inline
# so the figure grid and the narrative grid cannot drift apart.
SHELL, NARR, GAP = 1380, 400, 48
STACK = SHELL - 140          # below this the two columns stop fitting

FIG = re.compile(r'<div class="map-card">\s*(<iframe.*?</iframe>)\s*</div>', re.S)
NOTE = re.compile(r'\s*(<div class="vvn-note">.*?</div>)', re.S)

CSS = """
*{{box-sizing:border-box}}
body{{margin:0;background:{PAPER};color:{INK}}}

/* the prose column, for the parts of the article that are not figures */
.prose{{max-width:46rem;margin:0 auto;padding:0 24px}}
.prose h1{{font:800 clamp(32px,5.4vw,54px)/1.08 var(--vvn-sans);
  letter-spacing:-.025em;margin:0 0 .6rem}}
.lede{{padding:11vh 0 7vh}}
.hint{{display:flex;align-items:center;gap:9px;font-size:13px;color:{MUTED};
  margin-top:30px}}
.hint i{{display:block;width:1px;height:26px;background:{RULE};
  animation:drop 1.7s ease-in-out infinite}}
@keyframes drop{{0%,100%{{transform:translateY(-5px);opacity:.3}}
  50%{{transform:translateY(5px);opacity:1}}}}

/* the stage is pinned; the steps slide past it */
.scrolly{{position:relative}}
.stage{{position:sticky;top:0;height:100vh;display:flex;align-items:center;
  justify-content:center;overflow:hidden;
  border-top:1px solid {HAIR};border-bottom:1px solid {HAIR}}}
.fig{{position:absolute;inset:0;display:flex;align-items:center;
  opacity:0;transition:opacity .45s ease;pointer-events:none}}
.fig.on{{opacity:1;pointer-events:auto}}

/* The narrative sits BESIDE the figure, and the two are aligned by sharing
   one grid. .figin and .step are given the same max-width, the same side
   padding, the same gap and the same two columns, so the narrative column
   and the figure column start and end on exactly the same pixels however
   wide the window is. An earlier version right-aligned the figure and
   centered the cards in a container of a different width, which lined up at
   one window size and overlapped at others. */
.figin,.step{{width:100%;max-width:{SHELL}px;margin:0 auto;padding:0 24px;
  display:grid;grid-template-columns:{NARR}px minmax(0,1fr);
  gap:{GAP}px;align-items:center}}
.figin > iframe{{grid-column:2;justify-self:center;display:block;width:100%;
  border:0;transform-origin:center center}}

.steps{{position:relative;z-index:2;pointer-events:none}}
.step{{min-height:98vh}}
.card{{grid-column:1;pointer-events:auto;background:{PAPER};
  border:1px solid {HAIR};border-left:3px solid {RULE};
  padding:20px 22px;box-shadow:0 10px 30px rgba(34,42,36,.09);
  max-height:86vh;overflow-y:auto}}
.card > :first-child{{margin-top:0}}
.card > :last-child{{margin-bottom:0}}
.card h2{{font:800 20px/1.25 var(--vvn-sans);letter-spacing:-.015em;
  margin:0 0 .6rem;border:0;padding:0}}
.card p{{font-size:14.5px;line-height:1.62;margin:0 0 .7rem}}
.card .vvn-how{{font-size:13px;margin:.6rem 0}}
.card .vvn-note{{font-size:12px;margin:.7rem 0 0}}
.card .vvn-data{{display:none}}   /* the tables belong with the full article */

.outro{{padding:9vh 0 12vh}}
.outro .vvn-data{{display:block}}

/* Below the point where two columns stop fitting, the figure goes back to
   filling the stage and the cards ride over it, which is the only thing that
   works on a phone. */
@media (max-width:{STACK}px){{
  .figin,.step{{grid-template-columns:minmax(0,1fr);gap:0}}
  .figin > iframe,.card{{grid-column:1}}
  .figin > iframe{{max-width:750px}}
}}
@media (max-width:760px){{
  .stage{{height:74vh}}
  .step{{min-height:88vh}}
}}
@media (prefers-reduced-motion: reduce){{
  .stage{{position:static;height:auto}}
  .fig{{position:static;opacity:1;pointer-events:auto}}
  .fig:not(.on){{display:none}}
}}
"""

JS = r"""
'use strict';
// Which figure shows is decided by whichever step is nearest the middle of the
// screen. A plain "is it intersecting" test lights two at once wherever two
// steps overlap the viewport, which at this step height is most of the time.
var figs = [].slice.call(document.querySelectorAll('.fig'));
var steps = [].slice.call(document.querySelectorAll('.step'));
var cur = -1;
function show(i){
  if(i === cur) return;
  cur = i;
  figs.forEach(function(f, j){ f.classList.toggle('on', j === i); });
}
function pick(){
  var mid = window.innerHeight / 2, best = 0, bestd = Infinity;
  steps.forEach(function(s, j){
    var r = s.getBoundingClientRect();
    var d = Math.abs(r.top + r.height / 2 - mid);
    if(d < bestd){ bestd = d; best = j; }
  });
  show(best);
}
// Each figure is MEASURED, not assumed: read what it needs, give the frame
// exactly that, then scale it down only if it still will not fit the stage.
// Scaling keeps the legend; cropping loses it.
function sizeOne(fr){
  try{
    var d = fr.contentDocument;
    if(!d || !d.documentElement) return;
    var need = Math.ceil(d.documentElement.scrollHeight);
    if(!need) return;
    if(need !== fr._h){ fr._h = need; fr.style.height = need + 'px'; }
    var avail = document.querySelector('.stage').clientHeight - 20;
    // and to the width of the column it now sits in, which on a wide window
    // is narrower than the stage
    var box = fr.parentNode.getBoundingClientRect().width || fr.offsetWidth;
    var k = Math.min(1, avail / need);
    fr.style.transform = k < 1 ? 'scale(' + k.toFixed(4) + ')' : '';
  }catch(e){}
}
function fit(){ figs.forEach(function(f){ sizeOne(f.querySelector('iframe')); }); }
// A figure lays itself out after its own scripts run, and some wait on an
// image, so no fixed set of retries is enough. Watch each document instead.
figs.forEach(function(f){
  var fr = f.querySelector('iframe');
  function hook(){
    sizeOne(fr);
    try{
      if(typeof ResizeObserver === 'function'){
        new ResizeObserver(function(){ sizeOne(fr); })
          .observe(fr.contentDocument.documentElement);
      }
    }catch(e){}
  }
  fr.addEventListener('load', hook);
  if(fr.contentDocument && fr.contentDocument.readyState === 'complete') hook();
});
[60, 250, 700, 1500, 3000].forEach(function(t){ setTimeout(fit, t); });
var tick = false;
addEventListener('scroll', function(){
  if(tick) return;
  tick = true;
  requestAnimationFrame(function(){ tick = false; pick(); });
}, {passive:true});
addEventListener('resize', function(){ fit(); pick(); });
fit(); pick();
"""


def split_article(main: str):
    """The article, cut at its figures: (intro, [(prose, figure, note)], outro).

    The <section> wrappers go first. Quarto puts every heading inside one --
    `## ` becomes <section class="level2">, `### ` a level3 nested in it -- and
    cutting the body at figure boundaries slices straight through them. Each
    fragment then carries an opening tag without its close, or the reverse,
    and the browser repairs the damage by hoisting the prose out of the card
    it was placed in: the cards came out a couple of hundred pixels tall
    holding only a trailing note, while whole sections rendered full-width
    behind the figure. Flattening first costs nothing here, because this
    layout rebuilds the structure as cards anyway.
    """
    main = re.sub(r"</?section\b[^>]*>", "", main)
    parts, last = [], 0
    for m in FIG.finditer(main):
        parts.append(("prose", main[last:m.start()]))
        parts.append(("fig", m.group(1)))
        last = m.end()
    parts.append(("prose", main[last:]))

    # the prose BEFORE a figure belongs to it, and the note AFTER it does too
    intro = parts[0][1]
    out, before = [], intro
    for i in range(1, len(parts), 2):
        figure = parts[i][1]
        after = parts[i + 1][1]
        note_m = NOTE.match(after)
        note = note_m.group(1) if note_m else ""
        rest = after[note_m.end():] if note_m else after
        out.append((before, figure, note))
        before = rest
    return intro, out, before


def main():
    if not ARTICLE.exists():
        raise SystemExit(f"missing {ARTICLE.name}; run 15_build_pages.py first")
    art = ARTICLE.read_text()

    body = re.search(r"<main[^>]*>(.*)</main>", art, re.S)
    if not body:
        raise SystemExit("no <main> in the article")
    _, figures, outro = split_article(body.group(1))
    if len(figures) != 6:
        raise SystemExit(f"expected 6 figures, cut {len(figures)}")

    # the article's own stylesheets, so the prose reads the same in both
    styles = "\n".join(re.findall(r"<style[^>]*>.*?</style>", art, re.S))
    fonts = "\n".join(l for l in re.findall(r"<link[^>]*>", art)
                      if "fonts.g" in l)

    # the lede: the article's title block and everything before figure 1
    head_html, first_prose, _ = figures[0][0], None, None
    stage = "".join(f'<div class="fig"><div class="figin">{fig}</div></div>'
                    for _, fig, _ in figures)
    cards = "".join(
        f'<section class="step"><div class="card">{prose}{note}</div></section>'
        for prose, _, note in figures[1:])
    # figure 1's prose is the lede, so its card carries only its note
    cards = (f'<section class="step"><div class="card">{figures[0][2]}</div></section>'
             + cards)

    html = f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>A Satellite View of Virginia: Where Developed Land Expanded and What It Replaced, 1985–2025</title>
{fonts}
{styles}
<style>:root{{--vvn-sans:"Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}}
{CSS.format(INK=INK, MUTED=MUTED, RULE=RULE, HAIR=HAIR, PAPER=PAPER, PLATE=PLATE,
            SHELL=SHELL, NARR=NARR, GAP=GAP, STACK=STACK)}</style>
</head><body>

<div class="prose lede">{head_html}
  <div class="hint"><i></i> Scroll. The map stays; the story moves.</div>
</div>

<div class="scrolly">
  <div class="stage">{stage}</div>
  <div class="steps">{cards}</div>
</div>

<div class="prose outro">{outro}</div>

<script>{JS}</script>
</body></html>"""

    out = OUT / f"{STEM}.html"
    out.write_text(html)
    txt = len(re.sub(r"<[^>]+>", " ", re.sub(r"<iframe.*?</iframe>", "", html, flags=re.S)))
    print(f"wrote {out.parent.name}/{out.name}  "
          f"({out.stat().st_size // 1024} KB, {len(figures)} figures, "
          f"{txt:,} characters of prose carried over)")


if __name__ == "__main__":
    main()
