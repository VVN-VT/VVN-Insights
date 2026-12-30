"""Every number the prose states, recomputed from the CSVs and looked for.

The article's statistics are typed into index.qmd by hand. That is the right
call for readability -- prose with a template expression every third sentence
stops being editable by anyone who is not also a programmer -- but it leaves
one failure the pipeline could not see: a reduction is rerun, a figure moves,
and the sentence beside it keeps the old number. Nobody notices, because
nothing was broken; the page still builds and still looks right.

It has already happened once here. The validity mask was unified, the mapped
footprint moved from 27,375,145 to 27,375,151 acres, and three files went on
quoting the old value until someone went looking.

So this does not generate the prose. It reads the two published CSVs, works
out what each claim SHOULD say, and fails if the built page does not say it.
Drift stops being silent; it stops the build.

Run after 15_build_pages.py. Exits non-zero on the first page that disagrees.
"""
import csv
import collections
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
PAGE = HERE.parent.parent
DATA_CSV = PAGE / "virginia_land_cover_1985_2025_data.csv"
COVER_CSV = PAGE / "virginia_land_cover_1985_2025_cover.csv"
PAGES = ["virginia_land_cover_1985_2025.html", "virginia_land_cover_scroll.html"]

# The nine jurisdictions the article calls Northern Virginia.
NOVA = {"51013", "51059", "51107", "51153", "51510",
        "51600", "51610", "51683", "51685"}


def num(row, key):
    v = row.get(key, "")
    return float(v) if v not in ("", None) else 0.0


def facts():
    D = list(csv.DictReader(DATA_CSV.open()))
    C = list(csv.DictReader(COVER_CSV.open()))
    y25 = [r for r in D if r["year"] == "2025"]
    y85 = [r for r in D if r["year"] == "1985"]
    c25 = [r for r in C if r["year"] == "2025"]
    cols = [k for k in C[0] if k.endswith("_acres")]

    f = {}
    f["dev"] = sum(num(r, "new_development_acres") for r in y25)
    f["from_forest"] = sum(num(r, "from_forest_acres") for r in y25)
    f["from_farm"] = sum(num(r, "from_farmland_acres") for r in y25)
    f["forest85"] = sum(num(r, "forest_acres") for r in y85)
    f["farm85"] = sum(num(r, "farmland_acres") for r in y85)
    f["forest25"] = sum(num(r, "forest_acres") for r in y25)
    f["farm25"] = sum(num(r, "farmland_acres") for r in y25)
    f["alldev85"] = sum(num(r, "all_developed_acres") for r in y85)
    f["alldev25"] = sum(num(r, "all_developed_acres") for r in y25)
    f["land"] = sum(num(r, "mapped_land_excluding_open_water_acres") for r in y25)
    f["nova_land"] = sum(num(r, "mapped_land_excluding_open_water_acres")
                         for r in y25 if r["geoid"] in NOVA)
    f["nova_dev"] = sum(num(r, "new_development_acres")
                        for r in y25 if r["geoid"] in NOVA)
    f["cls"] = [sum(num(r, f"class_{k}_acres") for r in y25)
                for k in ("open_space", "low", "medium", "high")]
    cum = collections.defaultdict(float)
    for r in D:
        cum[int(r["year"])] += num(r, "new_development_acres")
    f["pace"] = {(a, a + 5): cum[a + 5] - cum[a] for a in range(1985, 2025, 5)}
    # The mapped footprint comes from the statewide reduction, not from
    # adding up 133 rows that have each been rounded to the acre: that sum
    # lands 5 acres light and would have had the prose chase an artifact of
    # the CSV's own precision.
    areas = json.loads((PAGE / "datasets" / "nlcd_class_areas.json").read_text())
    f["mapped"] = sum(areas["1985"].values())
    tot25 = sum(sum(num(r, k) for r in c25) for k in cols)
    f["share25"] = {k: 100 * sum(num(r, k) for r in c25) / tot25 for k in cols}
    return f


def checks(f):
    """(what it is, the exact string the page must contain)."""
    cls_pc = [100 * v / sum(f["cls"]) for v in f["cls"]]
    peak = max(f["pace"], key=f["pace"].get)
    last = f["pace"][(2020, 2025)]
    since10 = [f["pace"][(a, a + 5)] for a in (2010, 2015, 2020)]
    rate_for = 100 * f["from_forest"] / f["forest85"]
    rate_farm = 100 * f["from_farm"] / f["farm85"]
    # "approximately 394,000" and "approximately 395,000" are both honest
    # renderings of 394,539, and which one a writer picked is not drift. So
    # a claim is a SET of acceptable strings -- rounded and truncated at the
    # quoted precision -- and anything outside that set is a real mismatch,
    # because it is more than the rounding step away from the data.
    def k(n):
        """Every honest rendering of n, rounded or truncated, 1k to 100k.

        A claim can only be checked as tightly as it is stated. "Approximately
        800,000 acres" is a true account of 799,487 and would still be true at
        780,000, so this check holds that sentence to about +/-50,000 and no
        better -- the looseness is in the prose, not here. The sentences that
        quote thousands are held to +/-500. Where that matters, state the
        number more precisely and this tightens automatically.
        """
        out = set()
        for step in (1_000, 10_000, 100_000):
            out.add(f"{round(n / step) * step:,.0f}")
            out.add(f"{int(n // step) * step:,.0f}")
        return out

    def m(n):
        return {f"{n / 1e6:.1f} million", f"{int(n / 1e5) / 10:.1f} million"}

    def pc(v, d=1):
        lo = f"%.{d}f" % (int(v * 10 ** d) / 10 ** d)
        return {f"%.{d}f" % v, lo}
    def join(parts, tail=""):
        return {p + tail for p in parts}

    return [
        # Anchored to its own sentence. Unanchored, the coarse rendering of
        # 848,490 is "800,000 acres" -- which the net-increase sentence two
        # paragraphs up legitimately says about a different quantity, so a
        # wrong headline figure could be satisfied by an unrelated true one.
        # A claim has to be found where it is actually made.
        ("new development",
         join(k(f["dev"]), " acres of land were first classified as developed")),
        ("forest lost since 1985",
         join(m(f["forest85"] - f["forest25"]), " acres of forest")),
        ("farmland lost since 1985",
         join(k(f["farm85"] - f["farm25"]), " acres of farmland")),
        ("developed gained since 1985",
         {"net increase of approximately " + a + " acres"
          for a in k(f["alldev25"] - f["alldev85"])}),
        ("from forest", join(k(f["from_forest"]), " acres")),
        ("from farmland", join(k(f["from_farm"]), " acres")),
        ("1985 forest base", join(m(f["forest85"]), " acres of forest")),
        ("1985 farmland base", join(m(f["farm85"]), " acres of farmland")),
        ("share of 1985 forest converted", join(pc(rate_for), "%")),
        ("share of 1985 farmland converted", join(pc(rate_farm), "%")),
        ("NoVa share of development",
         join(pc(100 * f["nova_dev"] / f["dev"]), "%")),
        ("NoVa share of land",
         join(pc(100 * f["nova_land"] / f["land"]), "% of Virginia's land area")),
        ("peak five-year period", join(k(f["pace"][peak]), " acres")),
        ("most recent five-year period", join(k(last), " acres")),
        ("fall from the peak",
         join(pc(100 * (1 - last / f["pace"][peak]), 0), "% below")),
        ("the stable range since 2010",
         {a + " to " + b + " acres" for a in k(min(since10)) for b in k(max(since10))}),
        ("open space share", join(pc(cls_pc[0], 0), "%")),
        ("low intensity share", join(pc(cls_pc[1], 0), "%")),
        ("medium intensity share", join(pc(cls_pc[2], 0), "%")),
        ("2025 forest share", join(pc(f["share25"]["forest_acres"], 0), "%")),
        ("2025 farmland share", join(pc(f["share25"]["agriculture_acres"], 0), "%")),
        ("2025 developed share", join(pc(f["share25"]["developed_acres"], 0), "%")),
        ("mapped footprint", {f"{round(f['mapped']):,}"}),
    ]

def main():
    for p in (DATA_CSV, COVER_CSV):
        if not p.exists():
            sys.exit(f"missing {p.name}; run 14_summary_table.py first")
    f = facts()
    todo = checks(f)
    bad = 0
    for name in PAGES:
        page = PAGE / name
        if not page.exists():
            sys.exit(f"missing {name}; run 15_build_pages.py first")
        # the prose only -- figure payloads carry their own numbers and are
        # not what this is checking
        html = re.sub(r"<iframe.*?</iframe>", "", page.read_text(), flags=re.S)
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
        # the page is typeset -- curly quotes, en dashes, non-breaking spaces
        for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'),
                     ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"),
                     ("\u00a0", " ")):
            text = text.replace(a, b)
        missing = [(w, opts) for w, opts in todo
                   if not any(o in text for o in opts)]
        print(f"{name}: {len(todo) - len(missing)}/{len(todo)} claims found")
        for w, opts in missing:
            print(f"    MISSING  {w}: the data says {' or '.join(sorted(opts))}")
            bad += 1
    if bad:
        sys.exit(f"\n{bad} claim(s) in the prose no longer match the CSVs. "
                 f"Either the prose is stale or the reduction changed; fix "
                 f"whichever is wrong and rebuild.")
    print("\nevery stated number matches the published CSVs")


if __name__ == "__main__":
    main()
