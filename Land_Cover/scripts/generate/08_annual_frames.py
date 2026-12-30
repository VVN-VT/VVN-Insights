"""Annual land-cover and new-development frames, at half width.

The dashboard's maps stepped in fives because the frames did. Everything
else about them was already annual -- the reductions, the county series, the
sliders -- but `05_rasters.py` loops SNAPSHOTS, and nothing rendered the
cover frames at all: the nine in assets/frames came from a notebook that is
no longer in the pipeline. Three places were checked before writing this and
all three hold the same nine dates: the article's frames, the dashboard's
www/rasters, and the reference package's data.json.

Half width on purpose. At the full 3000 px the forty-one cover frames come
to about 37 MB, which is more than a Shiny bundle should carry and far more
than a 720-pixel-wide map can show. At 1500 the set lands near 10 MB and
nothing visible changes: the frames are already downsampled by every figure
that draws them.

Writes assets/frames/annual/, left separate from the nine full-width frames
the article's figures use. Those are unchanged -- Figures 1, 3 and 4 sample
them at full resolution and should keep doing so.
"""
import pathlib
import sys
import time

import ee

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import vvn_common as C

YEARS = list(range(C.START_YEAR, C.END_YEAR + 1))
OUT = C.FRAMES / "annual"
HALF = C.FRAME_WIDTH // 2
DEV_COLORS = {21: "#E69F00", 22: "#56B4E9", 23: "#009E73", 24: "#CC79A7"}

# the seven groups in GROUP_ID order, in the source palette every consumer
# already knows how to remap
GROUPS = [g for g in C.GROUP_CODES if g != "Ice/snow"]
COVER_PALETTE = [C.MAP_COLORS[g] for g in C.GROUP_CODES]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    print("Earth Engine:", C.EE_PROJECT,
          f"({C.initialize_earth_engine()})", flush=True)
    images = C.load_years(tuple(YEARS))
    counties = C.counties_fc()
    valid = C.snapshot_valid_mask(images)
    not_base = images[C.START_YEAR].remap(C.DEVELOPED, [1] * 4, 0).eq(1).Not()

    print(f"\n{len(YEARS)} cover frames at {HALF}px", flush=True)
    for y in YEARS:
        t0 = time.time()
        layer = (C.to_groups(images[y]).updateMask(valid)
                 .clipToCollection(counties)
                 .visualize(min=1, max=len(C.GROUP_CODES),
                            palette=COVER_PALETTE))
        C.render(layer, f"annual/m5_cover_{y}",
                 {"v": 1, "year": y, "width": HALF, "mask": "nine-snapshot",
                  "palette": COVER_PALETTE}, width=HALF)
        print(f"   cover {y} ({time.time() - t0:.0f}s)", flush=True)

    # the cumulative footprint, by the class each acre most recently held
    print(f"\n{len(YEARS)} development frames at {HALF}px", flush=True)
    ever = None
    for y in YEARS:
        t0 = time.time()
        if y == C.START_YEAR:
            layer = ee.Image(0).selfMask().clipToCollection(counties)
        else:
            col = ee.ImageCollection([
                images[t].remap(C.DEVELOPED, [1, 2, 3, 4], 0)
                         .selfMask().updateMask(not_base)
                for t in range(C.START_YEAR, y + 1)])
            rec = col.reduce(ee.Reducer.lastNonNull()).rename("k")
            layer = (rec.updateMask(valid).selfMask()
                     .reduceNeighborhood(
                         reducer=ee.Reducer.mode(),
                         kernel=ee.Kernel.circle(C.DOT_METERS, "meters"),
                         skipMasked=False)
                     .selfMask().clipToCollection(counties))
        C.render(layer.visualize(min=1, max=4,
                                 palette=[DEV_COLORS[c] for c in C.DEVELOPED]),
                 f"annual/m7_newdev_{y}",
                 {"v": 1, "year": y, "width": HALF, "basis": "annual-cumulative",
                  "klass": "last-developed", "dot_m": C.DOT_METERS,
                  "palette": [DEV_COLORS[c] for c in C.DEVELOPED]}, width=HALF)
        print(f"   newdev {y} ({time.time() - t0:.0f}s)", flush=True)

    # Land entering development for the first time in the year itself. The
    # cumulative frames answer "has this ever been built on"; this one answers
    # "was it built on now", which is what an annual map should show. Computed
    # from the source classification, never by differencing two display PNGs.
    print(f"\n{len(YEARS)} first-entry frames at {HALF}px", flush=True)
    for y in YEARS:
        t0 = time.time()
        if y == C.START_YEAR:
            # the baseline year has nothing "new" by definition
            layer = ee.Image(0).selfMask().clipToCollection(counties)
        else:
            dev_now = images[y].remap(C.DEVELOPED, [1] * 4, 0).eq(1)
            before = (ee.ImageCollection([
                images[t].remap(C.DEVELOPED, [1] * 4, 0)
                for t in range(C.START_YEAR, y)])
                .reduce(ee.Reducer.max()).eq(1))
            first = dev_now.And(not_base).And(before.Not()).updateMask(valid).selfMask()
            # a single year's entrants are a scatter of pixels; the same dot
            # dilation the cumulative frames use keeps them visible at half width
            layer = (first.reduceNeighborhood(
                         reducer=ee.Reducer.max(),
                         kernel=ee.Kernel.circle(C.DOT_METERS, "meters"),
                         skipMasked=False)
                     .selfMask().clipToCollection(counties))
        C.render(layer.visualize(min=1, max=1, palette=["#F589B8"]),
                 f"annual/annual_new_{y}",
                 {"v": 1, "year": y, "width": HALF, "basis": "first-entry",
                  "dot_m": C.DOT_METERS, "palette": ["#F589B8"]}, width=HALF)
        print(f"   first-entry {y} ({time.time() - t0:.0f}s)", flush=True)

    tot = sum(p.stat().st_size for p in OUT.glob("*.png"))
    print(f"\nwrote {len(list(OUT.glob('*.png')))} frames, "
          f"{tot / 1048576:.1f} MB in {OUT}", flush=True)


if __name__ == "__main__":
    main()
