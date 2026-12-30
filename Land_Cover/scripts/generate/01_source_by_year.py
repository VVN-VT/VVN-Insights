"""Per-county, per-snapshot breakdown of newly developed land by its 1985 cover.

This is what Map 3's county tab needs in order to move with the slider. The
endpoint matrix already cached only covers 1985 -> 2025, so the intervening
snapshots have never been reduced.

Validity matches the figure: a pixel counts only where every one of the nine
snapshot years carries a recognized class, which is the same footprint the
m5_source rasters are drawn on. Using the endpoint footprint here instead would
make the county numbers disagree with the pixels above them.

Resumable: each year is written once and skipped on a re-run.
"""
import json, pathlib, sys, time
import ee

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import vvn_common as C

YEARS = list(range(1985, 2026, 5))
OUT = ROOT / "_checkpoints" / "source_by_year"
OUT.mkdir(parents=True, exist_ok=True)
BATCH, TILESCALE = 12, 8

SOURCES = ["Forest", "Agriculture", "Shrub/grass", "Wetlands"]
SRC_ID = {g: i + 1 for i, g in enumerate(SOURCES)}
OTHER_ID = len(SOURCES) + 1

print("Earth Engine:", C.EE_PROJECT, f"({C.initialize_earth_engine()})", flush=True)
images = C.load_years(YEARS)
counties = C.counties_fc()
geoids = [str(f["properties"]["GEOID"]).zfill(5)
          for f in json.loads((ROOT.parent / "datasets" / "county_outlines.json").read_text())["features"]]

valid_all = None
for im in images.values():
    c = C.classified(im)
    valid_all = c if valid_all is None else valid_all.And(c)
base = images[C.START_YEAR]
dev_base = base.remap(C.DEVELOPED, [1] * 4, 0).eq(1)
source_id = base.remap(C.CODES,
                       [SRC_ID.get(C.CODE_GROUP[c], OTHER_ID) for c in C.CODES])

def fetch(year, ids, depth=0):
    im = images[year]
    new_dev = im.remap(C.DEVELOPED, [1] * 4, 0).eq(1).And(dev_base.Not()).And(valid_all)
    area = ee.Image.pixelArea().updateMask(new_dev).rename("area_m2")
    key = source_id.updateMask(new_dev).toInt32().rename("key")
    fc = (area.addBands(key)
          .reduceRegions(collection=counties.filter(ee.Filter.inList("GEOID", ids)),
                         reducer=ee.Reducer.sum().group(groupField=1, groupName="key"),
                         scale=30, tileScale=TILESCALE))
    for attempt in range(2):
        try:
            feats = fc.getInfo()["features"]
            got = {str(f["properties"]["GEOID"]).zfill(5) for f in feats}
            if got != set(ids):
                raise RuntimeError(f"incomplete: {len(got)}/{len(ids)}")
            return {str(f["properties"]["GEOID"]).zfill(5): (f["properties"].get("groups") or [])
                    for f in feats}
        except Exception as exc:
            if attempt == 0:
                time.sleep(3); continue
            if len(ids) > 1 and depth < 5:          # split and retry, as upstream does
                mid = len(ids) // 2
                out = fetch(year, ids[:mid], depth + 1)
                out.update(fetch(year, ids[mid:], depth + 1))
                return out
            raise RuntimeError(f"{year} GEOID {ids}: {exc}") from exc

for year in YEARS:
    path = OUT / f"{year}.json"
    if path.exists():
        print(f"  {year}: cached", flush=True); continue
    t0 = time.time(); rows = {}
    for i in range(0, len(geoids), BATCH):
        rows.update(fetch(year, geoids[i:i + BATCH]))
    out = {}
    for g, groups in rows.items():
        acres = [0.0] * (OTHER_ID)
        for e in groups:
            k = int(e["key"])
            if 1 <= k <= OTHER_ID:
                acres[k - 1] += float(e["sum"]) / 4046.8564224
        out[g] = [round(a, 1) for a in acres]
    tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(out)); tmp.replace(path)
    tot = sum(sum(v) for v in out.values())
    print(f"  {year}: {len(out)} counties, {tot:,.0f} acres  ({time.time()-t0:.0f}s)", flush=True)

print("\norder of the five slots:", SOURCES + ["Other"])
