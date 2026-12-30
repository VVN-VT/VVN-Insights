"""Cumulative new development by its most recent class, on the ANNUAL mask.

v6 carried three different totals for the same quantity, because three
reductions each drew the line somewhere else:

  832,559 ac  endpoint       1985 against 2025 only          -> the 51/28/17/4 split
  844,668 ac  five-year cum  accumulated over nine snapshots -> the maps' class mix
  848,490 ac  annual cum     accumulated over all 41 years   -> the headline and county tabs

The article quoted the headline from the third and the class split from the
first, so "51% of 848,000 acres" was never a figure anything had computed.

This reduction puts the class split on the SAME footprint as the headline: the
annual cumulative mask of 08_v6_cumulative_annual.py, with the developed class
carried forward from the last year in which a pixel was developed. Its county
totals reproduce that script's cum_src sums exactly, which is the check at the
bottom of this file.

The accumulation is an ImageCollection reduction rather than a chain of
.where() calls. Both give the same pixels; `lastNonNull` over 41 masked images
keeps the graph shallow enough that a 41-year mask reduces in minutes instead
of timing out.

Validity stays the NINE-SNAPSHOT mask, matching every other figure on the page.
Resumable: each year is written once and skipped on a re-run.
"""
import json, pathlib, sys, time
import ee

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import vvn_common as C

SNAPSHOTS = list(range(1985, 2026, 5))      # validity mask, and the cross-check
YEARS = list(range(1985, 2026))             # what we now report: every year
# The nine-snapshot mask is deliberately kept: it is what every other figure
# on the page is built on, so the annual series stays on the same footprint.
OUT = ROOT / "_checkpoints" / "cumdev_class_annual"
OUT.mkdir(parents=True, exist_ok=True)
BATCH, TILESCALE, M2A = 12, 8, 4046.8564224

print("Earth Engine:", C.EE_PROJECT, f"({C.initialize_earth_engine()})", flush=True)
images = C.load_years(list(range(1985, 2026)))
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
not_base = images[C.START_YEAR].remap(C.DEVELOPED, [1] * 4, 0).eq(1).Not()


def recent_class(upto):
    """Class held at the last year <= upto in which the pixel was developed.

    Masked where the pixel was developed in 1985, or never developed since, so
    the result's own mask is the cumulative "ever developed" footprint.
    """
    col = ee.ImageCollection([
        images[y].remap(C.DEVELOPED, [1, 2, 3, 4], 0).selfMask().updateMask(not_base)
        for y in range(1985, upto + 1)])
    return col.reduce(ee.Reducer.lastNonNull()).rename("k")


def fetch(key_img, mask, ids, depth=0):
    area = ee.Image.pixelArea().updateMask(mask).rename("area_m2")
    key = key_img.updateMask(mask).toInt32().rename("key")
    fc = (area.addBands(key)
          .reduceRegions(collection=counties.filter(ee.Filter.inList("GEOID", ids)),
                         reducer=ee.Reducer.sum().group(groupField=1, groupName="key"),
                         tileScale=TILESCALE, **GRID))
    for attempt in range(2):
        try:
            feats = fc.getInfo()["features"]
            if {str(f["properties"]["GEOID"]).zfill(5) for f in feats} != set(ids):
                raise RuntimeError("incomplete")
            out = {}
            for f in feats:
                acres = [0.0] * 4
                for e in (f["properties"].get("groups") or []):
                    k = int(e["key"])
                    if 1 <= k <= 4:
                        acres[k - 1] += float(e["sum"]) / M2A
                out[str(f["properties"]["GEOID"]).zfill(5)] = [round(a, 1) for a in acres]
            return out
        except Exception as exc:
            if attempt == 0:
                time.sleep(3); continue
            if len(ids) > 1 and depth < 5:
                mid = len(ids) // 2
                o = fetch(key_img, mask, ids[:mid], depth + 1)
                o.update(fetch(key_img, mask, ids[mid:], depth + 1))
                return o
            raise RuntimeError(f"GEOID {ids}: {exc}") from exc


for year in YEARS:
    path = OUT / f"{year}.json"
    if path.exists():
        print(f"  {year}: cached", flush=True); continue
    t0 = time.time()
    if year == C.START_YEAR:
        rows = {g: [0.0] * 4 for g in geoids}      # nothing is new in the baseline year
    else:
        rec = recent_class(year)
        mask = rec.mask().And(valid_all)
        rows = {}
        for i in range(0, len(geoids), BATCH):
            rows.update(fetch(rec, mask, geoids[i:i + BATCH]))
    tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(rows)); tmp.replace(path)
    agg = [sum(v[i] for v in rows.values()) for i in range(4)]
    t = sum(agg) or 1
    print(f"  {year}: {t:>9,.0f} ac  open {100*agg[0]/t:4.1f}%  low {100*agg[1]/t:4.1f}%  "
          f"med {100*agg[2]/t:4.1f}%  high {100*agg[3]/t:4.1f}%  ({time.time()-t0:.0f}s)",
          flush=True)

# The point of the run: this must agree with the headline series county by county.
ANN = ROOT / "_checkpoints" / "cumulative_annual"
print("\nagainst 08_v6_cumulative_annual.py (same mask, so the totals must match):", flush=True)
worst = 0.0
for year in SNAPSHOTS:
    mine = json.loads((OUT / f"{year}.json").read_text())
    theirs = json.loads((ANN / f"{year}.json").read_text())["cum_src"]
    a, b = sum(sum(v) for v in mine.values()), sum(sum(v) for v in theirs.values())
    gap = max((abs(sum(mine[g]) - sum(theirs.get(g, [0] * 5))) for g in mine), default=0.0)
    worst = max(worst, gap)
    print(f"  {year}: {a:>9,.0f} vs {b:>9,.0f}  "
          f"({'match' if abs(a-b) < 1 else f'DIFFERS by {a-b:+,.0f}'}), "
          f"worst county gap {gap:.1f} ac", flush=True)
print(f"\nworst single-county disagreement across all years: {worst:.1f} acres", flush=True)
print("slots: developed open space, low, medium, high intensity", flush=True)

# The dashboard reads a flat annual table rather than 41 checkpoint files.
import csv
CSV = ROOT.parent / "datasets" / "county_development_intensity_annual.csv"
CSV.parent.mkdir(parents=True, exist_ok=True)
with CSV.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["GEOID", "year", "open_space_acres", "low_acres",
                "medium_acres", "high_acres"])
    rows = 0
    for year in YEARS:
        data = json.loads((OUT / f"{year}.json").read_text())
        for g in sorted(data):
            w.writerow([g, year] + [round(v, 1) for v in data[g]])
            rows += 1
assert rows == len(geoids) * len(YEARS), (rows, len(geoids), len(YEARS))
print(f"\nwrote {CSV.name}: {rows:,} rows "
      f"({len(geoids)} jurisdictions x {len(YEARS)} years)", flush=True)
