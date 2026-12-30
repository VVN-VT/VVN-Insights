"""The v7 rasters: cumulative development, and a relief base to sit it on.

Two things are wrong with the v6 frames, and one thing is missing.

WRONG 1 -- m5_newdev_<year>.png is snapshot status, not cumulative. It is
rendered from `developed_now AND NOT developed_1985`, so a pixel that leaves
the developed classes disappears from the map. Both figures that use it caption
it "a pixel counts from the first year it appears and keeps counting, so the
area only grows", and the stat line above it reads from the cumulative series.
The county tab was cumulative; the pixels under it were not.

WRONG 2 -- the key calls the color "its most recent class", but a snapshot
raster can only show the current one.

MISSING -- the figures have no relief. Virginia's development follows the
valleys, the Piedmont fall line and the coastal flats, and a flat choropleth
hides the one variable that explains the pattern. A hillshade under the land
cover is the move that carries the Popovic land-cover maps, and it costs one
render.

m7_newdev_<year> fixes both: the mask is the annual cumulative footprint, and
the color is the class held at the last year the pixel was developed. It is
the raster form of 10_v7_cumdev_class_annual.py, so figure and number agree.

The accumulation is an ImageCollection reduction rather than chained .where()
calls -- same pixels, shallow enough graph that a 41-year mask renders in under
a minute instead of timing out.
"""
import json, pathlib, sys, time
import ee

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import vvn_common as C

SNAPSHOTS = list(range(1985, 2026, 5))
DEV_COLORS = {21: "#E69F00", 22: "#56B4E9", 23: "#009E73", 24: "#CC79A7"}

print("Earth Engine:", C.EE_PROJECT, f"({C.initialize_earth_engine()})", flush=True)
images = C.load_years(list(range(1985, 2026)))
counties = C.counties_fc()

valid_all = None
for y in SNAPSHOTS:
    c = C.classified(images[y])
    valid_all = c if valid_all is None else valid_all.And(c)
not_base = images[C.START_YEAR].remap(C.DEVELOPED, [1] * 4, 0).eq(1).Not()


def recent_class(upto):
    """Class at the last year <= upto in which the pixel was developed.

    The result's own mask is the cumulative footprint: a pixel enters when it
    is first classified developed and never leaves.
    """
    col = ee.ImageCollection([
        images[y].remap(C.DEVELOPED, [1, 2, 3, 4], 0).selfMask().updateMask(not_base)
        for y in range(1985, upto + 1)])
    return col.reduce(ee.Reducer.lastNonNull()).rename("k")


# ---- 1. cumulative new development, by most recent class -------------------
for year in SNAPSHOTS:
    t0 = time.time()
    if year == C.START_YEAR:
        # nothing is new in the baseline year; render an empty frame so the
        # slider has something to show rather than a 404
        layer = ee.Image(0).selfMask().clipToCollection(counties)
    else:
        rec = recent_class(year).updateMask(valid_all)
        layer = (rec.selfMask().reduceNeighborhood(
            reducer=ee.Reducer.mode(),
            kernel=ee.Kernel.circle(C.DOT_METERS, "meters"),
            skipMasked=False).selfMask().clipToCollection(counties))
    C.render(layer.visualize(min=1, max=4,
                             palette=[DEV_COLORS[c] for c in C.DEVELOPED]),
             f"m7_newdev_{year}",
             {"v": 7, "year": year, "basis": "annual-cumulative",
              "klass": "last-developed", "dot_m": C.DOT_METERS,
              "palette": [DEV_COLORS[c] for c in C.DEVELOPED]})
    print(f"   {year} ({time.time()-t0:.0f}s)", flush=True)

# ---- 2. the relief base ----------------------------------------------------
# NASADEM over the same window and projection as every other frame, so it
# registers pixel for pixel with the land cover above it. Rendered on its own
# rather than blended into each frame: one image, reused by all nine years and
# by all three figures, and the article can fade it independently.
t0 = time.time()
dem = ee.Image("NASA/NASADEM_HGT/001").select("elevation")
shade = ee.Terrain.hillshade(dem.multiply(3), 315, 45)   # z-factor for visible relief
C.render(shade.visualize(min=0, max=255, palette=["#000000", "#FFFFFF"])
            .clipToCollection(counties),
         "m7_hillshade",
         {"v": 7, "dem": "NASADEM", "az": 315, "alt": 45, "zfactor": 3})
print(f"   hillshade ({time.time()-t0:.0f}s)", flush=True)

print("\nwrote m7_newdev_<year>.png x9 and m7_hillshade.png", flush=True)
