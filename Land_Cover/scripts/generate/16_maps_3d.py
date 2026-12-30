"""Two extruded-county figures, after references/reference/prototypes/build_vvn_3d.py.

The reference builds one standalone explorer by scraping the embedded JSON back
out of a finished v8 report. That works, but it makes the figure a derivative of
the article rather than of the data, and it breaks the moment the article's
internals change. These read the same reductions every other figure reads.

What is kept from the reference is the drawing technique, which is the good
part: no WebGL and no library. Each jurisdiction is a prism drawn on a 2D
canvas -- rotate its polygon, project it twice (once at ground level, once at
its height), fill the walls, then the cap -- and the whole scene is sorted back
to front so nearer prisms paint over farther ones. A painter's algorithm, in
about forty lines, that runs anywhere.

Two figures, because the two findings want different heights:

  footprint   height is how much of a jurisdiction has been developed since
              1985. Over 41 years it grows, which is the first finding: the
              footprint expands, and the growth slows.

  intensity   height is the acreage in ONE development class, chosen by the
              reader. Switching from open space to high intensity is the second
              finding made physical -- the first is tall nearly everywhere, the
              last is tall in about six places.

Height is an analytical extrusion, not terrain and not building height. The
figures say so on their face, because a 3D map invites exactly that misreading.
"""
import base64, io, json, math, pathlib
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
(ROOT / "maps").mkdir(parents=True, exist_ok=True)   # a fresh checkout has no assets/maps yet
DATA = ROOT.parent / "datasets"
CACHE = ROOT / "_checkpoints"
MAPS = ROOT / "maps"
YEARS = list(range(1985, 2026))
SNAPS = list(range(1985, 2026, 5))
M2A = 4046.8564224

INK, MUTED, RULE, HAIR, PAPER = "#222A24", "#656B62", "#861F41", "#DFDCD2", "#FBFAF6"
PLATE = "#F3F1EA"
# Lifted with the rest of the development palette: eight even steps in Lab
# from near-paper to #B5527A. The footprint figure is wall-to-wall prisms,
# so it carried more of the old maroon than anything else on the page.
RAMP = ["#FBEFF3", "#F2D8E1", "#E9C2CF", "#E0ACBD",
        "#D696AC", "#CB7F9B", "#C0698A", "#B5527A"]
NODATA = "#E4E4DC"
CLASS_COL = ["#E0A6BA", "#D9A7B6", "#BB7489", "#A1546B"]
CLASS_NAME = ["Open space", "Low intensity", "Medium intensity", "High intensity"]
# What each class looks like on the ground. The impervious-surface
# thresholds are the definition, but they are not what a reader pictures,
# so the example is on the button and the threshold is on its hover.
CLASS_EG = ["golf courses, parks, lawns",
            "lower-density neighborhoods",
            "denser neighborhoods",
            "commercial centers, parking"]
CLASS_TECH = ["Under 20% of the ground is covered by hard surfaces",
              "20 to 49% of the ground is covered by hard surfaces",
              "50 to 79% of the ground is covered by hard surfaces",
              "80 to 100% of the ground is covered by hard surfaces"]
ORIGIN_COL = ["#2E7D5B", "#3E5FA3"]          # forest, farmland

# The ground the shapes stand on is the land cover itself, not a blank plate.
WEST, SOUTH, EAST, NORTH = -83.9, 36.35, -75.15, 39.55
BASE_W = 1600                      # the stored frames are 3000px
BASE_MUTE = 0.20                   # how far the cover is washed toward the paper
# Earth Engine's baked palette -> the article's, the same mapping every other
# figure uses, so a reader moving between them sees one set of colors.
COVER_LUT = {(0x23, 0x84, 0x43): (0x2E, 0x7D, 0x5B),   # forest
             (0xE6, 0xC8, 0x4F): (0x3E, 0x5F, 0xA3),   # farmland
             (0x8A, 0x6F, 0x5C): (0xB5, 0x52, 0x7A),   # developed
             (0xB8, 0xAA, 0x78): (0xD9, 0xC2, 0x3A),   # shrub and grass
             (0x55, 0xA8, 0xA2): (0x2F, 0xA8, 0x9B),   # wetland
             (0x47, 0x7B, 0xAC): (0x3F, 0xBE, 0xDC),   # open water
             (0x96, 0x96, 0x96): (0xD9, 0x8F, 0xB4)}   # bare ground


def _unmercator(a):
    """Resample rows from Web Mercator to plain lon/lat.

    The stored frames are Web Mercator -- 3000x1392 for a box that is 2.73:1
    in degrees. The county polygons these figures extrude are raw lon/lat used
    as if they were planar. Drawing one straight onto the other would put the
    cover in the wrong place, by about fifteen miles at the top of the state.
    Only the rows need moving, so this is a row lookup, nearest-neighbor
    because the source is classified: blending two classes invents a third.
    """
    m = lambda lat: math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    mN, mS = m(NORTH), m(SOUTH)
    h = int(round(a.shape[0] * ((NORTH - SOUTH) / (EAST - WEST))
                  / (a.shape[0] / a.shape[1])))
    lat = NORTH - (np.arange(h) + 0.5) * (NORTH - SOUTH) / h
    v = (mN - np.array([m(x) for x in lat])) / (mN - mS) * a.shape[0]
    return a[np.clip(v.astype(int), 0, a.shape[0] - 1)]


BASEMAP = ""


def basemap_uri(year=2025, keep=None, mute=None):
    """Land cover, un-Mercatored, shaded and held back, as a data URI.

    `keep` names the covers that stay at full strength; everything else is
    washed most of the way to the plate. The origin figure asks for that: its
    subject is the 1985 forest and farmland, and leaving water, wetland and
    the rest at the same weight made a map on which the two covers the figure
    is about were no easier to find than anything else.
    """
    f = ROOT / "frames"
    cov = np.array(Image.open(f / f"m5_cover_{year}.png").convert("RGB"))
    out = cov.copy()
    KEEPSRC = {"forest": (0x23, 0x84, 0x43), "farmland": (0xE6, 0xC8, 0x4F)}
    for src, dst in COVER_LUT.items():
        out[np.all(cov == src, axis=2)] = dst
    if keep:
        plate0 = np.array([0xF3, 0xF1, 0xEA], float)
        held_back = np.ones(cov.shape[:2], bool)
        for nm in keep:
            held_back &= ~np.all(cov == KEEPSRC[nm], axis=2)
        # 0.78 of the way to the plate: still visible as texture, nowhere near
        # competing with the two covers the figure is about
        out[held_back] = (out[held_back] * 0.22 + plate0 * 0.78).astype(np.uint8)
    hs = np.array(Image.open(f / "m7_hillshade.png").convert("L").resize(
        (cov.shape[1], cov.shape[0]), Image.Resampling.BILINEAR), float)
    shade = np.clip(hs / 160.0, 0.58, 1.20)[:, :, None]
    lit = np.clip(out.astype(float) * shade, 0, 255)
    plate = np.array([0xF3, 0xF1, 0xEA], float)
    # held well back: these figures are about the shapes standing on it
    m = BASE_MUTE if mute is None else mute
    held = lit * (1 - m) + plate * m
    img = Image.fromarray(_unmercator(held.astype(np.uint8)))
    img = img.resize((BASE_W, round(img.height * BASE_W / img.width)),
                     Image.Resampling.LANCZOS)
    buf = io.BytesIO(); img.save(buf, "PNG", optimize=True)
    print(f"  basemap {img.width}x{img.height}, {len(buf.getvalue())//1024} KB")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
# Two colors, not two ramps. The bars used to run pale-to-deep with their own
# height, which is the same number said twice: a tall bar was also a dark one,
# and the reader had two things to decode where there was one fact. Flat color
# now says only where the land came from, and height alone says how much.
#
# They are development colors, not cover colors, because the bars ARE
# development -- the covers are the ground they stand on, and bars in the
# ground's own hues sank into it.
#
# ONE color for every bar. The origin used to be in the bar's hue, which
# forced a choice between two bad options: two tones of one hue, which reads
# as a scale on a page where Figure 5's two tones of that hue genuinely are
# one; or two different hues, which is a second color language to learn for
# something the ground below already says. Figure 6 now carries the
# forest-against-farmland comparison properly, as rates over time, so this
# figure has one job left -- where the development landed on the 1985
# landscape -- and one color does it.
#
# Light, from the middle of Figure 4's ramp, and drawn at 72%: the ground is
# the subject here and the bars stand on it rather than over it. Composited,
# the bars stay 28.7 CIEDE2000 from farmland blue, 40.9 from forest green and
# 22.4 from the held-back rest, so a bar never reads as a cover.
ORIGIN_FILL = ["#D696AC", "#D696AC"]
ORIGIN_ALPHA = 0.72
ORIGIN_RAMP = [[c] * 4 for c in ORIGIN_FILL]       # the engine still indexes a ramp
ORIGIN_BRK  = [3.7, 11.8, 43.1]
ORIGIN_NAME = ["Forest", "Farmland"]
# The three readings of the origin figure. The first draws both at once --
# every jurisdiction in the color of whichever cover supplied more of its new
# development -- which is the only view that answers "which was it, here?"
# without making the reader switch back and forth and remember.
ORIGIN_PICK = ["Forest and farmland", "Former forest", "Former farmland"]
ORIGIN_SUB  = ["whichever supplied more, here",
               "development that was forest in 1985",
               "development that was farmland in 1985"]
BASEMAP_ORG = ""


def load():
    fc = json.loads((DATA / "county_outlines.json").read_text())
    try:                                    # the same simplification the 2D maps use
        from shapely.geometry import shape, mapping
        feats = []
        for f in fc["features"]:
            g = shape(f["geometry"]).buffer(0).simplify(0.004, preserve_topology=True)
            if g.is_empty:
                continue
            feats.append({"GEOID": str(f["properties"]["GEOID"]).zfill(5),
                          "name": f["properties"]["NAMELSAD"],
                          "geometry": json.loads(json.dumps(mapping(g)))})
    except ImportError:
        feats = [{"GEOID": str(f["properties"]["GEOID"]).zfill(5),
                  "name": f["properties"]["NAMELSAD"], "geometry": f["geometry"]}
                 for f in fc["features"]]

    GROUP = {41: 1, 42: 1, 43: 1, 81: 1, 82: 1, 21: 1, 22: 1, 23: 1, 24: 1,
             90: 1, 95: 1, 11: 0, 52: 1, 71: 1, 31: 1, 12: 1}
    land = {}
    for f in feats:                          # land area, open water excluded
        rec = json.loads((CACHE / "endpoint_1985_2025" / f"{f['GEOID']}.json").read_text())
        mapped = water = 0.0
        for e in rec.get("groups") or []:
            k, ac = int(e["key"]), float(e["sum"]) / M2A
            frm, to = k // 100, k % 100
            if frm not in GROUP or to not in GROUP:
                continue
            mapped += ac
            if frm == 11 and to == 11:
                water += ac
        land[f["GEOID"]] = max(mapped - water, 1.0)

    # each jurisdiction's 1985 forest and farmland: the denominators a
    # conversion RATE has to be measured against
    import csv as _csv
    base = {}
    with (DATA / "county_cover_by_year.csv").open() as fh:
        for r in _csv.DictReader(fh):
            if int(r["year"]) == 1985:
                base[str(r["GEOID"]).zfill(5)] = [float(r["forest"] or 0), float(r["ag"] or 0)]

    ann = {y: json.loads((CACHE / "cumulative_annual" / f"{y}.json").read_text())["cum_src"]
           for y in YEARS}
    cls = {y: json.loads((CACHE / "cumdev_class_annual" / f"{y}.json").read_text())
           for y in SNAPS}

    counties = []
    for f in feats:
        g = f["GEOID"]
        geom = f["geometry"]
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        counties.append({
            "id": g, "name": f["name"], "land": round(land[g]),
            "dev": [round(sum(ann[y].get(g, [0] * 5))) for y in YEARS],
            "cls": [[round(v) for v in cls[y].get(g, [0] * 4)] for y in SNAPS],
            # acres of 1985 forest and farmland since built on, and the 1985
            # totals they came out of
            "org": [[round(ann[y].get(g, [0] * 5)[0]), round(ann[y].get(g, [0] * 5)[1])]
                    for y in YEARS],
            "base": [round(base.get(g, [0, 0])[0]), round(base.get(g, [0, 0])[1])],
            "poly": [[[[round(x, 4), round(y, 4)] for x, y in ring] for ring in p]
                     for p in polys],
        })
    state = {
        "dev": [round(sum(sum(v) for v in ann[y].values())) for y in YEARS],
        "cls": [[round(sum(cls[y].get(c["id"], [0] * 4)[j] for c in counties))
                 for j in range(4)] for y in SNAPS],
        "land": round(sum(land.values())),
        "org": [[round(sum(ann[y].get(c["id"], [0] * 5)[j] for c in counties))
                 for j in (0, 1)] for y in YEARS],
        "base": [round(sum(base.get(c["id"], [0, 0])[j] for c in counties)) for j in (0, 1)],
    }
    return counties, state


# ---------------------------------------------------------------------------
CSS = """
*{box-sizing:border-box}
/* Transparent, so the figure sits on whatever ground the page gives it.
   What is NOT transparent is each figure's own content: the land-cover
   base and the extruded blocks in Figures 3 and 6 are drawn solid onto
   the canvas and do not depend on this. */
html,body{margin:0;padding:0;background:transparent;color:%(ink)s;overflow-x:hidden;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}
.fig{margin:0}
.fighead{display:flex;justify-content:space-between;align-items:flex-start;gap:15px;
  padding:0 0 14px}
/* the figure's name, beside its number: same line, but set as a name
   rather than as a label, so the rubric stays a rubric */
.figname{text-transform:none;letter-spacing:0;font-weight:600;color:%(ink)s}
.figname::before{content:"·";padding:0 9px;opacity:.5}
.figrub{font:800 17px/1.15 "Libre Franklin",sans-serif;letter-spacing:.045em;
  text-transform:uppercase;color:%(rule)s;margin-bottom:4px}
.figstat{flex:0 0 auto;max-width:46%%;text-align:right;padding-top:2px}
.figyear{font:800 29px/1 "Libre Franklin",sans-serif;color:%(rule)s;
  font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.figstat .stat{font-size:12.5px;line-height:1.55;margin-top:3px}
.figstat .stat b{font-weight:800;font-size:16px;color:%(rule)s;white-space:nowrap;
  font-variant-numeric:tabular-nums}
.figstat .sub{font-size:10.5px;color:%(muted)s;margin-top:5px;line-height:1.4}
/* transparent: the land-cover base and the blocks are painted onto the
   canvas, so they stay solid whatever is behind the figure */
.wrap{position:relative;width:100%%;background:transparent}
canvas{display:block;width:100%%;height:460px;touch-action:none;cursor:grab}
canvas:active{cursor:grabbing}
.hint{position:absolute;left:8px;bottom:7px;font-size:10.5px;color:%(muted)s;
  pointer-events:none;text-shadow:0 0 3px %(plate)s,0 0 5px %(plate)s}
.tools{position:absolute;right:7px;top:7px;display:flex;gap:5px}
.tools button{font:600 9.5px/1 "Libre Franklin",sans-serif;letter-spacing:.05em;
  text-transform:uppercase;padding:5px 8px;border:1px solid %(hair)s;background:%(paper)s;
  color:%(muted)s;cursor:pointer}
.tools button:hover{color:%(ink)s;border-color:%(muted)s}
.pickrow{display:flex;align-items:center;gap:9px;padding:9px 0 10px;
  border-top:1px solid %(hair)s;border-bottom:1px solid %(hair)s;
  font:600 10.5px/1 "Libre Franklin",sans-serif;letter-spacing:.04em;
  text-transform:uppercase;color:%(muted)s}
.pickrow select{font:600 12px/1.2 "Libre Franklin",sans-serif;text-transform:none;
  letter-spacing:0;color:%(ink)s;padding:6px 9px;border:1px solid %(hair)s;
  background:%(paper)s;cursor:pointer;max-width:22rem}
.pickrow .pickpct{font:400 15px/1 "Lora",Georgia,serif;color:%(rule)s;margin-left:auto}
.tools select{font:600 10.5px/1 "Libre Franklin",sans-serif;padding:5px 8px;
  border:1px solid %(hair)s;background:%(paper)s;color:%(muted)s;cursor:pointer}
.classes{display:flex;margin:0;border-top:1px solid %(hair)s;border-bottom:1px solid %(hair)s}
.classes button{flex:1 1 0;min-width:0;text-align:left;cursor:pointer;background:%(paper)s;
  border:0;border-bottom:2px solid transparent;border-right:1px solid %(hair)s;
  padding:6px 12px 5px;font:inherit;color:inherit;transition:background .14s}
.classes button:last-child{border-right:0}
.classes button:hover{background:#F6F0EE}
.classes button.on{background:#F2EAE8;border-bottom-color:%(rule)s}
.classes .pct{font:400 17px/1 "Lora",Georgia,serif;color:%(rule)s;
  font-variant-numeric:tabular-nums}
.classes .nm{font:700 10.5px/1.2 "Libre Franklin",sans-serif;margin-top:3px}
.classes .rg{font-size:9.5px;color:%(muted)s;margin-top:1px}
.classes .pct.num{font-size:13.5px;font-weight:700;
  font-family:"Libre Franklin",sans-serif}
.classes button{position:relative}
.kk{position:relative}
.tech{position:absolute;left:0;bottom:calc(100%% + 5px);z-index:40;
  width:max(15rem,100%%);background:%(paper)s;border:1px solid %(hair)s;
  border-left:2px solid %(rule)s;box-shadow:0 8px 22px rgba(34,42,36,.16);
  padding:.45rem .55rem;font:400 10.5px/1.45 "Libre Franklin",sans-serif;
  color:%(ink)s;text-align:left;letter-spacing:0;text-transform:none;
  opacity:0;visibility:hidden;transition:opacity .12s,visibility .12s;
  pointer-events:none}
.classes button:hover .tech,.classes button:focus-visible .tech,
.kk:hover .tech,.kk:focus-within .tech{opacity:1;visibility:visible}
.classes button:last-child .tech,.kk:last-of-type .tech{left:auto;right:0}
.key{display:flex;flex-wrap:wrap;gap:9px 14px;align-items:center;padding:11px 0 2px;
  font-size:11px;color:%(muted)s}
.key .lab{width:100%%;font-weight:700;letter-spacing:.1em;text-transform:uppercase;
  color:%(ink)s;font-size:9px;margin-bottom:5px}
.key .ends{flex:0 0 100%%;margin:6px 0 0;color:%(muted)s;font-size:11px;line-height:1.5;
  max-width:62rem}
.key .ends b{color:%(ink)s;font-weight:700}
.key i{display:inline-block;width:13px;height:13px;border-radius:2px;
  border:1px solid rgba(34,42,36,.10);margin-right:5px;vertical-align:-2px}
.key .ramp{display:flex;gap:0}
.key .ramp i{width:17px;height:11px;margin:0;border-radius:0;border:0}
.ctl{padding:13px 0 2px}
.timeline{display:flex;gap:10px;align-items:center;margin:0}
.timeline button{font:600 11px/1 "Libre Franklin",sans-serif;padding:6px 11px;
  border:1px solid #D6D2CC;background:#fff;color:%(muted)s;cursor:pointer}
.timeline button.on{background:%(rule)s;border-color:%(rule)s;color:#fff}
.timeline input{flex:1;accent-color:%(rule)s;min-width:110px;max-width:360px}
.timeline .note{font-size:11.5px;color:#8A8A8A}
.src{margin:10px 0 0;padding:10px 0 0;font-size:11px;color:%(muted)s;line-height:1.5;
  border-top:1px solid %(hair)s}
.src b{font-weight:600;color:%(ink)s}
@media(max-width:680px){
  .fighead{flex-direction:column;gap:9px}.figstat{max-width:none;text-align:left}
  canvas{height:360px}.classes{flex-wrap:wrap}.classes button{flex:1 1 50%%}
}
""" % {"ink": INK, "muted": MUTED, "rule": RULE, "hair": HAIR, "plate": PLATE,
       "paper": PAPER}

ENGINE = r"""
'use strict';
const D=JSON.parse(document.getElementById('d').textContent), C=D.counties;
const $=i=>document.getElementById(i), fmt=n=>Math.round(n).toLocaleString('en-US');
const RAMP=__RAMP__, NODATA='__NODATA__', CLSCOL=__CLSCOL__, ORGCOL=__ORGCOL__;
const ORGRAMP=__ORGRAMP__, ORGBRK=__ORGBRK__;
const BBOX=__BBOX__;
const BASE=new Image(); BASE.src='__BASEURI__';
// straight to draw(), not through queue(): the first paint happens before a
// data URI of this size has decoded, and routing the repaint through
// requestAnimationFrame means the base never lands if rAF is not running
BASE.onload=function(){ if(typeof draw==='function') draw(); };
const YEARS=__YEARS__, SNAPS=__SNAPS__, MODE='__MODE__';
// 0.86 was very nearly plan view: you could see the floor of each hollow
// but none of the wall, so nothing showed how far down it went. At 0.58 the
// far interior face projects and the drop is what you actually read.
const TILT0 = 0.66;
let k=YEARS.length-1, cls=0, angle=-0.17, tilt=TILT0, zoom=1, flat=false;
let timer=null, drag=null, queued=false, hit=[];
const cv=$('cv'), ctx=cv.getContext('2d');

// lon/lat -> a flat local frame; cos(lat) keeps Virginia from shearing.
// Named, because the land-cover base has to go through the very same map.
const toXY=([lo,la])=>[(lo+79.5)*Math.cos(37.8*Math.PI/180), la-37.8];
C.forEach(c=>{
  c.xy=c.poly.map(p=>p.map(r=>r.map(toXY)));
  const a=c.xy.flat(2);
  c.ctr=[a.reduce((s,p)=>s+p[0],0)/a.length, a.reduce((s,p)=>s+p[1],0)/a.length];
});
const snapIdx=i=>{const y=YEARS[i];let b=SNAPS[0];for(const s of SNAPS) if(s<=y) b=s;return SNAPS.indexOf(b);};
// what a prism's height means, per figure
// Origin figure: height is the share of a jurisdiction's OWN 1985 forest or
// farmland that has since been built on. A rate, not an acreage, which is the
// point of the finding -- the two covers supplied almost the same acreage out
// of very different starting stocks.
function rate(c,i,j){ const b=c.base[j]; return b>500 ? 100*c.org[i][j]/b : 0; }
// Origin figure: ACRES of new development, by what the land was in 1985.
// cls 0 draws forest and farmland together, 1 and 2 isolate one of them.
// Acres rather than the conversion rate, because the bars are standing on the
// 1985 forest and farmland themselves and have to be the same quantity the
// basemap is showing being eaten into.
function orgAcres(c,i){ return cls===0 ? c.org[i][0]+c.org[i][1] : c.org[i][cls-1]; }
function orgLead(c,i){ return c.org[i][1] > c.org[i][0] ? 1 : 0; }
function value(c,i){
  if(MODE==='footprint') return 100*c.dev[i]/c.land;
  if(MODE==='intensity') return c.cls[snapIdx(i)][cls];
  return orgAcres(c,i);
}
// Forest and farmland are being taken away, so the origin figure cuts DOWN
// into the plane instead of building up from it. Same magnitude, opposite
// sign, and a reader is not invited to read loss as growth.
// Nothing sinks any more. The origin figure builds UP, because what it
// draws is the new development standing on the 1985 land it replaced,
// not the land itself going away.
const SUNK = false;
// Thickness says what the class IS. Open space takes the whole jurisdiction,
// because that is what open space does -- land spreading out. The built
// classes narrow as they densify, so high intensity rises as a spike rather
// than a slab, the way a building stands on a lot rather than covering it.
//
// Only the WIDTH changes. Height stays on one scale for all four, so switching
// between the classes still compares acreage honestly; if height moved too,
// the comparison the figure exists for would be gone.
// Only the three BUILT classes get the building shape: a thin bar standing on
// the land, narrowing as it densifies. Open space is not a building -- it is
// ground under 20% hard cover, lawns and verges and parks and the mown land
// around large-lot housing -- so it is drawn as ground: the whole
// jurisdiction, lying flat, spreading rather than standing.
const WIDTH = [1, 0.34, 0.23, 0.15];
// The origin figure's ground IS its subject -- the 1985 forest and farmland
// the bars are eating into -- so its bars are inset to about half the width
// of their jurisdiction. Full-width prisms paved the state and the basemap
// might as well not have been drawn.
const ORG_WIDTH = 0.52;
function groundClass(){ return MODE==='intensity' && cls===0; }
// How solid a class is drawn follows how solid the development is. Open space
// is under 20% hard cover, so the land reads straight through it; low
// intensity is 20-49%; high intensity is 80-100% and hides what it stands on.
// These four numbers are the one place the classes' own definition is drawn
// rather than written.
const CLASS_ALPHA = [0.42, 0.55, 0.78, 1];
// The note under the map belongs to the class on screen, not to the figure:
// each of the four is a different thing on the ground and is drawn
// differently, and one paragraph covering all four said little about any.
const CLASS_NOTE = [
 "<b>Golf courses, parks, lawns</b> \u2014 also cemeteries, verges and the mown land "
 + "around large-lot housing. It is ground rather than building, so it is drawn flat "
 + "and faint: the land cover reads straight through it. Half of Virginia\u2019s new "
 + "development since 1985 is this.",
 "<b>Lower-density residential neighborhoods</b> \u2014 mostly single-family housing, "
 + "with yards and verges between the roofs. Drawn as a broad bar you can still see "
 + "the land through, because at this density most of the ground is not covered.",
 "<b>More densely developed neighborhoods</b> \u2014 and commercial strips with their "
 + "parking. Drawn as a narrower, more solid bar: more of the ground is gone, and "
 + "less of it shows through.",
 "<b>Commercial centers and large paved parking areas</b> \u2014 also city centers and "
 + "industrial sites. A thin solid spike that hides what it stands on, which is what "
 + "this class does to the land. Only 4% of the new development is this."];
function classAlpha(){ return MODE==='intensity' ? CLASS_ALPHA[cls]
                     : MODE==='origin' ? __ORGALPHA__ : 1; }
function widthFor(){ return MODE==='intensity' ? WIDTH[cls]
                   : MODE==='origin' ? ORG_WIDTH : 1; }
function shrink(poly, s){
  if(s>=1) return poly;
  return poly.map(r=>{ let cx=0, cy=0;
    for(const q of r){ cx+=q[0]; cy+=q[1]; }
    cx/=r.length; cy/=r.length;
    return r.map(q=>[cx+(q[0]-cx)*s, cy+(q[1]-cy)*s]); });
}
// The 3D figures sit still. They are read, not explored, and a canvas that
// swallows the scroll wheel stops the page scrolling under the reader's
// mouse -- which is worse than any view a reader might have found by
// turning it. The Flat toggle stays, because that is a button, not a drag.
const LOCKED = true;
// One scale across both covers, fixed at the end of the record. Rescaling per
// cover would hide the thing the figure exists to show: switching from forest
// to farmland has to make the prisms visibly jump.
function peak(){
  const last=YEARS.length-1;
  if(MODE==='footprint') return Math.max(...C.map(c=>100*c.dev[last]/c.land));
  if(MODE==='intensity') return Math.max(...C.map(c=>Math.max(...c.cls.map(r=>r[cls]))));
  // one scale for all three origin views, fixed on the combined total at the
  // end of the record, so switching between them is a fair comparison
  return Math.max(...C.map(c=>c.org[last][0]+c.org[last][1]));
}
// Every class extrudes on the same scale as the footprint figure, so a block
// here is the same kind of object as a block there: same height scale, same
// threshold, same walls. Open space was drawn as a thin layer for a while,
// because it is on more than half the state and a full-height version crowds
// the ground -- but a slab is not the same shape as a bar, and these two
// figures are meant to be read against each other.
function colorOf(c,i){
  const v=value(c,i); if(v<=0) return NODATA;
  if(MODE==='intensity') return CLSCOL[cls];
  // in compare mode the color says which cover supplied more of that
  // jurisdiction's new development
  // Hue says which cover it came from; depth of hue says how much. In the
  // combined view the hue is whichever cover supplied more of THAT
  // jurisdiction's new development, which is the finding the map is for.
  // flat: the hue is the origin and nothing else. Height carries the amount.
  if(MODE==='origin') return ORGRAMP[cls===0 ? orgLead(c,i) : cls-1][0];
  return RAMP[Math.min(RAMP.length-1, Math.floor(v/peak()*RAMP.length))];
}
function size(){const r=cv.getBoundingClientRect(), d=Math.min(devicePixelRatio||1,2);
  cv.width=Math.round(r.width*d); cv.height=Math.round(r.height*d);
  ctx.setTransform(d,0,0,d,0,0); return [r.width,r.height];}
function shade(hex,f){const n=parseInt(hex.slice(1),16);
  return '#'+[n>>16,(n>>8)&255,n&255].map(v=>Math.round(v*f).toString(16).padStart(2,'0')).join('');}
function ring(poly,z,proj){const p=new Path2D();
  poly.forEach(r=>{r.forEach((pt,j)=>{const v=proj(pt,z); j?p.lineTo(...v):p.moveTo(...v)});p.closePath()});
  return p;}

function draw(){
  const [w,h]=size(), cs=Math.cos(angle), sn=Math.sin(angle), tl=flat?1:tilt, mx=peak()||1;
  const rot=([x,y])=>[x*cs-y*sn, x*sn+y*cs];
  const all=C.flatMap(c=>c.xy.flat(2)).map(rot);
  const x0=Math.min(...all.map(p=>p[0])), x1=Math.max(...all.map(p=>p[0]));
  const y0=Math.min(...all.map(p=>p[1])), y1=Math.max(...all.map(p=>p[1]));
  const sc=Math.min((w-40)/(x1-x0),(h-120)/((y1-y0)*tl+1.0))*zoom;
  const proj=(p,z)=>{const [x,y]=rot(p);
    return [w/2+(x-(x0+x1)/2)*sc, h*0.58-(y-(y0+y1)/2)*tl*sc-z*sc];};
  // SUNK figures take the same magnitude with the opposite sign.
  //
  // Their depth is on a square-root scale. Linear, the scale was set by one
  // 97% outlier -- Portsmouth, a small city almost entirely built over -- and
  // three quarters of all jurisdictions came out under a tenth of full depth,
  // which is to say flat. The square root spreads the shallow end without
  // reordering anything, and both views still share one scale, so switching
  // between forest and farmland still compares the two rates directly.
  const depth=p=>rot(p)[1],
        // Acreage is as skewed as the share was: Loudoun has built on more
        // than forty times what the median jurisdiction has, and on a linear
        // scale everything but the Northern Virginia crescent is flat.
        norm=c=>{const v=Math.max(value(c,k),0)/mx;
                 return (SUNK||MODE==='origin')?Math.sqrt(v):v;},
        // -0.72, not the -1.55 it was while the drop was invisible: now that the
        // wall actually shows, a deep county's band was taller than the county
        // and the map went dark everywhere the loss was heavy
        lift=c=>(flat||groundClass())?0:(SUNK?-0.72:0.95)*norm(c);
  ctx.clearRect(0,0,w,h); hit=[];
  // The ground is the land cover itself. Everything from the image's pixels to
  // the screen is linear -- pixel to lon/lat is linear because the frame was
  // un-Mercatored when it was built, and lon/lat to screen is a rotation, a
  // scale and the tilt -- so the whole thing is ONE affine transform and the
  // image goes down in a single drawImage. The three corners are read off
  // proj() rather than derived by hand, so the base cannot drift out of
  // register with the shapes standing on it however the view is set.
  const flatGround=!(BASE.complete && BASE.naturalWidth);
  const sil=new Path2D();
  C.forEach(c=>c.xy.forEach(p=>p.forEach(r=>{ r.forEach((pt,j)=>{
    const v=proj(pt,0); j?sil.lineTo(...v):sil.moveTo(...v); }); sil.closePath(); })));
  if(!flatGround){
    // through the SAME lon/lat -> local frame the county rings go through.
    // Feeding proj() raw degrees put the image at (-7777,-3565): c.xy is not
    // lon/lat, it is recenterd on 79.5W/37.8N with cos(lat) applied to x.
    const dx=(BBOX[2]-BBOX[0])/BASE.naturalWidth, dy=(BBOX[3]-BBOX[1])/BASE.naturalHeight,
          P00=proj(toXY([BBOX[0],BBOX[3]]),0), P10=proj(toXY([BBOX[0]+dx,BBOX[3]]),0),
          P01=proj(toXY([BBOX[0],BBOX[3]-dy]),0), dpr=Math.min(devicePixelRatio||1,2);
    ctx.save(); ctx.clip(sil);
    ctx.setTransform(dpr*(P10[0]-P00[0]), dpr*(P10[1]-P00[1]),
                     dpr*(P01[0]-P00[0]), dpr*(P01[1]-P00[1]),
                     dpr*P00[0], dpr*P00[1]);
    ctx.drawImage(BASE,0,0);
    ctx.restore();
  }
  // outlines on top of it either way, so jurisdictions stay legible; the pale
  // fill is only the fallback for before the image has decoded
  C.forEach(c=>c.xy.forEach(p=>{const g=ring(p,0,proj);
    if(flatGround){ ctx.fillStyle='#E8E5DD'; ctx.fill(g,'evenodd'); }
    ctx.strokeStyle=flatGround?'#CFCAC2':'rgba(90,86,78,.34)';
    ctx.lineWidth=0.5; ctx.stroke(g);}));
  // ONE clip for the whole state, not one per jurisdiction.
  //
  // Clipping each county to its own outline is what kept this figure flat: it
  // threw away the very surface that shows the drop. What you see of a hollow
  // is the band between its rim and its sunken top, and that band falls across
  // the county to the SOUTH of it -- which is nearer the camera and painted
  // afterwards, so it covers it. The only edge with no neighbor to do that is
  // the state's own, so the state silhouette is the only clip needed.
  if(SUNK){ const sil=new Path2D();
    C.forEach(c=>c.xy.forEach(p=>p.forEach(r=>{ r.forEach((pt,j)=>{
      const v=proj(pt,0); j?sil.lineTo(...v):sil.moveTo(...v); }); sil.closePath(); })));
    ctx.save(); ctx.clip(sil); }
  for(const c of C.slice().sort((a,b)=>depth(b.ctr)-depth(a.ctr))){
    // 0.175 of the tallest, which on the footprint figure falls at 6.7% of a
    // jurisdiction's land -- twice Virginia's own 3.34%. Below it a
    // jurisdiction is not drawn as a block at all: no top, no sides, just its
    // outline over the land cover, which is the honest picture of a place
    // where almost nothing has been built. Every county has SOME height, so
    // drawing sides for all of them ringed the whole state in pale walls and
    // buried the base under them -- that, not the fills, was what made the
    // map look washed out.
    const RAISED=0.175;
    const z=lift(c), col=colorOf(c,k), dp=norm(c), walls=[], raised=dp>RAISED;
    const W=widthFor(), XY=c.xy.map(p=>shrink(p,W));
    if(raised && Math.abs(z)>1e-5) XY.forEach(p=>p.forEach(r=>{
      for(let j=0;j<r.length-1;j++){
        const a=r[j], b=r[j+1], a0=proj(a,0), b0=proj(b,0), at=proj(a,z), bt=proj(b,z);
        const q=new Path2D(); q.moveTo(...a0); q.lineTo(...b0); q.lineTo(...bt); q.lineTo(...at); q.closePath();
        const run=Math.abs((b0[0]-a0[0])/Math.max(1,Math.hypot(b0[0]-a0[0],b0[1]-a0[1])));
        walls.push([q,(depth(a)+depth(b))/2, shade(col,0.70+0.14*run)]);
      }}));
    if(SUNK){
      // The wall goes down as ONE path. Filled quad by quad, every seam
      // between two adjacent boundary segments antialiases against whatever is
      // beneath it, and a county outline has a few hundred of them, so the
      // wall came out hatched. Unioned first, those edges are interior.
      //
      // Its height is z*sc -- absolute pixels. An earlier version tapered the
      // floor inward instead, which scales with the size of the polygon, and
      // that is backwards for this data: the deepest places in Virginia are
      // independent cities a few pixels across, so the strongest signal was
      // drawn in the smallest shapes and vanished.
      const wp=new Path2D(); for(const [q] of walls) wp.addPath(q);
      ctx.fillStyle=shade(col,0.60); ctx.fill(wp);
      c.xy.forEach(p=>{const t=ring(p,z,proj);
        ctx.fillStyle=col; ctx.fill(t,'evenodd');
        ctx.strokeStyle='#8E8A82'; ctx.lineWidth=0.5; ctx.stroke(t); hit.push([t,c]);});
    }else{
      walls.sort((a,b)=>b[1]-a[1]);
      ctx.globalAlpha=classAlpha();
      for(const [q,,sh] of walls){ ctx.fillStyle=sh; ctx.fill(q,'evenodd'); }
      // A jurisdiction that has risen far enough to read as a block gets a
      // painted top; one that has barely risen is left unpainted and simply
      // shows the land cover it is standing on, which is true -- almost
      // nothing there has been built.
      //
      // On the origin figure the blocks are painted at 72%, because there the
      // ground IS the subject: the 1985 forest and farmland have to stay
      // readable under the development standing on them. That only works
      // because its two colors are flat and far apart in lightness; the
      // footprint figure, whose color carries magnitude, stays solid -- a
      // reader cannot judge a ramp they are seeing through.
      // the narrowed block on top; the jurisdiction's own outline stays put
      // underneath it, so you can still see whose block it is
      if(W<1) c.xy.forEach(p=>{const o=ring(p,0,proj);
        ctx.strokeStyle='rgba(90,86,78,.40)'; ctx.lineWidth=0.5; ctx.stroke(o);
        hit.push([o,c]);});
      XY.forEach(p=>{const t=ring(p,raised?z:0,proj);
        if(raised){ ctx.fillStyle=col; ctx.fill(t,'evenodd'); }
        ctx.globalAlpha=1;
        ctx.strokeStyle=raised?'#A99596':'rgba(90,86,78,.40)';
        ctx.lineWidth=0.5; ctx.stroke(t); hit.push([t,c]);});
      ctx.globalAlpha=1;
    }
  }
  if(SUNK) ctx.restore();
}
function stats(){
  const i=k, y=YEARS[i];
  $('yearbox').textContent=y;
  if(MODE==='footprint'){
    const a=D.state.dev[i];
    $('statbox').innerHTML='<b>'+fmt(a)+'</b> acres, or <b>'+(100*a/D.state.land).toFixed(2)+'%</b> of Virginia’s land';
    // The key's ramp already names this measure, and height and color are
    // the same number here -- value(c,i)/peak() drives both -- so saying it
    // again under the year was the figure explaining itself twice.
    $('subbox').textContent='';
  }else if(MODE==='intensity'){
    const s=D.state.cls[snapIdx(i)], t=s.reduce((a,b)=>a+b,0)||1;
    s.forEach((v,j)=>{const e=$('p'+j); if(e) e.textContent=Math.round(100*v/t)+'%';});
    // the dropdown build has one readout, and it follows the selected class
    const ps=$('pSel'); if(ps) ps.textContent=Math.round(100*s[cls]/t)+'%';
    $('statbox').innerHTML='<b>'+fmt(s[cls])+'</b> acres of '+__NAMES__[cls].toLowerCase();
    $('subbox').textContent='';
    document.querySelectorAll('.classes button').forEach((b,j)=>b.classList.toggle('on',j===cls));
    if($('clsSel')) $('clsSel').value=String(cls);
    const cn=$('clsnote'); if(cn) cn.innerHTML=CLASS_NOTE[cls];
  }else{
    const o=D.state.org[i], bs=D.state.base;
    // each button carries the acreage its own reading is showing
    [0,1,2].forEach(j=>{const e=$('p'+j); if(!e) return;
      e.textContent=fmt(j===0 ? o[0]+o[1] : o[j-1]);});
    if(cls===0){
      $('statbox').innerHTML='<b>'+fmt(o[0])+'</b> acres of 1985 forest and <b>'
        +fmt(o[1])+'</b> acres of 1985 farmland have been built on';
      $('subbox').textContent='height is the two together, in acres; '
        +'the ground is what was there in 1985';
    }else{
      const j=cls-1;
      $('statbox').innerHTML='<b>'+fmt(o[j])+'</b> acres — <b>'+(100*o[j]/bs[j]).toFixed(1)
        +'%</b> of Virginia’s 1985 '+__ORGN__[j].toLowerCase();
      $('subbox').textContent='height is the acreage built on in each county or independent city';
    }
    document.querySelectorAll('.classes button').forEach((b,j)=>b.classList.toggle('on',j===cls));
    if($('clsSel')) $('clsSel').value=String(cls);
  }
}
function render(){ stats(); draw(); $('sl').value=k;
  const sc=$('scale');
  if(sc){ const last=YEARS.length-1;
    const tall=Math.max(...C.map(c=>c.org[last][0]+c.org[last][1]));
    const who=C.find(c=>c.org[last][0]+c.org[last][1]===tall);
    sc.innerHTML='The tallest bar is <b>'+fmt(tall)+' acres</b> \u2014 '+who.name
      +', where '+(who.org[last][1]>who.org[last][0]?'farmland':'forest')
      +' supplied more of it. Every bar is on that one scale.'; }
}
function queue(){ if(!queued){queued=true; requestAnimationFrame(()=>{queued=false; draw();});} }

// --- the figures share one timeline with the rest of the article ---------
let remote=false;
function tell(m){ if(remote) return; try{ parent.postMessage(Object.assign({vvnMap:1},m),'*'); }catch(e){} }
function play(q){ timer=setInterval(()=>{ k=(k+1)%YEARS.length; render(); },260);
  $('pl').textContent='Pause'; $('pl').classList.add('on'); if(!q) tell({vvnMapPlay:true}); }
function pause(q){ clearInterval(timer); timer=null;
  $('pl').textContent='Play'; $('pl').classList.remove('on'); if(!q) tell({vvnMapPlay:false}); }
$('pl').onclick=()=>timer?pause():play();
$('sl').oninput=e=>{ if(timer) pause(); k=+e.target.value; render(); tell({vvnMapYear:k}); };
window.addEventListener('message',e=>{ const d=e.data; if(!d||!d.vvnMap) return; remote=true;
  try{ if(typeof d.vvnMapYear==='number' && d.vvnMapYear!==k){ if(timer) pause(true); k=d.vvnMapYear; render(); }
       if(typeof d.vvnMapPlay==='boolean'){ if(d.vvnMapPlay&&!timer) play(true); if(!d.vvnMapPlay&&timer) pause(true); }
  } finally { remote=false; } });

// Either a Flat/3D toggle button or a view dropdown, depending on how the
// figure was built; whichever exists is the one that is wired.
const setFlat=v=>{ flat=v;
  const b=$('flat'); if(b) b.textContent=flat?'3D':'2D';
  const sv=$('viewSel'); if(sv) sv.value=flat?'flat':'3d';
  queue(); };
if($('flat')) $('flat').onclick=()=>setFlat(!flat);
if($('viewSel')) $('viewSel').onchange=e=>setFlat(e.target.value==='flat');
if($('clsSel')) $('clsSel').onchange=e=>{ cls=+e.target.value; queue(); stats(); };
$('rst').onclick=()=>{ angle=-0.17; tilt=TILT0; zoom=1; setFlat(false); };
if(!LOCKED){
cv.addEventListener('pointerdown',e=>{cv.setPointerCapture(e.pointerId);
  drag={x:e.clientX,y:e.clientY,a:angle,t:tilt,moved:false};});
cv.addEventListener('pointermove',e=>{ if(!drag) return;
  const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
  if(Math.hypot(dx,dy)>4){ drag.moved=true; angle=drag.a+dx*0.007;
    if(!flat) tilt=Math.max(.36,Math.min(.95,drag.t+dy*.003)); queue(); }});
cv.addEventListener('pointerup',()=>{drag=null;});
cv.addEventListener('pointercancel',()=>{drag=null;});
cv.addEventListener('wheel',e=>{e.preventDefault();
  zoom=Math.max(.7,Math.min(2.2, zoom*Math.exp(-e.deltaY*.001))); queue();},{passive:false});
}
document.querySelectorAll('.classes button').forEach((b,j)=>b.onclick=()=>{cls=j; render();});
window.addEventListener('resize',()=>queue());
render();
(function(){ function hh(){const f=document.querySelector('.fig');
    return Math.ceil(f.getBoundingClientRect().bottom+(window.pageYOffset||0)+2);}
  function post(){try{parent.postMessage({vvnMapHeight:hh()},'*');}catch(e){}}
  if(document.readyState==='complete')post(); window.addEventListener('load',post);
  [200,800,1600].forEach(t=>setTimeout(post,t)); window.addEventListener('resize',post);
  try{ if(typeof ResizeObserver==='function'){ new ResizeObserver(post).observe(document.querySelector('.fig')||document.body); } }catch(e){} })();
"""


FIGNAMES = {1: "Less forest and farmland, more developed land", 2: "Virginia's changing landscape at county and local scales", 3: "Northern Virginia: 17% of new development on 3% of the land", 4: "7.1% of farmland converted, against 2.6% of forest", 5: "New development peaked in 2000–05 and has been stable since", 6: "Half of new development is open space, and the mix has settled"}


def build(name, fignum, mode, counties, state, source, basemap=None,
          controls="buttons", out=None):
    """controls="select" swaps the mode pickers for dropdowns.

    The dashboard frames these figures inside its own cards, where a row of
    four full-width class buttons competes with the sidebar that is already
    the page's control surface. A dropdown says the same thing in one line.
    Only the pickers change: Play and Reset are actions, not modes, and a
    dropdown is the wrong shape for a thing you do once.
    """
    data = json.dumps({"counties": counties, "state": state}, separators=(",", ":"))
    engine = (ENGINE.replace("__RAMP__", json.dumps(RAMP))
                    .replace("__NODATA__", NODATA)
                    .replace("__CLSCOL__", json.dumps(CLASS_COL))
                    .replace("__YEARS__", json.dumps(YEARS))
                    .replace("__SNAPS__", json.dumps(SNAPS))
                    .replace("__NAMES__", json.dumps(CLASS_NAME))
                    .replace("__ORGN__", json.dumps(ORIGIN_NAME))
                    .replace("__ORGPICK__", json.dumps(ORIGIN_PICK))
                    .replace("__ORGCOL__", json.dumps(ORIGIN_COL))
                    .replace("__ORGRAMP__", json.dumps(ORIGIN_RAMP))
                    .replace("__ORGBRK__", json.dumps(ORIGIN_BRK))
                    .replace("__ORGALPHA__", repr(ORIGIN_ALPHA))
                    .replace("__MODE__", mode)
                    .replace("__BBOX__", json.dumps([WEST, SOUTH, EAST, NORTH]))
                    .replace("__BASEURI__", basemap or BASEMAP))
    if mode == "origin":
        # One map, not three. Forest and farmland are the same story told
        # about two covers, and splitting them across tabs made the reader
        # hold one in memory to compare it with the other. Drawn together,
        # every jurisdiction takes the hue of whichever supplied more of its
        # new development, and the answer is on the map rather than behind a
        # button. The engine's per-origin readings still exist; nothing
        # offers them here.
        picker = ""
        _b = ORIGIN_BRK
        key = ('<div class="key">'
               '<span class="lab">The ground: Virginia\u2019s forest and farmland in 1985</span>'
               f"<span><i style='background:#2E7D5B'></i>Forest in 1985</span>"
               f"<span><i style='background:#3E5FA3'></i>Farmland in 1985</span>"
               f"<span><i style='background:#E7E4DC'></i>Every other cover, held back</span>"
               '<span class="lab" style="margin-top:9px">The bars: new development '
               'since 1985</span>'
               + f"<span><i style='background:{ORIGIN_FILL[0]}'></i>"
                 "Developed since 1985</span>"
               + f"<span><i style='background:{NODATA}'></i>Nothing built on either</span>"
               + "<span class='ends'><b>Height is acres of new development</b> in each "
                 "county or independent city, built on land that was forest or farmland in 1985. Every "
                 "bar is the one development color, because what it replaced is already "
                 "underneath it \u2014 the bars are see-through so that ground stays "
                 "readable. Figure 6 carries the forest-against-farmland comparison as "
                 "rates.</span>"
               + "<span class='ends' id='scale'></span>"
               + "<span class='ends'><b>Height is on a square-root scale.</b> On a linear "
                 "one the Northern Virginia counties set the scale for everywhere else and "
                 "most of the state came out flat. Order is unchanged, but a bar twice as "
                 "tall as another stands on more than twice the acreage.</span></div>")
    elif mode == "intensity" and controls == "select":
        picker = ('<div class="pickrow"><label for="clsSel">Intensity class</label>'
                  '<select id="clsSel">' + "".join(
                      f'<option value="{j}">{CLASS_NAME[j]} \u2014 {CLASS_EG[j]}</option>'
                      for j in range(4)) + "</select>"
                  '<span class="pickpct" id="pSel"></span></div>')
        key = ('<div class="key"><span class="lab">The class selected above</span>'
               + "".join(f"<span class='kk'><i style='background:{CLASS_COL[j]}'></i>"
                         f"{CLASS_NAME[j]}<span class='tech'>{CLASS_TECH[j]}</span></span>"
                         for j in range(4))
               + "<span class='ends' id='clsnote'></span></div>")
    elif mode == "intensity":
        picker = ('<div class="classes">' + "".join(
            f'<button type="button"><span class="pct" id="p{j}">&nbsp;</span>'
            f'<div class="nm">{CLASS_NAME[j]}</div><div class="rg">{CLASS_EG[j]}</div>'
            f'<span class="tech">{CLASS_TECH[j]}</span></button>'
            for j in range(4)) + "</div>")
        key = ('<div class="key"><span class="lab">The class selected above</span>'
               + "".join(f"<span class='kk'><i style='background:{CLASS_COL[j]}'></i>"
                         f"{CLASS_NAME[j]}<span class='tech'>{CLASS_TECH[j]}</span></span>"
                         for j in range(4))
               + "<span class='ends' id='clsnote'></span></div>")
    else:
        picker = ""
        key = ('<div class="key"><span class="lab">Share of each county or independent city developed since 1985</span>'
               '<span class="ramp">' + "".join(f"<i style='background:{c}'></i>" for c in RAMP)
               + "</span><span>low &rarr; high</span>"
               + "</div>")

    # nothing says drag any more, because dragging does nothing anywhere
    hint = ""

    # Inside the dashboard the card supplies the title, so the figure keeps
    # only its year-and-stat readout; carrying its own "Figure N" heading as
    # well gave those panels a heading style nothing else on that page uses.
    stat = ('  <div class="figstat"><div class="figyear" id="yearbox">2025</div>\n'
            '    <div class="stat" id="statbox"></div>'
            '<div class="sub" id="subbox"></div></div>')
    if controls == "select":
        fighead = f'<div class="fighead" style="justify-content:flex-end">\n{stat}\n</div>'
    else:
        fighead = ('<div class="fighead">\n'
                   f'  <div><div class="figrub">Figure {fignum}'
                   f'<span class="figname">{FIGNAMES[fignum]}</span></div></div>\n'
                   f'{stat}\n</div>')

    if controls == "select":
        tools = ('<div class="tools"><select id="viewSel" aria-label="View">'
                 '<option value="3d">Tilted view</option>'
                 '<option value="flat">2D view</option></select>'
                 '<button id="rst" type="button">Reset</button></div>')
    else:
        tools = ('<div class="tools"><button id="flat" type="button">2D</button>'
                 '<button id="rst" type="button">Reset</button></div>')

    extra = ("<style>html,body{background:transparent!important;margin:0!important;padding:0!important}.fig{margin:0!important}</style>"
             if controls == "select" else "")
    html = f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Figure {fignum}</title><style>{CSS}</style>{extra}</head><body>
<div class="fig">
<noscript><p style="padding:14px;background:#FBEFF3;border-left:4px solid #861F41;font-size:13px">
This figure needs JavaScript. The same numbers are in the article's tables and CSV.</p></noscript>
{fighead}
{picker}
<div class="wrap"><canvas id="cv"></canvas>
  {tools}
  {hint}
</div>
{key}
<div class="ctl"><div class="timeline">
  <button id="pl" type="button">Play</button>
  <input id="sl" type="range" min="0" max="{len(YEARS)-1}" value="{len(YEARS)-1}" step="1" aria-label="Year">
  <span class="note">drag to move through 1985&ndash;2025</span>
</div></div>
</div>
<script id="d" type="application/json">{data}</script>
<script>{engine}</script>
</body></html>"""
    dest = (out or MAPS) / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html)
    print(f"wrote {dest.parent.name}/{name}  ({dest.stat().st_size/1024:.0f} KB)")


def main():
    counties, state = load()
    SRC_FOOT = ("2025 Annual NLCD Collection 1.2 (USGS). <b>Height is the share of a "
                "county or independent city classified as developed since 1985</b> — not terrain "
                "and not building height. Land already developed in 1985 is excluded.")
    SRC_INT = ("2025 Annual NLCD Collection 1.2 (USGS). <b>Height is the acreage of the "
               "selected class</b> — an analytical extrusion, not terrain and not "
               "building height. Class is the patch\u2019s most recent developed classification.")
    SRC_ORG = ("2025 Annual NLCD Collection 1.2 (USGS). The ground is Virginia\u2019s "
               "land cover in 1985, with forest and farmland at full strength and every "
               "other cover held back. <b>The height of each county or independent city is the acreage "
               "of new development it has gained since 1985 on land that was forest or "
               "farmland in that year</b> \u2014 an analytical extrusion, not terrain and "
               "not building height, on a square-root scale.")
    global BASEMAP, BASEMAP_ORG
    BASEMAP = basemap_uri()
    # barely held back at all: on this figure the ground is the subject,
    # not a backdrop for the bars
    BASEMAP_ORG = basemap_uri(1985, keep=("forest", "farmland"), mute=0.05)
    build("06_v8_fig2_3d_footprint.html", 3, "footprint", counties, state, SRC_FOOT)
    # The intensity figure is retired. Figure 5 already carries the four
    # classes and how their shares moved; this said where each one is, which
    # is a county-level question and so the dashboard's. The "intensity"
    # mode below still works if it is wanted again.
    # The extruded origin figure is not built. Figure 7 is the 2D county
    # map again (10_maps.py, Map 3): the question is which cover a
    # jurisdiction's development came out of, and that is a choropleth
    # question -- height was carrying acreage, which is not what the
    # section asks. The "origin" mode still works if it is wanted.
    # ---- the dashboard's two figures ------------------------------------
    # They used to be scraped out of the v1 article's srcdoc attributes,
    # which is why their basemap was four versions behind everything else on
    # the page. Built here instead, from the same loader and the same
    # basemap_uri() as Figure 3, with the mode pickers as dropdowns because
    # the dashboard frames them inside its own cards.
    DASH = (ROOT.parent.parent.parent / "dashboard" / "01_land cover"
            / "www" / "figures")
    if DASH.parent.parent.exists():
        build("fig5_intensity_3d.html", 3, "origin", counties, state, SRC_ORG,
              basemap=BASEMAP_ORG, controls="select", out=DASH)
        build("fig6_development_types.html", 3, "intensity", counties, state,
              SRC_INT, controls="select", out=DASH)
    else:
        print("  dashboard folder not found; skipped its two figures")

    t = state["dev"][-1]
    c = state["cls"][-1]
    print(f"  2025 footprint {t:,} ac on {state['land']:,} ac of land "
          f"({100*t/state['land']:.2f}%)")
    print(f"  2025 classes   " + ", ".join(
        f"{CLASS_NAME[j]} {100*c[j]/sum(c):.0f}%" for j in range(4)))
    o, b = state["org"][-1], state["base"]
    print(f"  2025 origins   forest {o[0]:,} ac = {100*o[0]/b[0]:.2f}% of 1985 forest; "
          f"farmland {o[1]:,} ac = {100*o[1]/b[1]:.2f}% of 1985 farmland "
          f"({(o[1]/b[1])/(o[0]/b[0]):.2f}x)")


if __name__ == "__main__":
    main()
