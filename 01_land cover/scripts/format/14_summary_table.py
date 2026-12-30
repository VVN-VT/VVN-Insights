"""The v7 summary table and the downloadable CSV, on one definition throughout.

v6's table and prose mixed three footprints for the same quantity:

  832,559 ac  endpoint, 1985 against 2025      -> the 51/28/17/4 class split
  844,668 ac  cumulative over nine snapshots   -> the maps' class mix
  848,490 ac  cumulative over all 41 years     -> the headline and county tabs

So "51% of 848,000 acres" was a sentence no reduction had computed. Everything
here reads the ANNUAL cumulative reductions and nothing else:

  _checkpoints/cumulative_annual/      total and 1985-source split, per county
  _checkpoints/cumdev_class_annual/    the same land by its latest class
  _checkpoints/cumulative/<y>/alldev   all developed land, a snapshot measure
                                       that the stepping does not affect

Prints the article's two tables and refreshes the CSV beside both renders.
"""
import csv, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
CUM = ROOT / "_checkpoints" / "cumulative"
ANN = ROOT / "_checkpoints" / "cumulative_annual"
CLS = ROOT / "_checkpoints" / "cumdev_class_annual"
PAGE = ROOT.parent                       # the published folder
YEARS = list(range(1985, 2026, 5))
SRC = ["forest", "farmland", "shrub_grass", "wetland", "other"]
KLASS = ["open_space", "low", "medium", "high"]

missing = [y for y in YEARS if not (CLS / f"{y}.json").exists()]
if missing:
    sys.exit(f"cumdev_class_annual is incomplete: missing {missing}. "
             f"Run 10_v7_cumdev_class_annual.py first.")

ann = {y: json.loads((ANN / f"{y}.json").read_text())["cum_src"] for y in YEARS}
cls = {y: json.loads((CLS / f"{y}.json").read_text()) for y in YEARS}
alld = {y: json.loads((CUM / f"{y}.json").read_text())["alldev"] for y in YEARS}
# Forest and farmland totals per year. nlcd_class_areas.json holds only the two
# endpoints; the annual series is the county file, summed. The two agree at 1985
# to 258 acres out of 15.5M, which is two footprints rounding, not a discrepancy.
cover = {}
with (ROOT.parent / "datasets" / "county_cover_by_year.csv").open() as fh:
    for r in csv.DictReader(fh):
        y = int(r["year"])
        c = cover.setdefault(y, {"Forest": 0.0, "Agriculture": 0.0})
        c["Forest"] += float(r["forest"] or 0)
        c["Agriculture"] += float(r["ag"] or 0)

# The check that matters: the class split and the source split are two cuts of
# one footprint, so their county totals have to be the same number.
for y in YEARS:
    a = sum(sum(v) for v in ann[y].values())
    c = sum(sum(v) for v in cls[y].values())
    if abs(a - c) > max(2.0, a * 1e-5):
        sys.exit(f"{y}: source split totals {a:,.0f} ac but class split {c:,.0f} ac")
print("source split and class split agree at every snapshot.\n")


def k(n):
    return f"{round(n/1000)*1000:,.0f}"


print("## The whole record, snapshot by snapshot\n")
print("| Year | Forest | Farmland | Developed | New development since 1985 "
      "| From forest | From farmland |")
print("|---|---:|---:|---:|---:|---:|---:|")
for y in YEARS:
    tot = sum(sum(v) for v in ann[y].values())
    forest = sum(v[0] for v in ann[y].values())
    farm = sum(v[1] for v in ann[y].values())
    dev = sum(sum(v) for v in alld[y].values())
    fcov = cover.get(y, {}).get("Forest")
    acov = cover.get(y, {}).get("Agriculture")
    fc = f"{fcov/1e6:.2f}M" if fcov else ""
    ac = f"{acov/1e6:.2f}M" if acov else ""
    if y == YEARS[0]:
        print(f"| {y} | {fc} | {ac} | {dev/1e6:.2f}M | — | — | — |")
    else:
        print(f"| {y} | {fc} | {ac} | {dev/1e6:.2f}M | {k(tot)} | {k(forest)} | {k(farm)} |")

print("\n## Development intensity, on the same footprint\n")
print("| Year | New development | Open space | Low | Medium | High |")
print("|---|---:|---:|---:|---:|---:|")
for y in YEARS[1:]:
    c = [sum(v[i] for v in cls[y].values()) for i in range(4)]
    t = sum(c) or 1
    print(f"| {y} | {k(t)} | {100*c[0]/t:.0f}% | {100*c[1]/t:.0f}% | "
          f"{100*c[2]/t:.0f}% | {100*c[3]/t:.0f}% |")

c25 = [sum(v[i] for v in cls[2025].values()) for i in range(4)]
t25 = sum(c25)
print(f"\n2025 split on {t25:,.0f} acres: "
      + ", ".join(f"{n} {100*v/t25:.1f}%" for n, v in zip(KLASS, c25)))

# ---- the CSVs the article offers for download -----------------------------
# Two files, because the record has two shapes. Forest and farmland are
# reduced every year; the other five covers only at the nine snapshots, so
# putting all seven in the annual table would have left five columns empty
# for four years out of five. Between them they carry every number any
# figure on the page draws -- the figures additionally need the classified
# rasters, which are pictures of this same data and which the scripts
# regenerate from the Earth Engine asset named in the references.
cov_annual = {}          # (geoid, year) -> (forest ac, farmland ac)
with (ROOT.parent / "datasets" / "county_cover_by_year.csv").open() as fh:
    for r in csv.DictReader(fh):
        cov_annual[(str(r["GEOID"]).zfill(5), int(r["year"]))] = (
            float(r["forest"] or 0), float(r["ag"] or 0))

snaps = json.loads((ROOT.parent / "datasets" / "county_cover_snapshots.json").read_text())
SNAPG, SNAPY = snaps["groups"], snaps["years"]
# Two denominators, named apart, because the article uses both and they are
# two million acres different. TOTAL is all seven covers; LAND is that with
# open water removed, which is what Figure 3's heights and the 3.34% and
# 3.3% figures in the prose are taken against. One column called "land" was
# carrying the first while the figures used the second.
_WATER = snaps["groups"].index("Open water")
total_mapped = {g: sum(v[0]) for g, v in snaps["counties"].items()}
land = {g: sum(v[0]) - v[0][_WATER] for g, v in snaps["counties"].items()}

out = PAGE / "virginia_land_cover_1985_2025_data.csv"
names = {str(f["properties"]["GEOID"]).zfill(5): f["properties"]["NAMELSAD"]
         for f in json.loads((ROOT.parent / "datasets" / "county_outlines.json").read_text())["features"]}
all_years = sorted(int(p.stem) for p in ANN.glob("*.json"))
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["geoid", "county", "year",
                "total_mapped_acres", "mapped_land_excluding_open_water_acres",
                "new_development_acres"]
               + [f"from_{s}_acres" for s in SRC]
               + [f"class_{c}_acres" for c in KLASS]
               + ["all_developed_acres", "forest_acres", "farmland_acres"])
    for y in all_years:
        a = json.loads((ANN / f"{y}.json").read_text())["cum_src"]
        # the class split is reduced at the snapshots; a year between them
        # leaves those columns empty rather than guessing at them
        cl = cls.get(y)
        snap = alld.get(y, {})
        for g in sorted(a):
            s = a[g]
            row = ([g, names.get(g, ""), y,
                    round(total_mapped[g]) if g in total_mapped else "",
                    round(land[g]) if g in land else "",
                    round(sum(s))]
                   + [round(x) for x in s])
            row += [round(x) for x in cl[g]] if cl and g in cl else [""] * 4
            row += [round(sum(snap[g]))] if g in snap else [""]
            cv = cov_annual.get((g, y))
            row += [round(cv[0]), round(cv[1])] if cv else ["", ""]
            w.writerow(row)
print(f"\nwrote {out.name} ({sum(1 for _ in out.open())-1} rows), "
      f"written beside the published article", file=sys.stderr)

# ---- the second file: all seven covers, at the nine snapshots -------------
out2 = PAGE / "virginia_land_cover_1985_2025_cover.csv"
with out2.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["geoid", "county", "year"]
               + [f"{g.lower().replace('/', '_').replace(' ', '_')}_acres"
                  for g in SNAPG])
    for g in sorted(snaps["counties"]):
        for i, y in enumerate(SNAPY):
            w.writerow([g, names.get(g, ""), y]
                       + [round(v) for v in snaps["counties"][g][i]])
print(f"wrote {out2.name} ({sum(1 for _ in out2.open())-1} rows)", file=sys.stderr)
