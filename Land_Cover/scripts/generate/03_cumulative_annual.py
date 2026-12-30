"""Cumulative development for every year, 1985-2025, per county.

Same definition as 05_v6_cumulative.py -- a pixel counts from the first year in
which it is classified developed and keeps counting -- but stepped annually
rather than every five years, because the county tabs read year by year.

Validity stays the NINE-SNAPSHOT mask, not a 41-year one, so these numbers sit
on the same 27,375,151-acre footprint as the rest of the article. Widening the
mask to all 41 years would quietly shrink the footprint and break that.

Only cum_src is swept here: it carries both the county total (its sum) and the
1985 source split, which is everything the county tabs need. cum_dev and alldev
stay on the five-year run, which is where they are used.

Resumable: each year is written once and skipped on a re-run.
"""
import json, pathlib, sys, time
import ee

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import vvn_common as C

SNAPSHOTS = list(range(1985, 2026, 5))      # the validity mask
YEARS = list(range(1985, 2026))             # what we step through
OUT = ROOT / "_checkpoints" / "cumulative_annual"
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
for y in SNAPSHOTS:
    c = C.classified(images[y])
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
for year in YEARS:
    dev_y = images[year].remap(C.DEVELOPED, [1, 2, 3, 4], 0)
    ever = ever.Or(dev_y.gt(0).And(dev_base.Not()))

    path = OUT / f"{year}.json"
    if path.exists():
        print(f"  {year}: cached", flush=True); continue
    t0 = time.time()
    rec = {"cum_src": sweep(source_id, ever.And(valid_all), OTHER)}
    tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(rec)); tmp.replace(path)
    cum = sum(sum(v) for v in rec["cum_src"].values())
    print(f"  {year}: cumulative {cum:>9,.0f} ac  ({time.time()-t0:.0f}s)", flush=True)

print("\nslots -> cum_src:", SOURCES + ["Other"])

# The R dashboard reads a flat annual table rather than 41 checkpoint files.
# Its own vvn_data.json carries an older extraction whose county split differs
# from this one by up to 38 acres (the statewide totals agree), so the app and
# the article disagreed county by county. Publishing the series the article
# actually uses is what lets both read the same numbers.
import csv
CSV = ROOT.parent / "datasets" / "county_cumulative_development_annual.csv"
CSV.parent.mkdir(parents=True, exist_ok=True)
COLS = ["from_forest_acres", "from_farmland_acres", "from_shrub_grass_acres",
        "from_wetland_acres", "from_other_acres"]
with CSV.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["GEOID", "year", "cumulative_new_development_acres"] + COLS)
    rows = 0
    for year in YEARS:
        data = json.loads((OUT / f"{year}.json").read_text())["cum_src"]
        for g in sorted(data):
            w.writerow([g, year, round(sum(data[g]), 1)]
                       + [round(v, 1) for v in data[g]])
            rows += 1
assert rows == len(geoids) * len(YEARS), (rows, len(geoids), len(YEARS))
print(f"wrote {CSV.name}: {rows:,} rows "
      f"({len(geoids)} jurisdictions x {len(YEARS)} years)", flush=True)
