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
├── datasets/            the reduced data (below)
├── prompts/             the brief the article was generated from (current version)
└── scripts/generate/    the code that draws the figures, and the Earth Engine steps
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

[`prompts/land cover.md`](prompts/land%20cover.md) is the complete specification for the
published article: data and the one counting rule that fixes every number, the
three findings, the six figures and their encoding rules, house style, honesty
rules, and the build checks. Following it from an empty folder should reproduce the
article. It describes the current version only.

## The figures

Six scripts, one per figure. Each writes a self-contained HTML file to
`assets/maps/`.

| Fig. | Shows | Script | Output |
|---|---|---|---|
| 1 | Land cover in 1985 and 2025, wiped against each other | `17_swipe_change.py` | `09_v8_fig1_swipe.html` |
| 2 | County view and local view of land cover over time | `10_maps.py` | `01_v8_map1_land_cover_2d.html` |
| 3 | Cumulative development by county, extruded in 3D | `16_maps_3d.py` | `06_v8_fig2_3d_footprint.html` |
| 4 | Forest and farmland converted to development | `22_conversion_3d.py` | `11_v8_fig_conversion_3d.html` |
| 5 | Pace of new development, per five-year interval | `12_pace_chart.py` | `04_v8_fig2_pace.html` |
| 6 | Mix of development types (open space to high intensity) | `20_composition_chart.py` | `05_v8_fig5_composition.html` |

`16_maps_3d.py` also writes two dashboard figures when a `dashboard/` folder sits
beside this repo, and skips them otherwise.

## Running it

The figure scripts read rendered rasters and cached reductions from `assets/`
(`frames/`, `_checkpoints/`, `_lib/`). **That folder is not stored in this
repo**, so build it first with the Earth Engine steps, then draw the figures.

### 1. Build the inputs (Earth Engine)

Needs the `ee` package, `earthengine authenticate`, and your own Google Cloud
project in place of `EE_PROJECT` in `scripts/generate/vvn_common.py`.

| Step | Script | Writes |
|---|---|---|
| 00 | `00_download_nlcd.py` | asset audit, county outlines, run manifest |
| 01 | `01_source_by_year.py` | `_checkpoints/source_by_year/` |
| 02 | `02_cumulative.py` | `_checkpoints/cumulative/` |
| 03 | `03_cumulative_annual.py` | `_checkpoints/cumulative_annual/` and the cumulative development CSV |
| 04 | `04_cumdev_class_annual.py` | `_checkpoints/cumdev_class_annual/` and the development-type CSV |
| 05 | `05_rasters.py` | cover, new-development and hillshade frames |
| 06 | `06_dem.py` | NASADEM elevation frame |
| 07 | `07_county_cover_annual.py` | `county_cover_by_year.csv` |
| 08 | `08_annual_frames.py` | `frames/annual/` |
| 19 | `19_county_cover_snapshots.py` | `county_cover_snapshots.json` |

`10_maps.py` also reads Leaflet from `assets/_lib/` (`leaflet.js`, `leaflet.css`);
download it from leafletjs.com.

### 2. Draw the figures (offline)

Python 3 with `numpy`, `pandas` and `Pillow`. From this folder:

```bash
for s in 10_maps 12_pace_chart 16_maps_3d 17_swipe_change \
         20_composition_chart 22_conversion_3d; do
  python scripts/generate/$s.py
done
```

Open any file in `assets/maps/` in a browser.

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
