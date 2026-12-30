"""Figure 1 -- 1985 and 2025 land cover, wiped against each other.

After references/reference/sweep_change/build_landscape_animation.py. The
prototype pulled its three rasters back out of a built v8 report by regex; this
reads them from assets/frames, like every other step, so the figure depends on
the data rather than on the article that was made from it.

What it does, in order:

  recolor   the rasters carry Earth Engine's own palette. They are remapped to
             the article's colors by exact RGB match -- these are classified
             images with seven flat colors and no antialiasing, so a lookup is
             exact and a resample would invent classes between them.
  shade      the NASADEM hillshade multiplies both years identically, so the
             relief is a constant and only the land cover changes across the
             wipe. Clamped, so deep shadow never reads as a different class.
  tilt       rows are squashed to 0.72 and the whole thing rotated five degrees,
             which reads as a surface being looked across rather than a flat
             plate. It is NOT terrain: no DEM is involved, the land is flat, and
             the source note says so.
  plinth     a soft shadow and a few stacked copies of the silhouette make an
             edge, so the state reads as an object rather than a cut-out.

The wipe runs on its own: 1985 held, swept to 2025, held, swept back. Nothing
to press, because the comparison is the whole content of the figure.

Both years are drawn on the nine-snapshot footprint, so the two frames cover
identical ground and the wipe cannot reveal a difference that is only coverage.
"""
import base64, io, json, pathlib
import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
(ROOT / "maps").mkdir(parents=True, exist_ok=True)   # a fresh checkout has no assets/maps yet
MAPS = ROOT / "maps"
DATA = ROOT.parent / "datasets"

# The wipe shows where the cover changed; it cannot show how much. Two
# snapshots of the same seven classes, read off the same 27,375,151-acre
# footprint, go beside it so the reader has both at once.
BARS = [("Forest", "Forest", "#2E7D5B"),
        ("Agriculture", "Farmland", "#3E5FA3"),
        ("Developed", "Developed", "#B5527A"),
        ("Open water", "Open water", "#3FBEDC"),
        ("Wetlands", "Wetland", "#2FA89B"),
        ("Shrub/grass", "Shrub and grass", "#D9C23A"),
        ("Barren", "Bare ground", "#D98FB4")]
OUT = "09_v8_fig1_swipe.html"
WIDTH = 1500                      # the rasters are 3000px; half is plenty at 2x
TILT, ROTATE = 0.72, -5

INK, MUTED, RULE, HAIR, PLATE = "#222A24", "#656B62", "#861F41", "#DFDCD2", "#F3F1EA"

# Earth Engine's baked palette -> the article's. Same mapping the 2D maps use,
# so a reader moving between figures sees one set of colors.
LUT = {(0x23, 0x84, 0x43): (0x2E, 0x7D, 0x5B),   # forest
       (0xE6, 0xC8, 0x4F): (0x3E, 0x5F, 0xA3),   # farmland
       (0x8A, 0x6F, 0x5C): (0xB5, 0x52, 0x7A),   # developed
       (0xB8, 0xAA, 0x78): (0xD9, 0xC2, 0x3A),   # shrub and grass
       (0x55, 0xA8, 0xA2): (0x2F, 0xA8, 0x9B),   # wetland
       (0x47, 0x7B, 0xAC): (0x3F, 0xBE, 0xDC),   # open water
       (0x96, 0x96, 0x96): (0xD9, 0x8F, 0xB4)}   # bare ground
KEY = [("#B5527A", "Developed"), ("#2E7D5B", "Forest"), ("#3E5FA3", "Farmland"),
       ("#D9C23A", "Shrub and grass"), ("#2FA89B", "Wetland"),
       ("#3FBEDC", "Open water"), ("#D98FB4", "Bare ground")]


def recolor(cover, hill):
    a = np.array(cover.convert("RGBA"))
    rgb = a[:, :, :3]
    src = rgb.copy()
    for k, v in LUT.items():
        a[:, :, :3][np.all(src == k, axis=2)] = v
    # one hillshade, both years, so relief is constant across the wipe
    h = np.array(hill.convert("RGBA"))
    f = np.clip(h[:, :, 0].astype(float) / 181.0, 0.56, 1.22)
    f = np.where(h[:, :, 3] > 0, f, 1.0)
    lit = np.clip(a[:, :, :3] * f[:, :, None], 0, 255)
    # Washed toward the plate by the same 20% that 16_maps_3d applies as
    # BASE_MUTE. Without it this raster sat about 40 levels darker than
    # Figure 3's basemap, and the two maps of the same state read as two
    # different palettes on one page.
    plate = np.array([0xF3, 0xF1, 0xEA], float)
    a[:, :, :3] = (lit * (1 - 0.20) + plate * 0.20).astype(np.uint8)
    return Image.fromarray(a)


def present(layers):
    """Squash, rotate, and give the silhouette an edge and a shadow."""
    w, h = layers[0].size
    tilted = [im.resize((w, round(h * TILT)), Image.Resampling.NEAREST) for im in layers]
    rot = [im.rotate(ROTATE, expand=True, resample=Image.Resampling.BICUBIC)
           for im in tilted]
    box = rot[0].getbbox()
    rot = [im.crop(box) for im in rot]
    rw, rh = rot[0].size
    pad, depth = 26, 7
    size = (rw + pad * 2, rh + pad * 2 + depth)
    mask = rot[0].getchannel("A")
    sh = Image.new("L", size, 0)
    sh.paste(mask, (pad + 5, pad + depth + 7))
    sh = sh.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.26))
    shadow = Image.new("RGBA", size, (44, 46, 39, 0)); shadow.putalpha(sh)
    side = Image.new("RGBA", (rw, rh), (0x6B, 0x63, 0x55, 0)); side.putalpha(mask)
    out = []
    for im in rot:
        f = shadow.copy()
        for d in range(depth, 0, -1):
            f.alpha_composite(side, (pad, pad + d))
        f.alpha_composite(im, (pad, pad))
        out.append(f)
    return out


def uri(im):
    b = io.BytesIO()
    im.convert("RGB").save(b, format="JPEG", quality=86, optimize=True, progressive=True)
    jpg = b.getvalue()
    b2 = io.BytesIO()
    im.quantize(colors=96, method=Image.FASTOCTREE).save(b2, "PNG", optimize=True)
    png = b2.getvalue()
    # the plinth and shadow carry alpha, so PNG unless JPEG is dramatically smaller
    return "data:image/png;base64," + base64.b64encode(png).decode()


def main():
    f = ROOT / "frames"
    a = Image.open(f / "m5_cover_1985.png")
    b = Image.open(f / "m5_cover_2025.png")
    hill = Image.open(f / "m7_hillshade.png")
    if not (a.size == b.size == hill.size):
        raise SystemExit("the three rasters are not the same grid")
    am, bm = np.array(a.convert("RGBA"))[:, :, 3] > 0, np.array(b.convert("RGBA"))[:, :, 3] > 0
    if not np.array_equal(am, bm):
        raise SystemExit("1985 and 2025 cover different ground; the wipe would lie")
    print(f"  footprints identical: {am.sum():,} px in both years")

    scale = WIDTH / a.width
    small = [im.resize((WIDTH, round(a.height * scale)), Image.Resampling.NEAREST)
             for im in (a, b)]
    hs = hill.resize(small[0].size, Image.Resampling.BILINEAR)
    frames = present([recolor(im, hs) for im in small])
    old, new = (uri(im) for im in frames)
    fw, fh = frames[0].size

    # how much of each class changed, for the line under the figure
    def share(img):
        arr = np.array(img.convert("RGBA"))
        m = arr[:, :, 3] > 0
        px = arr[m][:, :3]
        out = {}
        for k in LUT:
            out[k] = int(np.all(px == k, axis=1).sum())
        return out, int(m.sum())
    s85, n85 = share(a)
    s25, _ = share(b)
    dev = (s25[(0x8A, 0x6F, 0x5C)] - s85[(0x8A, 0x6F, 0x5C)]) / n85 * 100
    forest = (s25[(0x23, 0x84, 0x43)] - s85[(0x23, 0x84, 0x43)]) / n85 * 100
    print(f"  developed +{dev:.1f} pts of the frame, forest {forest:+.1f} pts")

    areas = json.loads((DATA / "nlcd_class_areas.json").read_text())
    a85, a25 = areas["1985"], areas["2025"]
    t85, t25 = sum(a85.values()), sum(a25.values())
    # The two ends must be the same footprint; what that footprint IS comes
    # from the reduction, not from a number typed here. The literal 27375145
    # was pinned when the cover tables used a two-endpoint validity mask, and
    # it would have failed the moment the mask was unified -- a test asserting
    # a remembered answer rather than the property that has to hold.
    assert abs(t85 - t25) < 1.0, (t85, t25)
    print(f"  footprint {t85:,.0f} acres at both ends")
    rows, bd = [], []
    for src, name, col in BARS:
        p85, p25 = 100 * a85[src] / t85, 100 * a25[src] / t25
        bd.append({"n": name, "c": col, "a": round(p85, 4), "b": round(p25, 4)})
        rows.append(
            f"<div class='brow'><div class='bname'>{name}</div>"
            f"<div class='btrack'><i class='btick t85'></i><i class='btick t25'></i>"
            f"<div class='bfill' style='background:{col}'></div></div>"
            f"<div class='bpct'></div></div>")
    # the widest class in either year sets the scale, so the bars stay
    # proportional to one another rather than each filling its own row
    scale = max(max(d["a"], d["b"]) for d in bd)
    bardata = json.dumps({"rows": bd, "scale": round(scale, 4)})
    bars = ("<div class='bars'><div class='bhead'>"
            "<span class='btitle'>Share of Virginia\u2019s mapped area</span>"
            "<span class='byears'><b id='by85'>1985</b>"
            "<span class='barrow'>\u2192</span><b id='by25'>2025</b></span></div>"
            + "".join(rows) + "</div>")

    key = "".join(f"<span><i style='background:{c}'></i>{n}</span>" for c, n in KEY)
    html = f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Figure 1</title>
<style>
*{{box-sizing:border-box}}
/* Transparent, so the figure sits on whatever ground the page gives it.
   What is NOT transparent is each figure's own content: the land-cover
   base and the extruded blocks in Figures 3 and 6 are drawn solid onto
   the canvas and do not depend on this. */
html,body{{margin:0;padding:0;background:transparent;color:{INK};overflow-x:hidden;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}}
.figname{{text-transform:none;letter-spacing:0;font-weight:600;color:{INK}}}
.figname::before{{content:"·";padding:0 9px;opacity:.5}}
.figrub{{font:800 17px/1.15 "Libre Franklin",sans-serif;letter-spacing:.045em;
  text-transform:uppercase;color:{RULE};padding:0 0 12px}}
.stage{{position:relative;background:transparent;overflow:hidden;padding:14px 10px 8px}}
.frame{{position:relative;aspect-ratio:{fw} / {fh};width:88%;max-width:88%;margin:auto}}
.bars{{background:transparent;padding:2px 14px 14px}}
.bhead{{display:flex;justify-content:space-between;align-items:baseline;
  padding:0 0 7px;margin-bottom:9px;border-bottom:1px solid {HAIR}}}
.btitle{{font:700 11px/1.3 "Libre Franklin",sans-serif;letter-spacing:.09em;
  text-transform:uppercase;color:{INK}}}
.byears{{font:800 13px/1 "Libre Franklin",sans-serif;color:{RULE};
  font-variant-numeric:tabular-nums}}
.byears .barrow{{color:{MUTED};font-weight:400;padding:0 5px}}
.brow{{display:grid;grid-template-columns:118px 1fr 52px;align-items:center;
  gap:10px;padding:2.5px 0}}
.bname{{font-size:11.5px;color:{INK};text-align:right}}
.btrack{{position:relative;height:11px;background:#E6E3DA;border-radius:1px}}
.bfill{{height:100%;border-radius:1px;width:0}}
/* both measured years stay marked, so the bar is always read against where it
   started and where it ends rather than as a free-floating length */
.btick{{position:absolute;top:-2px;bottom:-2px;width:1px;background:#6E6E66;
  z-index:2}}
.btick.t25{{background:{RULE}}}
.bpct{{font:600 10px/11px "Libre Franklin",sans-serif;font-variant-numeric:tabular-nums;
  color:{MUTED};text-align:right}}
@media(max-width:560px){{
  .brow{{grid-template-columns:84px 1fr 46px;gap:7px}}
  .bname{{font-size:10.5px}}
}}
.frame img{{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;display:block}}
#wipe{{position:absolute;top:0;bottom:0;left:0;width:2px;background:#FBFAF6;
  box-shadow:0 0 4px rgba(34,42,36,.45);opacity:0;pointer-events:none}}
.ends{{position:absolute;top:12px;left:16px;right:16px;display:flex;
  justify-content:space-between;pointer-events:none}}
.ends div{{font:800 30px/1 "Libre Franklin",sans-serif;color:{RULE};
  font-variant-numeric:tabular-nums;letter-spacing:-.02em;
  text-shadow:0 0 4px {PLATE},0 0 7px {PLATE}}}
.ends .r{{text-align:right}}
.key{{display:flex;flex-wrap:wrap;gap:9px 14px;align-items:center;padding:11px 0 2px;
  font-size:11px;color:{MUTED}}}
.key i{{display:inline-block;width:13px;height:13px;border-radius:2px;
  border:1px solid rgba(34,42,36,.10);margin-right:5px;vertical-align:-2px}}
.src{{margin:10px 0 0;padding:10px 0 0;font-size:11px;color:{MUTED};line-height:1.5;
  border-top:1px solid {HAIR}}}
.src b{{font-weight:600;color:{INK}}}
@media(prefers-reduced-motion:reduce){{#wipe{{display:none}}}}
</style></head><body>
<div class="fig">
<div class="figrub">Figure 1<span class="figname">Less forest and farmland, more developed land</span></div>
<div class="stage">
  <div class="frame">
    <img id="old" alt="Virginia land cover in 1985" src="{old}">
    <img id="new" alt="Virginia land cover in 2025" src="{new}">
    <div id="wipe"></div>
  </div>
  <div class="ends"><div id="lab85">1985</div>
    <div class="r" id="lab25">2025</div></div>
</div>
{bars}
<div class="key">{key}</div>
</div>
<script>
'use strict';
// 1985 held, swept to 2025, held, then CUT back to 1985 and repeated.
//
// It used to sweep back as well, which meant that for half of every cycle the
// reader watched development disappear -- the change running backwards. The
// story only goes one way, so the animation only goes one way; the return is
// an instant reset, which reads as a replay rather than as a reversal.
const HOLD0=1200, SWEEP=1800, HOLD1=2400, CYCLE=HOLD0+SWEEP+HOLD1;
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const o=document.getElementById('old'), n=document.getElementById('new'),
      w=document.getElementById('wipe');
const l85=document.getElementById('lab85'), l25=document.getElementById('lab25');

// The bars run off the same clock as the wipe. Each class has ONE bar: it sits
// at its 1985 share while the line waits, travels to its 2025 share while the
// line crosses, and holds there. Two bars per class showed the same two numbers
// but made the reader do the subtraction; one bar that moves IS the change.
//
// The two measured years stay marked as ticks, so a bar caught in transit is
// always read against both endpoints and never looks like a third measurement.
const BD={bardata};
const fills=[].slice.call(document.querySelectorAll('.bfill')),
      pcts =[].slice.call(document.querySelectorAll('.bpct')),
      t85s =[].slice.call(document.querySelectorAll('.btick.t85')),
      t25s =[].slice.call(document.querySelectorAll('.btick.t25')),
      by85=document.getElementById('by85'), by25=document.getElementById('by25');
BD.rows.forEach(function(d,i){{
  t85s[i].style.left=(100*d.a/BD.scale)+'%';
  t25s[i].style.left=(100*d.b/BD.scale)+'%';
}});
function paintBars(r){{
  BD.rows.forEach(function(d,i){{
    const v=d.a+(d.b-d.a)*r;
    fills[i].style.width=(100*v/BD.scale)+'%';
    pcts[i].textContent=v.toFixed(2)+'%';
  }});
  by85.style.opacity=1-0.72*r; by25.style.opacity=0.28+0.72*r;
}}
let t0=null, running=false;
function at(ms){{
  const t=((ms%CYCLE)+CYCLE)%CYCLE;
  const r = reduce ? 0.5
    : t<HOLD0 ? 0
    : t<HOLD0+SWEEP ? (t-HOLD0)/SWEEP
    : 1;
  // edge is how far the line has traveled from the left. 2025 fills in behind
  // it; 1985 survives ahead of it. So the sweep runs left to right and the frame
  // goes from all-1985 to all-2025.
  const edge=100*r;
  n.style.clipPath='inset(0 '+(100-edge)+'% 0 0)';
  o.style.clipPath='inset(0 0 0 '+edge+'%)';
  w.style.left=edge+'%';
  w.style.opacity=(r>0.001&&r<0.999)?1:0;
  // 1985 is on the left and 2025 on the right because that is where the sweep
  // starts and ends. The labels fade with it, so the year reading brightest is
  // always the year most of the frame is actually showing -- the left label
  // must not still say 1985 over ground the line has already turned to 2025.
  l85.style.opacity=1-0.72*r;
  l25.style.opacity=0.28+0.72*r;
  // the map holds at half under reduced motion, but half a bar is a number
  // nobody measured, so the bars go to the end state instead
  paintBars(reduce?1:r);
}}
function tick(now){{ if(t0===null)t0=now; at(now-t0); if(running)requestAnimationFrame(tick); }}
function start(){{ if(running||reduce)return; running=true; t0=null; requestAnimationFrame(tick); }}
function stop(){{ running=false; }}
at(0);
// runs only while it is on screen, and restarts from 1985 each time it returns
if('IntersectionObserver' in window){{
  new IntersectionObserver(es=>es.forEach(e=>e.isIntersecting?start():stop()),
    {{threshold:0.25}}).observe(document.querySelector('.stage'));
}} else {{ start(); }}
(function(){{
  function hh(){{const f=document.querySelector('.fig');
    return Math.ceil(f.getBoundingClientRect().bottom+(window.pageYOffset||0)+2);}}
  function post(){{try{{parent.postMessage({{vvnMapHeight:hh()}},'*');}}catch(e){{}}}}
  if(document.readyState==='complete')post(); window.addEventListener('load',post);
  [200,900,1800].forEach(t=>setTimeout(post,t)); window.addEventListener('resize',post);
  try{{ if(typeof ResizeObserver==='function'){{ new ResizeObserver(post).observe(document.querySelector('.fig')||document.body); }} }}catch(e){{}}
}})();
</script></body></html>"""
    (MAPS / OUT).write_text(html)
    print(f"wrote {OUT}  ({(MAPS/OUT).stat().st_size/1024:.0f} KB, frame {fw}x{fh})")


if __name__ == "__main__":
    main()
