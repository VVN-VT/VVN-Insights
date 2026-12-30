# Virginia land cover, 1985-2025 (VVN Insights)

The code, data and finished pages behind *A Satellite View of Virginia: Where
Developed Land Expanded and What It Replaced, 1985-2025*. Data: 2025 Annual NLCD
Collection 1.2 (USGS), reduced in Google Earth Engine.

```
virginia_land_cover_1985_2025.html   the article (self-contained, ~5 MB)
virginia_land_cover_scroll.html      the scrolling version
virginia_land_cover_1985_2025_*.csv  the two downloadable tables
datasets/    county outlines, annual and snapshot cover series, intensity series
assets/      frames/ (rasters), _checkpoints/ (cached reductions), _lib/
scripts/
  generate/  makes the maps and charts (00-08 and 19 need Earth Engine)
  format/    turns them into the article: fonts, embedding, tables, build, checks
references/prompts/   the brief the article links to
```

Rebuild everything offline (no Earth Engine, no network; needs Python with the
packages the scripts import, and Quarto) from this folder:

```
G=scripts/generate; F=scripts/format
python $G/10_maps.py && python $G/12_pace_chart.py && python $G/16_maps_3d.py \
  && python $G/17_swipe_change.py && python $G/20_composition_chart.py \
  && python $G/22_conversion_3d.py && python $G/24_dev_animation.py \
  && python $G/25_newdev_map.py \
  && python $F/11_embed_maps.py && python $F/14_summary_table.py \
  && python $F/15_build_pages.py && python $F/18_scrolly.py \
  && python $F/23_verify_numbers.py
```

`assets/maps/` is created by the generate step and is not stored. The licensed
typefaces (Gineso, Acherus Grotesque) are not stored either: `format/fonts_vvn.scss`
already carries the subset the article uses, so the rebuild above does not need
them; only `format/09_embed_fonts.py` does, and it reads `assets/fonts/`. Details,
history and the design notes are in `scripts/README.md`.
