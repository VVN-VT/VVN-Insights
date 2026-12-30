# Land Cover: Virginia, 1985–2025

Data and figure code for the VVN Insights article **"A Satellite View of
Virginia: Where Developed Land Expanded and What It Replaced, 1985–2025."**

The data are the USGS **Annual NLCD (Collection 1.2)** land-cover series, reduced
in Google Earth Engine to Virginia's **133 counties and independent cities**. The
scripts turn those reductions into the article's six interactive figures.

| | |
|---|---|
| **Period** | 1985–2025, annual (nine five-year snapshots for the maps) |
| **Area** | Virginia, 27,375,151 acres of mapped land |
| **Units** | 133 counties and independent cities, 2018 Census boundaries |
| **Source** | Annual NLCD, Collection 1.2 (USGS), via the Earth Engine Community Catalog |

## What is in this folder

```
Land_Cover/
├── datasets/    the reduced data (below)
├── prompts/     the brief the article was generated from (current version)
└── scripts/     six scripts, one per figure, numbered in the article's order
```

### `datasets/`

| File | What it holds |
|---|---|
| `county_outlines.json` | Simplified outlines of the 133 jurisdictions |
| `county_cover_by_year.csv` | Forest and farmland acres per jurisdiction, every year (`GEOID, year, ag, forest`) |
| `county_cover_annual.csv` | Acres in each of seven land-cover groups per jurisdiction, every year |
| `county_cover_snapshots.json` | Cover by group per jurisdiction for the nine five-year snapshots |
| `county_cumulative_development_annual.csv` | Cumulative new development per jurisdiction, by year, split by the cover it replaced (forest, farmland, shrub/grass, wetland, other) |
| `county_development_intensity_annual.csv` | Cumulative development by type: open space, low, medium, high (`GEOID, year, open_space_acres, low_acres, medium_acres, high_acres`) |
| `nlcd_class_areas.json` | Statewide acres per land-cover group, 1985 and 2025 |
| `nlcd_asset_audit.json`, `run_manifest.json` | Which Earth Engine assets were read, and a record of the run |

`GEOID` is the five-digit FIPS code (`51…`).

### `prompts/`

[`prompts/Land_Cover_Insights_Plan.md`](prompts/Land_Cover_Insights_Plan.md) is the complete specification for the
published article: data and the one counting rule that fixes every number, the
three findings, the six figures and their encoding rules, house style, honesty
rules, and the build checks. Following it from an empty folder should reproduce the
article. It describes the current version only.

## The figures

Six scripts, numbered in the order the figures appear in the article. Each writes
a self-contained HTML file to `assets/maps/`.

| Script | Fig. | Shows | Output |
|---|---|---|---|
| `01_swipe_change.py` | 1 | Land cover in 1985 and 2025, wiped against each other | `09_v8_fig1_swipe.html` |
| `02_maps.py` | 2 | County view and local view of land cover over time | `01_v8_map1_land_cover_2d.html` |
| `03_maps_3d.py` | 3 | Cumulative development by county, extruded in 3D | `06_v8_fig2_3d_footprint.html` |
| `04_conversion_3d.py` | 4 | Forest and farmland converted to development | `11_v8_fig_conversion_3d.html` |
| `05_pace_chart.py` | 5 | Pace of new development, per five-year interval | `04_v8_fig2_pace.html` |
| `06_composition_chart.py` | 6 | Mix of development types (open space to high intensity) | `05_v8_fig5_composition.html` |

`03_maps_3d.py` also writes two dashboard figures when a `dashboard/` folder sits
beside this repo, and skips them otherwise.

## Running it

Python 3 with `numpy`, `pandas` and `Pillow`. The scripts read rendered rasters and
cached reductions from `assets/` (`frames/`, `_checkpoints/`, `_lib/`), which this
repo does **not** carry, together with `datasets/`. Place `assets/` beside
`datasets/`, then from this folder:

```bash
for s in scripts/0*.py; do python "$s"; done
```

Open any file in `assets/maps/` in a browser. The Earth Engine steps that produce
`datasets/` and `assets/`, and the page-building scripts, are not part of this repo.

The prompt in `prompts/` describes the full build with the project's original step
numbers. They map to these scripts as 17 → 01, 10 → 02, 16 → 03, 22 → 04, 12 → 05
and 20 → 06.

## Reading the figures

- Every figure rests on one footprint: land with a recognized class in all nine
  five-year snapshots. Land not developed in 1985 is counted once, in the first
  year it is classified as developed.
- Column height in the 3D figures is an analytical extrusion. It is not terrain or
  building height.
- Rasters are drawn at about 250 m for display; the underlying classification
  is 30 m.

## Citation

Gao, Y., & Wang, L. (2026). *A Satellite View of Virginia: Where Developed Land
Expanded and What It Replaced, 1985–2025.* Visualizing Virginia's Numbers,
Virginia Tech.

Land-cover data: Homer, C., et al. Annual NLCD, Collection 1.2. U.S. Geological
Survey.
