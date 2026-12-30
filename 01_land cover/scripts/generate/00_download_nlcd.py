"""Prepare the shared inputs: the asset audit, the county outlines and
the endpoint summaries. Needs Earth Engine. Writes no figure.

Was 00_download_nlcd.ipynb; converted so every step in the pipeline can
be run the same way, from the command line.
"""

# # Step 0 -- acquire and validate the dataset. Run this before any map script.
#
# Pulls the Annual NLCD land-cover collection and the 2018 county boundaries from
# Earth Engine, checks that the years are all present, all from one release and all
# on one grid, and writes what the figures are built from into ../datasets/:
#
#   nlcd_asset_audit.json   one record per year: asset id, band, CRS, grid, version
#   run_manifest.json       what was asked for, what came back, and a run id
#   county_outlines.json    133 jurisdictions, thinned for web display
#   nlcd_class_areas.json   acres per land-cover group, 1985 and 2025
#
# Nothing here draws anything. Re-running is cheap: the audit is re-fetched, but
# the acreage is cached per jurisdiction under ../datasets/_area_cache/.

from datetime import datetime, timezone
import json, hashlib, sys

import ee
from shapely.geometry import shape, mapping

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()))
import vvn_common as C

YEARS = list(range(C.START_YEAR, C.END_YEAR + 1))
ALLOW_MIXED_RELEASES = False

print("Earth Engine:", C.EE_PROJECT, f"({C.initialize_earth_engine()})", flush=True)

# ## Every year present, once

collection = ee.ImageCollection(C.ASSET_ID)
timestamps = collection.aggregate_array("system:time_start").getInfo()
available = sorted({datetime.fromtimestamp(t / 1000, timezone.utc).year
                    for t in timestamps if t is not None})
print(f"Collection holds {len(available)} years: {available[0]}-{available[-1]}", flush=True)
missing = sorted(set(YEARS) - set(available))
if missing:
    sys.exit(f"Missing years: {missing}. Inspect the collection; do not shift the period.")

audit = []
for year in YEARS:
    subset = collection.filterDate(f"{year}-01-01", f"{year+1}-01-01")
    count = subset.size().getInfo()
    if count != 1:
        sys.exit(f"Expected one image for {year}, found {count}.")
    info = ee.Image(subset.first()).getInfo()
    bands = info.get("bands", [])
    if len(bands) != 1:
        sys.exit(f"Select the land-cover band explicitly for {year}: {bands}")
    audit.append({"year": year, "asset_id": info.get("id"), "band": bands[0]["id"],
                  "crs": bands[0].get("crs"), "transform": bands[0].get("crs_transform"),
                  "properties": {k: v for k, v in (info.get("properties") or {}).items()
                                 if k in ("version", "product", "system:time_start")}})
    if year % 10 == 0 or year == C.END_YEAR:
        print(f"  audited through {year}", flush=True)

(C.DATA / "nlcd_asset_audit.json").write_text(json.dumps(audit, indent=2))

# ## One release, one grid

releases = sorted({r["properties"].get("version") for r in audit
                   if r["properties"].get("version")})
print("Release tags:", releases or "none found", flush=True)
if len(releases) > 1 and not ALLOW_MIXED_RELEASES:
    sys.exit(f"Mixed releases {releases}. Resolve version consistency first.")

# Annual NLCD sits on a custom Albers grid, so the projection can come back as
# WKT with no "crs" key. Read whichever form is present.
grids = {(r["crs"], tuple(r["transform"])) for r in audit}
if len(grids) != 1:
    sys.exit(f"{len(grids)} different grids across the years; align before comparing.")
CRS, TRANSFORM = grids.pop(); TRANSFORM = list(TRANSFORM)
print("One grid for all years:", TRANSFORM, flush=True)

# ## Jurisdictions

counties = C.counties_fc()
boundary_json = counties.getInfo()
GEOIDS = [str(f["properties"]["GEOID"]).zfill(5) for f in boundary_json["features"]]
print(f"Reporting units: {len(GEOIDS)} counties and independent cities", flush=True)


def thin(geometry):
    """19 MB of coastline detail is wasted on a state-level map."""
    simplified = shape(geometry).buffer(0).simplify(0.001, preserve_topology=True)
    return json.loads(json.dumps(mapping(simplified)),
                      parse_float=lambda s: round(float(s), 4))


(C.DATA / "county_outlines.json").write_text(json.dumps({
    "type": "FeatureCollection", "features": [
        {"type": "Feature",
         "properties": {"GEOID": str(f["properties"]["GEOID"]).zfill(5),
                        "NAMELSAD": f["properties"]["NAMELSAD"]},
         "geometry": thin(f["geometry"])}
        for f in boundary_json["features"]]}))

# ## How much of each group, at each end

# Map 1's headline, on the pipeline's one validity mask: a pixel counts where
# it carries a recognized class in all nine five-year snapshots.
# all nine, because the mask needs all nine -- not just the two endpoints
images = C.load_years(tuple(C.SNAPSHOT_YEARS))
valid = C.snapshot_valid_mask(images)
grid = C.grid_of(images[C.START_YEAR])
group_name = {i: g for g, i in C.GROUP_ID.items()}

areas = {}
for year in (C.START_YEAR, C.END_YEAR):
    totals = C.acres_by_key(C.to_groups(images[year]), valid, counties, GEOIDS,
                            f"groups_{year}", grid=grid)
    areas[str(year)] = {group_name[k]: v for k, v in sorted(totals.items())}

(C.DATA / "nlcd_class_areas.json").write_text(json.dumps(areas, indent=2))

print(f"\nLand cover, acres {C.START_YEAR} -> {C.END_YEAR}", flush=True)
for group in C.GROUP_CODES:
    a = areas[str(C.START_YEAR)].get(group, 0.0)
    b = areas[str(C.END_YEAR)].get(group, 0.0)
    if a or b:
        print(f"  {C.GROUP_LABEL[group]:<16} {a:>12,.0f} -> {b:>12,.0f}  {b-a:>+11,.0f}",
              flush=True)

total_a = sum(areas[str(C.START_YEAR)].values())
total_b = sum(areas[str(C.END_YEAR)].values())
if abs(total_a - total_b) / total_a > 0.001:
    sys.exit(f"Mapped area moved between years ({total_a:,.0f} vs {total_b:,.0f}); "
             "the validity mask should hold it fixed.")

# The definitions below describe the whole pipeline, not just this script, so
# that one file says what every published number means. They were stale for a
# while -- still describing a three-figure endpoint analysis after the article
# had moved to six figures and an annual cumulative basis -- which is exactly
# the failure a manifest exists to prevent.
manifest = {"script_version": "5.0-six-figures-annual-cumulative",
            "asset_id": C.ASSET_ID, "nlcd_release": "Annual NLCD Collection 1.2",
            "years": YEARS, "releases": releases, "grid": TRANSFORM, "crs": CRS,
            "display_crs": C.DISPLAY_CRS, "boundary_asset": C.BOUNDARY_ASSET,
            "jurisdictions": len(GEOIDS),
            "period": f"{C.START_YEAR}-{C.END_YEAR}",
            "validity": "this script and the cover snapshots: classified in "
                        "1985 and in 2025; the development series "
                        "(02/03/04): classified in all nine five-year "
                        "snapshots. The two footprints agree to within a few "
                        "acres in 27.4 million",
            "new_development": "land not developed in 1985 that is classified "
                               "as developed in any later year; it enters in "
                               "the first such year and stays counted, so the "
                               "series is cumulative and no acre is counted "
                               "twice",
            "development_intensity": "a cumulative-development acre is labeled "
                                     "by the most recent developed class "
                                     "observed for it, in four classes by "
                                     "impervious share: open space under 20%, "
                                     "low 20-49%, medium 50-79%, high 80%+",
            "land_denominators": {
                "total_mapped_acres": "all seven cover groups",
                "mapped_land_excluding_open_water_acres":
                    "the above with open water removed; this is what the "
                    "3.34% footprint and the 3.3% Northern Virginia share "
                    "are taken against"},
            "mapped_acres": round(total_a, 1), "audit": audit}
manifest["run_id"] = hashlib.sha256(
    json.dumps(manifest, sort_keys=True).encode()).hexdigest()[:16]
manifest["retrieved_utc"] = datetime.now(timezone.utc).isoformat()
(C.DATA / "run_manifest.json").write_text(json.dumps(manifest, indent=2))

print(f"\nRun id {manifest['run_id']}  |  {total_a:,.0f} acres mapped at both ends")
print("Written to", C.DATA, flush=True)
