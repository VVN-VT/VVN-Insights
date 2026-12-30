"""Cumulative development, and the totals the summary table needs.

Three things come out of one pass, all on the same definition so the figures
agree with each other:

  cum_src   newly developed land by its 1985 cover, per county      -> Map 3
  cum_dev   the same land by the class it held when first developed -> Map 2
  alldev    ALL developed land by class, statewide                  -> Map 1 + table

"Cumulative" here is **first observed development**: a pixel counts from the
first snapshot in which it is classified developed, and keeps counting
afterwards, so the footprint only ever grows. That is different from the
snapshot-status definition used until now, under which a pixel can drop out of
a later year -- the union over the nine snapshots is about 19% larger than the
2025 snapshot alone.

Class is taken at FIRST development rather than "most recent", because a pixel
that later leaves the developed classes has no current class to report, and
first-development is well defined for every pixel in the mask.

Validity is the nine-year footprint, matching the rasters these numbers sit
under. Resumable: each year is written once and skipped on a re-run.
"""
import json, pathlib, sys, time
import ee

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import vvn_common as C

YEARS = list(range(1985, 2026, 5))
OUT = ROOT / "_checkpoints" / "cumulative"
OUT.mkdir(parents=True, exist_ok=True)
BATCH, TILESCALE, M2A = 12, 8, 4046.8564224

SOURCES = ["Forest", "Agriculture", "Shrub/grass", "Wetlands"]
SRC_ID = {g: i + 1 for i, g in enumerate(SOURCES)}
OTHER = len(SOURCES) + 1

print("Earth Engine:", C.EE_PROJECT, f"({C.initialize_earth_engine()})", flush=True)
images = C.load_years(YEARS)
counties = C.counties_fc()
geoids = [str(f["properties"]["GEOID"]).zfill(5)
          for f in json.loads((ROOT.parent / "datasets" / "county_outlines.json").read_text())["features"]]

valid_all = None
for im in images.values():
    c = C.classified(im)
    valid_all = c if valid_all is None else valid_all.And(c)
# The asset's own Albers grid, not "30 m in whatever projection the
# server picks": a classified raster compared against itself across
# years should be read on the grid it was written on.
GRID = C.grid_of(images[C.START_YEAR])
base = images[C.START_YEAR]
dev_base = base.remap(C.DEVELOPED, [1] * 4, 0).eq(1)
source_id = base.remap(C.CODES, [SRC_ID.get(C.CODE_GROUP[c], OTHER) for c in C.CODES])

def grouped(key_img, mask, ids):
    area = ee.Image.pixelArea().updateMask(mask).rename("area_m2")
    key = key_img.updateMask(mask).toInt32().rename("key")
    return (area.addBands(key)
            .reduceRegions(collection=counties.filter(ee.Filter.inList("GEOID", ids)),
                           reducer=ee.Reducer.sum().group(groupField=1, groupName="key"),
                           tileScale=TILESCALE, **GRID))

def fetch(key_img, mask, ids, slots, depth=0):
    for attempt in range(2):
        try:
            feats = grouped(key_img, mask, ids).getInfo()["features"]
            got = {str(f["properties"]["GEOID"]).zfill(5) for f in feats}
            if got != set(ids):
                raise RuntimeError("incomplete")
            out = {}
            for f in feats:
                acres = [0.0] * slots
                for e in (f["properties"].get("groups") or []):
                    k = int(e["key"])
                    if 1 <= k <= slots:
                        acres[k - 1] += float(e["sum"]) / M2A
                out[str(f["properties"]["GEOID"]).zfill(5)] = [round(a, 1) for a in acres]
            return out
        except Exception as exc:
            if attempt == 0:
                time.sleep(3); continue
            if len(ids) > 1 and depth < 5:
                mid = len(ids) // 2
                o = fetch(key_img, mask, ids[:mid], slots, depth + 1)
                o.update(fetch(key_img, mask, ids[mid:], slots, depth + 1))
                return o
            raise RuntimeError(f"GEOID {ids}: {exc}") from exc

def sweep(key_img, mask, slots):
    out = {}
    for i in range(0, len(geoids), BATCH):
        out.update(fetch(key_img, mask, geoids[i:i + BATCH], slots))
    return out

ever = ee.Image(0)
first_class = ee.Image(0)
for year in YEARS:
    dev_y = images[year].remap(C.DEVELOPED, [1, 2, 3, 4], 0)       # 0 where not developed
    new_here = dev_y.gt(0).And(dev_base.Not()).And(ever.eq(0))
    first_class = first_class.where(new_here, dev_y)               # class at first development
    ever = ever.Or(dev_y.gt(0).And(dev_base.Not()))

    path = OUT / f"{year}.json"
    if path.exists():
        print(f"  {year}: cached", flush=True); continue
    t0 = time.time()
    mask = ever.And(valid_all)
    rec = {"cum_src": sweep(source_id, mask, OTHER),
           "cum_dev": sweep(first_class, mask, 4),
           "alldev":  sweep(images[year].remap(C.DEVELOPED, [1, 2, 3, 4], 0),
                            images[year].remap(C.DEVELOPED, [1] * 4, 0).eq(1).And(valid_all), 4)}
    tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(rec)); tmp.replace(path)
    cum = sum(sum(v) for v in rec["cum_src"].values())
    alld = sum(sum(v) for v in rec["alldev"].values())
    print(f"  {year}: cumulative {cum:>9,.0f} ac | all developed {alld:>10,.0f} ac "
          f"({time.time()-t0:.0f}s)", flush=True)

print("\nslots -> cum_src:", SOURCES + ["Other"], "| cum_dev & alldev: open space, low, medium, high")
