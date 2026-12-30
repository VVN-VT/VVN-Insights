# Land-cover scripts

## What is here

Each topic is a numbered folder under `insights page/`, holding the published
article and everything needed to regenerate it. Nothing is shared across topics.
(Layout verified 2026-12-29.)

```
VVN Web/VVN Web/
  insights page/
    01_land cover/       the published article, and everything that makes it
      virginia_land_cover_1985_2025.html   the article (generated, ~5 MB)
      virginia_land_cover_scroll.html      the scrolling version (generated)
      virginia_land_cover_1985_2025_data.csv / _cover.csv
      datasets/          county outlines, annual cover series, _area_cache
      assets/            _checkpoints, frames, maps (+ maps/embedded), _lib,
                         fonts (copied from the site; the one non-derived folder)
                         -- all derived, regenerable by the scripts
      scripts/
        generate/        creates the maps and charts (00-25, vvn_common.py)
        format/          builds the page: fonts, embedding, tables, article, checks
      references/        prompts/ (the brief), memory/ (MEMORY_LOG.md),
                         reference/ (design package, prototypes, background)
      v1/                the first published version, frozen
    02_hurricane/        older Quarto/Python work, not yet restructured
  dashboard/01_land cover/   the Shiny dashboard (own README, own references/)
  _archive/              superseded pages, maps, frames, scripts, prototypes
  review/
  website demo/
```

Paths the scripts rely on, all relative to `scripts/`:

* `ROOT` is `scripts/../../assets` seen from either subfolder; `DATA` is `../../datasets`
* the published article goes to `01_land cover/` (two levels up from `format/`)
* `format/index.qmd` reaches the figures as `../../assets/maps/`
* `16_maps_3d.py` also writes two figures into
  `../../../../dashboard/01_land cover/www/figures/` (skipped if absent)
* `09_embed_fonts.py` reads the seven font cuts it needs from `assets/fonts/`,
  a local copy of the VVN site's fonts (no absolute paths remain)

Superseded work is under `../../../../_archive/01_landcover/`.

### The pipeline

Two folders, one numbering. **`generate/`** only makes the maps and charts;
**`format/`** turns them into the article. Every step is a plain `.py`, numbered
in run order. `generate/_retired/` holds `13` and `21`, kept so an old build can
be read.

**generate/**

| Step | Script | Writes | Earth Engine |
|---|---|---|---|
| 00 | `00_download_nlcd.py` | asset audit, county outlines, `run_manifest.json` | yes |
| 01 | `01_source_by_year.py` | `_checkpoints/source_by_year/` | yes |
| 02 | `02_cumulative.py` | `_checkpoints/cumulative/` | yes |
| 03 | `03_cumulative_annual.py` | `_checkpoints/cumulative_annual/` | yes |
| 04 | `04_cumdev_class_annual.py` | `_checkpoints/cumdev_class_annual/` | yes |
| 05 | `05_rasters.py` | `frames/m5_cover_<year>.png`, `m7_newdev_<year>.png`, `m7_hillshade.png` | yes |
| 06 | `06_dem.py` | `frames/m8_dem.png` (NASADEM) | yes |
| 07 | `07_county_cover_annual.py` | `datasets/county_cover_by_year.csv` | yes |
| 08 | `08_annual_frames.py` | `frames/annual/` | yes |
| 10 | `10_maps.py` | tabbed County/Local map | no |
| 12 | `12_pace_chart.py` | pace chart | no |
| 16 | `16_maps_3d.py` | extruded-county footprint (+ 2 dashboard figures) | no |
| 17 | `17_swipe_change.py` | 1985/2025 wipe | no |
| 19 | `19_county_cover_snapshots.py` | `datasets/county_cover_snapshots.json` | yes |
| 20 | `20_composition_chart.py` | intensity-mix chart | no |
| 22 | `22_conversion_3d.py` | conversion map and columns | no |
| 24 | `24_dev_animation.py` | `maps/12_v8_fig_dev_animation.html` | no |
| 25 | `25_newdev_map.py` | `maps/12_v8_fig_newdev_map.html` | no |

**format/**

| Step | Script | Writes | Earth Engine |
|---|---|---|---|
| 09 | `09_embed_fonts.py` | `fonts_vvn.scss` | no |
| 11 | `11_embed_maps.py` | `maps/embedded/` (rasters folded in) | no |
| 14 | `14_summary_table.py` | the article's tables and its two CSVs | no |
| 15 | `15_build_pages.py` | the published article | no |
| 18 | `18_scrolly.py` | the scrolling version | no |
| 23 | `23_verify_numbers.py` | nothing; checks prose against the CSVs | no |

Retired (`generate/_retired/`): `13_record_chart.py` and `21_conversion_chart.py`.
Nothing builds them.

Steps 10-25 read cached reductions and committed rasters, so the article
rebuilds offline. Run from `Land_Cover/` (in the VVN-Insights repo; `01_land cover/` in the source project):

```
cd Land_Cover
G=scripts/generate; F=scripts/format
python $G/10_maps.py && python $G/12_pace_chart.py && python $G/16_maps_3d.py \
  && python $G/17_swipe_change.py && python $G/20_composition_chart.py \
  && python $G/22_conversion_3d.py && python $G/24_dev_animation.py \
  && python $G/25_newdev_map.py \
  && python $F/11_embed_maps.py && python $F/14_summary_table.py \
  && python $F/15_build_pages.py && python $F/18_scrolly.py \
  && python $F/23_verify_numbers.py
```

### The numbers in the prose are checked, not generated

Step 23 recomputes every statistic the article states and fails the build if
the page no longer says it. The prose keeps its hand-written numbers -- a
sentence with a template expression in it stops being editable by anyone who
is not also a programmer -- but it can no longer drift away from the data
without the build noticing.

A claim is only checked as tightly as it is stated: "approximately 800,000
acres" is held to about +/-50,000, a figure quoted in thousands to +/-500.
Two claims are anchored to their own sentence, because a coarse rendering of
one number can otherwise be satisfied by a different, unrelated sentence that
happens to state the same figure.

### `index.qmd` lives with the format scripts

`scripts/format/index.qmd` is the article. The HTML under `insights page/` is generated
from it and is not editable by hand — it carries six figures and a stylesheet
folded in as one 5 MB file. Edit it, run step 15, and the published page is
replaced. Delete it and the article is frozen.

It sits with the scripts because it is a build input like any other, and
because the stylesheet has to be beside it for Quarto to resolve the theme.
Quarto renders in place, so a temporary qmd and a `<stem>_files/` directory
appear here during a build; step 15 removes both before it exits.

### Can this folder rebuild the maps on its own?

Yes, for steps 10-22. `01_landcover/` holds the datasets, the derived assets and
the scripts, and nothing else it needs; the only path that leaves the folder is
the one writing the finished article to `01_land cover/`. No
network, no Earth Engine.

Steps 00-06 and 19, no. The Annual NLCD rasters are never downloaded; those steps read
them from Earth Engine and write only the reductions and the rendered PNGs. So
the article rebuilds offline, but re-deriving the numbers needs a login.

## History (notebook era, v1-v6)

The v1-v6 notebooks, their maps, the v4 county maps, the v5 3D terrain maps and
the `90_build_pages` notebook are archived under `../../../_archive/01_landcover/`
and no longer part of any build. Their detail was removed from this README on
2026-12-29 because every path in it was stale; see the archive if needed.

## v7 tabbed maps

v7 keeps v6's two tabs, one shared slider and Okabe-Ito palette. What changed is
what the pixels mean, and what the figure gives the reader to do with them.

### The defect v7 fixes

v6's `m5_newdev_<year>.png` was **snapshot status**: rendered from
`developed_now AND NOT developed_1985`. A pixel that left the developed classes
dropped out of the frame. But the caption under it read "a pixel counts from the
first year it appears and keeps counting, so the area only grows", the stat line
above it came from the cumulative reduction, and the county tab beside it was
cumulative. Only the pixels were not. Counting the frames:

| Snapshot | v7 pixels (cumulative) | v6 pixels (snapshot) | v7 lost | v6 lost |
|---|---:|---:|---:|---:|
| 1990 | 43,067 | 37,955 | 0 | 0 |
| 1995 | 81,557 | 68,477 | 0 | 4,641 |
| 2000 | 114,687 | 93,188 | 0 | 6,337 |
| 2005 | 146,991 | 116,718 | 0 | 7,253 |
| 2010 | 176,154 | 138,423 | 0 | 7,744 |
| 2015 | 198,479 | 154,167 | 0 | 7,326 |
| 2020 | 218,912 | 168,007 | 0 | 8,145 |
| 2025 | 237,826 | 181,816 | 0 | 7,090 |

v6 shed four to eight thousand pixels at **every** step. v7 sheds none, which is
what "only grows" has to mean.

### One footprint

v6 carried three totals for the same quantity and quoted them interchangeably:

| Basis | 2025 total | What v6 used it for |
|---|---:|---|
| Endpoint, 1985 vs 2025 | 832,559 ac | the published 51/28/17/4 class split |
| Cumulative over nine snapshots | 844,668 ac | the maps' class mix |
| Cumulative over all 41 years | 848,490 ac | the headline, the 2.8x ratio, the county tabs |

So "51% of 848,000 acres" was a figure nothing had computed. v7 reduces the
class split on the annual mask (`10_v7_cumdev_class_annual.py`) and reads
nothing from the endpoint files. `13_v7_summary_table.py` refuses to print if
the class split and the source split disagree at any snapshot, because they are
two cuts of one footprint.

The accumulation is an `ImageCollection` reduction (`lastNonNull` over the
masked per-year class images) rather than a chain of `.where()` calls. Same
pixels — it reproduces `cumulative_annual`'s county totals exactly — but the
graph stays shallow enough that a 41-year mask reduces in minutes rather than
timing out, and the same expression serves both the reduction and the render.

### What was added, and where it came from

- **Relief.** `m7_hillshade.png`, NASADEM at z-factor 3, azimuth 315, altitude
  45, held at 18% in its own pane *under* the muted land cover so no class
  color is mixed with gray. Virginia's development follows the valleys, the
  fall line and the coastal flats; a flat plate hid the one variable that
  explains the pattern. After the Popovic land-cover maps, whose 3D renders are
  `phi = 87` — nearly straight down, so the relief is texture, not perspective.
- **Scale bar and north arrow**, inside the frame. The bar is measured along the
  map's own latitude and snapped to a round number of miles, recomputed on
  resize rather than hard-coded.
- **Swipe**, on Maps 1 and 2, after Esri's Land Cover Explorer: the year on the
  slider against 2025, with a draggable divider. The comparison layer is a
  second overlay revealed by `clip-path`, so dragging re-renders nothing.
- **Class isolation.** Clicking a legend swatch drops that class from the
  raster. Nearly free: the pixel tabs already repaint through a canvas lookup
  table, so a hidden class is written to alpha 0 in the pass that was happening
  anyway. The filter joins the cache key, resets on a tab change, and refuses to
  hide every class at once.

The explanatory legend stays **below** the frame. That was a deliberate v6
decision and v7 keeps it: these figures are 2.4:1 and their keys carry a
sentence, so an in-map legend covered the thing it described. Only the compact
swatch row moved inside.

### Still true in v7

- Map 3's county tab moves with the slider, on `04_v6_source_by_year.py`.
- Map 1's all-developed class mix is reduced at the snapshots only; its stat
  line carries the nearest one and says so.
- Maps 1 and 3's rasters still carry the older palette and are recolored in
  the browser, not re-rendered.

## v8 — the design package's visual identity

`../../VVN_v8_Design_Package/` asked for an editorial treatment rather than the
map-plate one v7 used. v8 keeps v7's machinery untouched — the cumulative
rasters, the annual footprint, the relief, the two tabs, the shared timeline,
the class filter — and changes how the figures look, plus one figure that is
genuinely new.

### Three errors the package caught

The guide's checklist found three things wrong in v7's prose. All three were
real, and the first had survived since v6:

| v7 said | The data says |
|---|---|
| "**Farmland and forest** … 398,000 and 394,000 acres" | Reversed. Forest is 398,153; farmland is 394,500 |
| "medium intensity **tripled** to 17%" | 8.0% → 17.0%, which is 2.1× |
| "land entering development recently is arriving at much the same mix" | A claim about the entering cohort; the series is the composition of the cumulative footprint |

The first is worth dwelling on, because v7's own verification passed it: the
check confirmed that 398,000 matched forest and 394,000 matched farmland, but
never read the order the sentence named them in. A number can be right and the
sentence carrying it still be wrong, and a checker that only compares numerals
cannot see the difference. The v8 check parses the sentence and asserts that
the first cover named is the one the first figure belongs to.

The third is a methodological point, not a typo. Shares of a cumulative
footprint can move either because new land arrives at a different mix or
because land already counted has intensified. This series cannot separate the
two, so v8 says so instead of implying the first.

### What changed visually

- **Warm white, not near-black.** `SURFACE/PLATE` move to `#FBFAF6`/`#F3F1EA`
  and the ink inverts. Every ramp was re-mixed for the light ground: the dark
  plate forced ramps to start at a mid tone, and on paper they can start at the
  paper, so a county with almost no development now looks like almost nothing.
- **The caption comes off the map.** v7 floated a dark box over Virginia
  carrying the rubric, year, stat and subtitle. In v8 those four move to a
  header row above the frame and a panel beside it, keeping their element ids
  so the figures' `draw()` needed no change at all.
- **The package palette**, including its five land-cover origins, with water
  and the pre-1985 tone added because the package does not name them.
- **The pace chart, new** (now `12_pace_chart.py`; Figure 5 in page order): originally `17_v8_pace_chart.py`. Everything else on the page is
  cumulative, which answers "how much" and hides "how fast" — a rising total
  looks like acceleration even as each interval adds less. The chart is the
  increments, built from differences of the same annual reduction, so it cannot
  drift from the table. It joins the shared timeline: clicking a bar moves all
  three maps, and a map's year lights the matching bar.

### Two things measured rather than guessed

- Map 2's muted 1985 base ran at 0.5 opacity against the dark plate. On warm
  white it dissolved into the paper and the development specks floated on
  nothing, so it is 0.88 here, and the open-space end of the ramp was darkened
  from `#EBC7D2` to `#E0A6BA` to clear the ground.
- The stat panel styled every `<b>` as a 27px block. Each figure's stat line is
  a sentence with one or two numbers in it, so that broke the sentence into
  fragments; the numbers are inline now.

### Still true, and still a limit

The article's structure, prose order, tables and endmatter are v7's. This is a
re-skin plus one figure, not a re-cut.

The package's own four-figure spine maps onto it loosely: its Figure 1 is the
development footprint, which here is Figure 3, and it has no equivalent of this
article's land-cover map. Adopting its structure outright would have meant
re-cutting the piece, which is not what was asked for.

## The 3D figures

Figure numbers below are by order of appearance in the article: 1 swipe,
2 tabbed county/local map, 3 extruded footprint, 4 new-development map,
5 pace chart, 6 composition chart.

`16_maps_3d.py` extrudes each jurisdiction into a prism (Figure 3). The
technique comes from `references/reference/prototypes/build_vvn_3d.py`: no
WebGL and no library, just a 2D canvas. Rotate each polygon, project it at
ground level and again at its height, fill the walls, then the cap, and sort the
whole scene back to front so nearer prisms paint over farther ones.

Two things differ from the prototype. It scraped its data back out of a
finished v8 report, which made the figure a derivative of the article rather
than of the data; `16_maps_3d.py` reads the same reductions every other figure
reads. And the height means something specific:

* **Article figure (3)** -- the share of a jurisdiction developed since 1985.
  Over 41 years it rises, which is the first finding.
* **Dashboard figures** (`fig5_intensity_3d.html`, `fig6_development_types.html`,
  written to `dashboard/01_land cover/www/figures/`) -- the same machinery with
  a reader-chosen mode: the acreage in one development class, or the origin of
  new development. Switching from open space to high intensity makes the second
  finding physical: the first is tall nearly everywhere, the last in about six
  places.

Height is an analytical extrusion, not terrain and not building height. The
figures say so in their source note, because a 3D map invites exactly that
misreading.
