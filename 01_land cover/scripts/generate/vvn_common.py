"""Shared plumbing for the three land-cover figures.

Earth Engine setup, the class groupings and colors, a validated thumbnail cache,
a per-jurisdiction area reducer, and the house page shell. The map scripts hold
only what makes their own figure different.
"""
from pathlib import Path
import hashlib, io, json, re, time

import ee, requests
from PIL import Image as PILImage

EE_PROJECT = "hurricane-504721"
START_YEAR, END_YEAR = 1985, 2025

HERE = Path(__file__).resolve().parent   # the scripts folder
ROOT = HERE.parent.parent / "assets"            # beside the scripts
DATA = ROOT.parent / "datasets"              # beside assets/
FRAMES = ROOT / "frames"
MAPS = ROOT / "maps"                     # the figures themselves
PAGE = HERE.parent.parent                       # the published folder, which the
                                         # scripts now sit inside   # where the
                                              # built article is published
CACHE = DATA / "_area_cache"
LIB = ROOT / "_lib"                      # Leaflet and MapLibre, committed
for d in (DATA, FRAMES, MAPS, PAGE, CACHE):
    d.mkdir(parents=True, exist_ok=True)

ASSET_ID = "projects/sat-io/open-datasets/USGS/ANNUAL_NLCD/LANDCOVER"
BOUNDARY_ASSET = "TIGER/2018/Counties"
DISPLAY_CRS = "EPSG:3857"
WEST, SOUTH, EAST, NORTH = -83.9, 36.35, -75.15, 39.55
BOUNDS = [[SOUTH, WEST], [NORTH, EAST]]
FRAME_WIDTH, DOT_METERS = 3000, 400
M2_PER_ACRE = 4046.8564224
BATCH_SIZE, TILE_SCALE = 12, 8

CLASS_NAMES = {
    11: "Open water", 12: "Perennial ice/snow", 21: "Developed open space",
    22: "Developed low intensity", 23: "Developed medium intensity",
    24: "Developed high intensity", 31: "Barren land", 41: "Deciduous forest",
    42: "Evergreen forest", 43: "Mixed forest", 52: "Shrub/scrub",
    71: "Grassland/herbaceous", 81: "Pasture/hay", 82: "Cultivated crops",
    90: "Woody wetlands", 95: "Emergent herbaceous wetlands",
}
CODES = sorted(CLASS_NAMES)
DEVELOPED = [21, 22, 23, 24]

GROUP_CODES = {"Forest": [41, 42, 43], "Agriculture": [81, 82],
               "Developed": [21, 22, 23, 24], "Wetlands": [90, 95],
               "Open water": [11], "Shrub/grass": [52, 71],
               "Barren": [31], "Ice/snow": [12]}
CODE_GROUP = {c: g for g, codes in GROUP_CODES.items() for c in codes}
GROUP_ID = {g: i + 1 for i, g in enumerate(GROUP_CODES)}

# Developed is taupe, not the house red: red is a signal color and these figures
# need it free for what is new.
MAP_COLORS = {"Forest": "#238443", "Agriculture": "#E6C84F", "Developed": "#8A6F5C",
              "Wetlands": "#55A8A2", "Open water": "#477BAC", "Shrub/grass": "#B8AA78",
              "Barren": "#969696", "Ice/snow": "#DDECF5"}
GROUP_LABEL = {"Forest": "Forest", "Agriculture": "Farmland", "Developed": "Developed",
               "Wetlands": "Wetland", "Open water": "Water",
               "Shrub/grass": "Shrub and grass", "Barren": "Bare ground",
               "Ice/snow": "Ice and snow"}


SOURCE_NOTE = ("Source: 2025 Annual NLCD Collection 1.2 (USGS) via the Google Earth "
               "Engine Community Catalog. "
               "<a href='https://www.usgs.gov/centers/eros/news/"
               "annual-nlcd-collection-12-now-available'>usgs.gov</a>")


def mix(hex_color, target, amount):
    """Blend toward `target`. Context recedes; the subject keeps full strength."""
    a = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(target[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(int(round(x + (y - x) * amount)) for x, y in zip(a, b))


def faded(hex_color, amount, theme="light"):
    """Toward the theme's page color, so a muted base stays muted on any ground."""
    return mix(hex_color, THEMES[theme]["wash"], amount)


# Three ways of presenting the same figure. Only the page ground and the colors
# that have to answer to it change; the data and the class colors never do.
THEMES = {
    "light": {"wash": "#FFFFFF", "ghost": "#EDEDED", "outline": "#6E6E6E",
              "css": ""},
    "dark":  {"wash": "#141414", "ghost": "#2E2E2E", "outline": "#8E8E8E",
              "css": """
html,body{background:#141414;color:#E8E6E3}
.caption{background:rgba(20,20,20,.92)}
.caption .rubric{color:#D98FA8}
.caption .year{color:#F5F3F0}
.caption .stat{color:#D98FA8}
.caption .rule{background:#D98FA8}
.key{color:#BDBAB6}
.key .lab{color:#F5F3F0}
.key b{color:#F5F3F0}
.key.second{border-top-color:#3A3A3A}
.key .dot{box-shadow:inset 0 0 0 1px rgba(255,255,255,.35)}
.toggle{background:rgba(20,20,20,.92)}
.toggle button{background:#1E1E1E;border-color:#3A3A3A;color:#BDBAB6}
.toggle button.on{background:#861F41;border-color:#861F41;color:#fff}
.src{color:#8E8B87}
"""},
    "nobg":  {"wash": "#FFFFFF", "ghost": "#EDEDED", "outline": "#6E6E6E",
              "css": """
/* No panel behind anything: the figure is meant to sit on someone else's page. */
html,body{background:transparent}
.caption{background:transparent;padding-left:0;left:14px}
.key,.src{background:transparent}
"""},
}


# A reduceRegions call that hangs open never raises, so every retry wrapper
# in this pipeline -- all of which catch exceptions -- waits on it forever.
# Two long runs died that way: the process alive, CPU at zero, no output for
# over an hour. A deadline turns the hang into the exception the retries were
# already written to handle. Ten minutes is well past the slowest reduction
# here (about six) and well short of a lost evening.
REQUEST_DEADLINE_MS = 600_000


def initialize_earth_engine(project=EE_PROJECT, deadline_ms=REQUEST_DEADLINE_MS):
    try:
        ee.Initialize(project=project)
        ee.data.setDeadline(deadline_ms)
        return "existing credentials"
    except Exception as first:
        try:
            ee.Authenticate()
            ee.Initialize(project=project)
            ee.data.setDeadline(deadline_ms)
            return "new sign-in"
        except Exception as second:
            raise RuntimeError(
                f"Earth Engine would not initialize for '{project}'.\n"
                f"  first attempt: {type(first).__name__}: {first}\n"
                f"  after sign-in: {type(second).__name__}: {second}\n"
                "Run `earthengine authenticate` in a terminal, then retry."
            ) from second


def load_years(years=(START_YEAR, END_YEAR)):
    """One image per year, band selected explicitly rather than assumed."""
    collection = ee.ImageCollection(ASSET_ID)
    images = {}
    for year in years:
        subset = collection.filterDate(f"{year}-01-01", f"{year+1}-01-01")
        count = subset.size().getInfo()
        if count != 1:
            raise RuntimeError(f"Expected one image for {year}, found {count}.")
        info = ee.Image(subset.first()).getInfo()
        bands = info.get("bands", [])
        if len(bands) != 1:
            raise RuntimeError(f"Select the land-cover band explicitly for {year}: {bands}")
        images[year] = ee.Image(info["id"]).select([bands[0]["id"]]).rename("landcover")
    return images


def counties_fc():
    return (ee.FeatureCollection(BOUNDARY_ASSET)
            .filter(ee.Filter.eq("STATEFP", "51"))
            .select(["GEOID", "NAME", "NAMELSAD"]).sort("GEOID"))


classified = lambda image: image.remap(CODES, [1] * len(CODES), 0).unmask(0).eq(1)

SNAPSHOT_YEARS = list(range(START_YEAR, END_YEAR + 1, 5))


def snapshot_valid_mask(images):
    """Pixels carrying a recognized class in ALL nine five-year snapshots.

    One definition for the whole pipeline. Two masks were in use: the cover
    tables took the two endpoints, the development series took all nine.
    The totals landed within a few acres of each other, so nothing published
    was wrong, but the article claimed one footprint and the code had two,
    and a reader checking the scripts would have found the claim unsupported.
    The nine-snapshot mask is the stricter of the two and the one the
    development series needs, so it is the one everything now uses.
    """
    mask = None
    for year in SNAPSHOT_YEARS:
        c = classified(images[year])
        mask = c if mask is None else mask.And(c)
    return mask


def grid_of(image):
    """The asset's own CRS and transform, for reducers that must not resample.

    `scale=30` asks Earth Engine for 30 m in the output projection, which is
    not the same thing as the NLCD's own 30 m Albers grid: it lets the server
    pick an alignment, and a classified raster compared against itself across
    years should be read on the grid it was written on.
    """
    info = image.projection().getInfo()
    # The NLCD grid is a custom Albers; the asset carries it as WKT and
    # projection().crs() comes back null, so the WKT is what has to be passed.
    return {"crs": info["wkt"], "crsTransform": info["transform"]}


def to_groups(image):
    return image.remap(CODES, [GROUP_ID[CODE_GROUP[c]] for c in CODES])


def render(image, name, signature, width=FRAME_WIDTH):
    """Cached, validated PNG. The key covers every setting that changes the
    pixels, so a changed palette can never silently reuse an old frame."""
    path = FRAMES / f"{name}.png"
    key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()[:10]
    stamp = FRAMES / f".{name}.{key}"
    # `name` may carry a subdirectory (annual/m5_cover_1993), which puts the
    # stamp inside a sibling hidden folder that does not exist yet. Making it
    # here keeps the existing flat stamps valid -- renaming the scheme would
    # invalidate every cached frame and re-render the lot for nothing.
    stamp.parent.mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and stamp.exists():
        print("cached:", path.name, flush=True)
        return path
    view = ee.Geometry.Rectangle([WEST, SOUTH, EAST, NORTH], geodesic=False)
    url = image.getThumbURL({"region": view, "dimensions": width,
                             "crs": DISPLAY_CRS, "format": "png"})
    response = requests.get(url, timeout=900); response.raise_for_status()
    with PILImage.open(io.BytesIO(response.content)) as check:
        check.verify()                      # never cache a service error
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(response.content); tmp.replace(path)
    for old in FRAMES.glob(f".{name}.*"):
        old.unlink()
    stamp.touch()
    print("rendered:", path.name, f"{path.stat().st_size/1e6:.1f} MB", flush=True)
    return path


def acres_by_key(key_image, mask, counties, geoids, label, grid=None):
    """Area in acres per key, reduced per jurisdiction and cached on disk.

    Per county rather than one statewide region: Earth Engine parallelizes across
    features, a failed batch costs a batch rather than the run, and a whole-state
    reduceRegion at 30 m runs for tens of minutes and often times out.
    """
    folder = CACHE / label; folder.mkdir(parents=True, exist_ok=True)
    area = ee.Image.pixelArea().updateMask(mask).rename("area_m2")
    keyed = area.addBands(key_image.updateMask(mask).rename("key").toInt32())

    def fetch(ids):
        todo = [g for g in ids if not (folder / f"{g}.json").exists()]
        if not todo:
            return
        error = None
        for attempt in range(2):
            try:
                fc = keyed.reduceRegions(
                    collection=counties.filter(ee.Filter.inList("GEOID", todo)),
                    reducer=ee.Reducer.sum().group(groupField=1, groupName="key"),
                    tileScale=TILE_SCALE, **(grid or {"scale": 30}))
                feats = fc.map(lambda f: ee.Feature(None, {"GEOID": f.get("GEOID"),
                                                           "groups": f.get("groups")}))
                feats = feats.getInfo()["features"]
                if {str(f["properties"]["GEOID"]) for f in feats} != set(todo):
                    raise RuntimeError("incomplete response")
                for f in feats:
                    p = f["properties"]
                    tmp = folder / f"{p['GEOID']}.tmp"
                    tmp.write_text(json.dumps(p)); tmp.replace(folder / f"{p['GEOID']}.json")
                return
            except Exception as exc:
                error = exc
                if attempt == 0:
                    time.sleep(2)
        if len(todo) > 1:
            mid = len(todo) // 2; fetch(todo[:mid]); fetch(todo[mid:])
        else:
            raise RuntimeError(f"{label}, GEOID {todo[0]} failed; the rest is cached. "
                               f"Original error: {error}") from error

    started = time.time()
    for start in range(0, len(geoids), BATCH_SIZE):
        fetch(geoids[start:start + BATCH_SIZE])
        done = min(start + BATCH_SIZE, len(geoids))
        if done % 48 == 0 or done == len(geoids):
            print(f"  {label} {done}/{len(geoids)}  ({time.time()-started:.0f}s)", flush=True)

    totals = {}
    for geoid in geoids:
        for group in json.loads((folder / f"{geoid}.json").read_text()).get("groups") or []:
            totals[int(group["key"])] = (totals.get(int(group["key"]), 0.0)
                                         + float(group["sum"]) / M2_PER_ACRE)
    return totals


def leaflet():
    """Leaflet, from _lib/, so pages build offline.

    This used to lift the library out of a committed map page. That made a
    published figure a build dependency of the next one -- and the page it
    named, 01_v4_map1_land_cover_light.html, had already been renamed, so the
    function had been raising for some time without anyone calling it.
    """
    js, css = LIB / "leaflet.js", LIB / "leaflet.css"
    for f in (js, css):
        if not f.is_file():
            raise RuntimeError(f"{f} is missing. Any v2-v6 map page in the page "
                               f"archive still carries an inlined copy.")
    return js.read_text(), css.read_text()


# Embedded in an article, the figure carries a credit line only; the full
# source note lives in the caption and in the article's own text.
SHORT_CREDIT = "2025 Annual NLCD Collection 1.2 (USGS) · VVN Analysis"


HEIGHT_REPORT = """
<script>
/* Report our own height so the embedding page can size the frame to the
   content. A fixed frame height leaves dead space between the key and the
   figure caption, which no amount of margin tuning can remove. */
(function(){
 function h(){return Math.ceil(document.documentElement.scrollHeight);}
 function post(){try{parent.postMessage({vvnMapHeight:h()},'*');}catch(e){}}
 if(document.readyState==='complete')post();
 window.addEventListener('load',post);
 [200,800,1600].forEach(function(t){setTimeout(post,t);});
 window.addEventListener('resize',post);
})();
</script>
"""


PAGE_CSS = """
*{box-sizing:border-box}
html,body{width:100%;margin:0;padding:0;background:transparent;color:#2E2E2E;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif;overflow-x:hidden}
/* Virginia's bounds are 2.156:1 in Web Mercator. A fixed height left a
   quarter of the canvas empty above and below the state, which read as a
   gap between the map and its key. */
#map{position:relative;width:100%;aspect-ratio:2.156;height:auto;margin-bottom:0}
.leaflet-container{background:transparent;outline:none;font-family:inherit;border:0}
.leaflet-control-container{display:none!important}
.leaflet-pane img{border:0}
.caption{position:absolute;top:12px;left:58px;z-index:500;background:rgba(255,255,255,.93);
  padding:8px 13px 9px;max-width:345px}
.caption .rule{width:44px;height:4px;background:#861F41;margin-bottom:7px}
.caption .rubric{font-size:11.5px;font-weight:700;letter-spacing:.1em;
  text-transform:uppercase;color:#861F41}
.caption .year{font-size:30px;font-weight:700;line-height:1.05;color:#1A1A1A;margin-top:2px}
.caption .stat{font-size:12.5px;color:#861F41;margin-top:2px}
.key{display:flex;flex-wrap:wrap;gap:3px 12px;align-items:center;margin:2px 2px 0;
  font-size:12px;color:#565656}
.key i{display:inline-block;width:11px;height:11px;margin-right:5px;vertical-align:-1px}
.key .dot{border-radius:50%;width:12px;height:12px;box-shadow:inset 0 0 0 1px rgba(0,0,0,.28)}
.key .lab{font-weight:600;color:#1A1A1A}
.key b{font-weight:600;color:#1A1A1A;margin-left:6px;font-variant-numeric:tabular-nums}
.key.second{margin-top:3px;padding-top:3px;border-top:1px solid #E6E2DC}
.toggle{position:absolute;top:12px;right:14px;z-index:500;display:flex;gap:0;
  background:rgba(255,255,255,.93);padding:4px}
.toggle button{font:600 12px/1 "Libre Franklin",sans-serif;padding:9px 16px;
  border:1px solid #D6D2CC;background:#fff;color:#565656;cursor:pointer}
.toggle button.on{background:#861F41;border-color:#861F41;color:#fff}
.src{margin:2px 2px 0;font-size:11.5px;color:#8A8A8A}
@media (max-width:620px){.caption{left:12px;max-width:245px}}
"""


def page(title, caption_html, keys_html, source_html, body_script,
         extra_css="", theme="light"):
    """The house page: transparent background, caption block, key, source note."""
    js, css = leaflet()
    outlines = (DATA / "county_outlines.json").read_text()
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>{title}</title>
<style>
{css}
{PAGE_CSS}{THEMES[theme]["css"]}{extra_css}
</style>
<script>{js}</script>
</head><body>
<div style="position:relative">
  <div id="map"></div>
{caption_html}
</div>
{keys_html}
<div class="src">{SHORT_CREDIT}</div>
<script>
const BOUNDS={json.dumps(BOUNDS)}, OUTLINES={outlines};
// A fixed figure, not a slippy map: every way of moving or rescaling it is off,
// so the view a reader sees is the view that was composed.
const map=L.map('map',{{crs:L.CRS.EPSG3857,
  zoomControl:false,attributionControl:false,
  dragging:false,scrollWheelZoom:false,doubleClickZoom:false,touchZoom:false,
  boxZoom:false,keyboard:false,tap:false,inertia:false,zoomSnap:0}});
map.fitBounds(BOUNDS,{{padding:[0,0]}});
// the canvas is sized by its aspect ratio, so refit when the column changes
window.addEventListener('resize',function(){{
  map.invalidateSize(); map.fitBounds(BOUNDS,{{padding:[0,0]}});}});
map.getContainer().style.cursor='default';
[['cover',600],['data',610],['lines',620]].forEach(([p,z])=>{{
  map.createPane(p); map.getPane(p).style.zIndex=z;
  map.getPane(p).style.pointerEvents='none';}});
function overlay(file,pane,opacity){{
  return L.imageOverlay("../frames/"+file,BOUNDS,{{pane:pane,opacity:opacity}}).addTo(map);}}
{body_script}
L.geoJSON(OUTLINES,{{pane:'lines',style:{{color:'{THEMES[theme]["outline"]}',weight:0.6,fill:false}}}}).addTo(map);
</script>
{HEIGHT_REPORT}
</body></html>"""
