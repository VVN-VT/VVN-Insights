"""Per-county land-cover composition at the nine five-year snapshots.

Figure 2's county tab names the cover that is LARGEST in each jurisdiction, and
that needs all seven groups per county per year. The annual county file carries
only forest, farmland and developed, which is most of Virginia but not all of
it: thirteen jurisdictions are largest in open water or wetland, and three
classes would have mislabeled every one of them as something they are not.

1985 and 2025 were already reduced by step 00. This adds the seven snapshots
between, reusing that same on-disk cache under datasets/_area_cache, so the
years already there cost nothing and a rerun costs nothing.

Writes datasets/county_cover_snapshots.json:
    {"groups": [...names...], "years": [...], "counties": {GEOID: [[acres x7] x9]}}
"""
import json
import time

import vvn_common as C

SNAPS = list(range(C.START_YEAR, C.END_YEAR + 1, 5))
GROUP_NAME = {i: g for g, i in C.GROUP_ID.items()}
# the order the figure reads them in
ORDER = ["Forest", "Agriculture", "Developed", "Wetlands", "Open water",
         "Shrub/grass", "Barren"]


def main():
    C.initialize_earth_engine()
    counties = C.counties_fc()
    geoids = [str(f["properties"]["GEOID"]).zfill(5)
              for f in counties.getInfo()["features"]]
    print(f"{len(geoids)} jurisdictions, {len(SNAPS)} snapshots", flush=True)

    # One validity mask for the whole pipeline: a recognized class in all
    # nine snapshots, the same rule the development series uses. This script
    # used to judge validity at the two ends only, which left the article
    # claiming one footprint while the code carried two.
    images = C.load_years(tuple(SNAPS))
    valid = C.snapshot_valid_mask(images)
    grid = C.grid_of(images[C.START_YEAR])

    out = {}
    for year in SNAPS:
        t0 = time.time()
        totals = C.acres_by_key(C.to_groups(images[year]), valid, counties,
                                geoids, f"groups_{year}", grid=grid)
        folder = C.CACHE / f"groups_{year}"
        for g in geoids:
            rec = json.loads((folder / f"{g}.json").read_text())
            by = {GROUP_NAME[int(e["key"])]: float(e["sum"]) / C.M2_PER_ACRE
                  for e in rec["groups"]}
            out.setdefault(g, []).append([round(by.get(n, 0.0), 1) for n in ORDER])
        print(f"  {year}  {time.time()-t0:5.1f}s", flush=True)

    path = C.DATA / "county_cover_snapshots.json"
    path.write_text(json.dumps({"groups": ORDER, "years": SNAPS,
                                "counties": out}, separators=(",", ":")))
    print(f"wrote {path.name}  ({path.stat().st_size // 1024} KB)")

    # what the figure will actually color, as a check on the result
    import collections
    for i, year in enumerate(SNAPS):
        c = collections.Counter(ORDER[max(range(7), key=lambda k: v[i][k])]
                                for v in out.values())
        print(f"  {year} dominant: " + ", ".join(f"{k} {n}" for k, n in c.most_common()))


if __name__ == "__main__":
    main()
