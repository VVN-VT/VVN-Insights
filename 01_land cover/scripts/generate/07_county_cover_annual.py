"""Per-county land-cover composition for every year, 1985 to 2025.

Writes datasets/county_cover_by_year.csv, which six scripts read and which
nothing in this pipeline used to produce. It arrived from an archived
notebook and then sat untouched while everything around it was recomputed:
by the time the validity mask was unified it was the one dataset still on
the old two-endpoint mask and the unpinned grid, disagreeing with the
remasked snapshots by up to 268 acres of farmland. Small -- 0.005%, and no
published figure moves -- but the article claims every figure rests on one
footprint, and that claim was only true once this file was rebuilt too.

Same mask and same grid as every other reduction here: a recognized class in
all nine five-year snapshots, read on the NLCD's own Albers grid.

All seven groups are reduced, not just the two the CSV carries. The cost is
identical -- one grouped reducer returns every class present -- and the
per-county cache it leaves behind is then usable by anything that wants the
full split annually.
"""
import csv
import time

import vvn_common as C

YEARS = list(range(C.START_YEAR, C.END_YEAR + 1))
GROUP_NAME = {i: g for g, i in C.GROUP_ID.items()}


def main():
    C.initialize_earth_engine()
    counties = C.counties_fc()
    geoids = [str(f["properties"]["GEOID"]).zfill(5)
              for f in counties.getInfo()["features"]]
    print(f"{len(geoids)} jurisdictions, {len(YEARS)} years", flush=True)

    # The mask needs the nine snapshots; the per-year cover needs all 41.
    images = C.load_years(tuple(sorted(set(YEARS) | set(C.SNAPSHOT_YEARS))))
    valid = C.snapshot_valid_mask(images)
    grid = C.grid_of(images[C.START_YEAR])

    rows = []
    for year in YEARS:
        t0 = time.time()
        C.acres_by_key(C.to_groups(images[year]), valid, counties, geoids,
                       f"annual_{year}", grid=grid)
        folder = C.CACHE / f"annual_{year}"
        tot = {"Forest": 0.0, "Agriculture": 0.0}
        for g in geoids:
            import json
            rec = json.loads((folder / f"{g}.json").read_text())
            by = {GROUP_NAME[int(e["key"])]: float(e["sum"]) / C.M2_PER_ACRE
                  for e in (rec.get("groups") or [])}
            rows.append({"GEOID": g, "year": year,
                         "ag": round(by.get("Agriculture", 0.0), 1),
                         "forest": round(by.get("Forest", 0.0), 1)})
            tot["Forest"] += by.get("Forest", 0.0)
            tot["Agriculture"] += by.get("Agriculture", 0.0)
        print(f"  {year}: forest {tot['Forest']:>12,.0f}  "
              f"farmland {tot['Agriculture']:>11,.0f}  "
              f"({time.time() - t0:.0f}s)", flush=True)

    # The full seven-class split, every year. The snapshot file next to it
    # carries the same classes at nine dates only, which is what held the
    # dashboard's composition maps to five-year steps; the reductions behind
    # both are identical, so this costs nothing but the writing.
    full = C.DATA / "county_cover_annual.csv"
    ftmp = full.with_suffix(".tmp")
    import json as _json
    ORDER = ["Forest", "Agriculture", "Developed", "Wetlands", "Open water",
             "Shrub/grass", "Barren"]
    cols = [g.lower().replace("/", "_").replace(" ", "_") + "_acres" for g in ORDER]
    with ftmp.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["GEOID", "year"] + cols)
        for year in YEARS:
            folder = C.CACHE / f"annual_{year}"
            for g in geoids:
                rec = _json.loads((folder / f"{g}.json").read_text())
                by = {GROUP_NAME[int(e["key"])]: float(e["sum"]) / C.M2_PER_ACRE
                      for e in (rec.get("groups") or [])}
                w.writerow([g, year] + [round(by.get(n, 0.0), 1) for n in ORDER])
    ftmp.replace(full)
    print(f"wrote {full.name}  ({len(YEARS) * len(geoids):,} rows, 7 classes)",
          flush=True)

    out = C.DATA / "county_cover_by_year.csv"
    tmp = out.with_suffix(".tmp")
    with tmp.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["GEOID", "year", "ag", "forest"])
        w.writeheader()
        w.writerows(rows)
    tmp.replace(out)
    print(f"\nwrote {out.name}  ({len(rows):,} rows)", flush=True)


if __name__ == "__main__":
    main()
