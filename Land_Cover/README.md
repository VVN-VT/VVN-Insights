# Land_Cover

Land-cover change in Virginia, 1985-2025, from the USGS **Annual NLCD
(Collection 1.2)**, reduced to Virginia's 133 counties and independent cities in
Google Earth Engine. This folder holds the reduced data and the scripts that draw
the article's six figures.

## Contents

```
datasets/    county outlines, the annual and snapshot cover series, the
             development-intensity series, and the NLCD asset audit
assets/
  _checkpoints/   cached Earth Engine reductions (one JSON per year)
  frames/         rendered 30 m rasters: cover and new development, hillshade, DEM
  _lib/           Leaflet, read by the map scripts
scripts/generate/   the figure scripts (below) and vvn_common.py
```

## The figures

| Script | Figure | Output (`assets/maps/`) |
|---|---|---|
| `10_maps.py` | Figure 2: county and local land-cover map | `01_v8_map1_land_cover_2d.html` |
| `12_pace_chart.py` | Figure 5: pace of new development | `04_v8_fig2_pace.html` |
| `16_maps_3d.py` | Figure 3: extruded county footprint (also writes two dashboard figures if `../dashboard/` exists, otherwise skips them) | `06_v8_fig2_3d_footprint.html` |
| `17_swipe_change.py` | Figure 1: 1985/2025 wipe | `09_v8_fig1_swipe.html` |
| `20_composition_chart.py` | Figure 6: mix of development types | `05_v8_fig5_composition.html` |
| `22_conversion_3d.py` | Figure 4: forest and farmland converted to development | `11_v8_fig_conversion_3d.html` |

`assets/maps/` is created on first run and is not stored.

## Regenerate the figures

No Earth Engine and no network needed. Python 3 with `numpy`, `pandas`,
`Pillow` and `shapely`. From this folder:

```bash
for s in 10_maps 12_pace_chart 16_maps_3d 17_swipe_change \
         20_composition_chart 22_conversion_3d; do
  python scripts/generate/$s.py
done
```

Each run reproduces the stored figures byte for byte.

## Re-deriving the data (Earth Engine)

Steps 00-08 and 19 read the Annual NLCD rasters from Earth Engine and write
`datasets/`, `assets/_checkpoints/` and `assets/frames/`. They need the `ee`
package, a login (`earthengine authenticate`), and your own Cloud project in
place of `EE_PROJECT` in `scripts/generate/vvn_common.py`.

| Step | Script | Writes |
|---|---|---|
| 00 | `00_download_nlcd.py` | asset audit, county outlines, run manifest |
| 01 | `01_source_by_year.py` | `_checkpoints/source_by_year/` |
| 02 | `02_cumulative.py` | `_checkpoints/cumulative/` |
| 03 | `03_cumulative_annual.py` | `_checkpoints/cumulative_annual/`, cumulative development CSV |
| 04 | `04_cumdev_class_annual.py` | `_checkpoints/cumdev_class_annual/`, intensity CSV |
| 05 | `05_rasters.py` | cover, new-development and hillshade frames |
| 06 | `06_dem.py` | NASADEM elevation frame |
| 07 | `07_county_cover_annual.py` | `datasets/county_cover_by_year.csv` |
| 08 | `08_annual_frames.py` | `frames/annual/` |
| 19 | `19_county_cover_snapshots.py` | `datasets/county_cover_snapshots.json` |

## Notes

- Every figure rests on one footprint of 27,375,151 acres: land with a recognized
  class in all nine five-year snapshots.
- Column height in the 3D figures is an analytical extrusion, not terrain or
  building height.
- Data source: Homer et al. (USGS Annual NLCD, Collection 1.2), accessed through
  the Google Earth Engine Community Catalog.
