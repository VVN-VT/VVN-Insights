# Prompt — VVN Insights 01: Land Cover (current version)

The brief for *A Satellite View of Virginia: Where Developed Land Expanded and
What It Replaced, 1985–2025*, as it is published. It is a complete specification,
not a revision note.

Read §9 before writing any verification. Most of the real failures in this
project were tests that passed while the output was broken.

---

## 1. What to build

A data-journalism article on how Virginia's land cover changed between 1985 and
2025, for a general Virginia audience — "short read" register, not a technical
report. Two published pages from one source:

- `virginia_land_cover_1985_2025.html` — the article, self-contained, no
  network dependencies at run time.
- `virginia_land_cover_scroll.html` — a scrolling version with a pinned figure
  stage. **Derive it from the finished article**; do not write its prose twice, so the
  headings and the paragraph per figure cannot drift apart.

Each ships as one file: figures are `srcdoc` iframes, rasters are data URIs.
Six figures. The data and code are linked on GitHub from the article's last section.

**Insights tells the story; the dashboard lets readers explore it.** Anything
that answers *what happened in Virginia* belongs here. Anything that answers
*what happened where I live* — per-county series, rankings, comparisons,
downloadable tables — belongs in the dashboard
(<https://vvn-vt-land-cover-dashboard.share.connect.posit.cloud>), and this
page links to it rather than reproducing it.

## 2. Data

| | |
|---|---|
| Source | USGS Annual NLCD Collection 1.2 |
| Earth Engine asset | `projects/sat-io/open-datasets/USGS/ANNUAL_NLCD/LANDCOVER` |
| Years | 1985–2025 annual; nine five-year snapshots for heavier reductions |
| Resolution | 30 m (maps drawn at about 250 m) |
| Geography | 133 Virginia counties and independent cities, 2018 Census TIGER |
| Total mapped area | 27,375,151 acres — land carrying a recognized class in all nine snapshots |
| Relief | NASADEM, under the raster figures |

Group the 16 NLCD classes into seven: Forest (41,42,43), Agriculture (81,82),
Developed (21,22,23,24), Wetlands (90,95), Open water (11), Shrub/grass
(52,71), Barren (31).

**Reduce per county or independent city, not statewide.** A whole-state
`reduceRegion` at 30 m runs for tens of minutes and times out; per-county
parallelizes, and a failed batch costs only a batch. Cache every reduction to
disk keyed by year and place so reruns are free and the article rebuilds
offline.

### The one decision that changes every number

"New development" means **land first classified as developed in any year since
1985, counted from that year onward** — the annual cumulative basis. A location
counts once and stays counted, so the total only rises. Two other bases are
easy to compute by accident and give different totals: five-year cumulative
(844,668 acres) and endpoint comparison (1985 against 2025 only).

The annual cumulative total is about **848,000 acres** (848,490 in the
tables). Every figure and every sentence uses it. A figure quoting one basis
beside a caption quoting another is the single most likely error in this
piece.

Related trap: net change and gross conversion are different quantities. Forest
fell by about 1.42 million acres net and supplied about 398,100 acres to development.
Never subtract one from the other, and never describe the difference as
"the rest became shrub".

**Period labels.** A five-year period is named by the years in which land first
entered development: 1986–1990, 1991–1995, … 2021–2025 (the first interval opens
in 1986, because 1985 is the baseline). Use these labels in prose, figure names,
axis labels and alt text, and in the dashboard.

**Denominators.** Land-cover composition uses total mapped area (including water).
Shares of land (Northern Virginia's 3.3%, Figure 3's heights) use mapped land
excluding open water. Conversion rates use that cover's own 1985 area. Name the
denominator wherever a share appears; the dashboard uses the same two.

**The data CSV is complete and annual.** `virginia_land_cover_1985_2025_data.csv`
carries every year for every place (133 × 41 = 5,453 rows): new development and
its five origins, the four development types, all developed land, forest and
farmland. It is built by merging the three annual source tables on GEOID and
year; a blank cell stops the build. Figures may still draw five-year intervals,
but the export is never thinned to match them.

## 3. Title and framing

> **A Satellite View of Virginia: Where Developed Land Expanded and What It
> Replaced, 1985–2025**

No subtitle, and nothing above the title — no rubric line, no topic tags. The
title names the method, both halves of the finding and the span. Byline:
Yujuan Gao and Le Wang · Visualizing Virginia's Numbers (VVN) · Virginia Tech ·
publication date (filled from the system clock at build time).

The lede opens with places the reader knows — Loudoun County, the outskirts of
Richmond, the Shenandoah Valley — and three questions: how much has Virginia
changed since 1985, where has development spread most, and what happened to the
farmland and forest that were there. It then establishes that this is built
from satellite imagery, names the dataset, and says why an annual 30-meter
record answers what the Census of Agriculture cannot: the Census is taken every
five years and reports county totals, while the satellite record reports every
year and reports *where*. Hovering the dataset name gives a one-paragraph
description and links to the USGS page and the Earth Engine Community Catalog.

Three stat cards under the lede: **848K** acres of new development since 1985,
**2.8×** farmland conversion rate compared with forest, **51%** of new
development classified as developed open space.

A collapsed "Behind the Scenes" box follows: why we did this, how we measured
it, terminology, and the dashboard link.

## 4. The findings

Three numbered sections, each headed by a sentence stating the finding, not a
topic label, and each broken into numbered subsections. Seven subsections, six
figures:

| | Subsection | Figure |
|---|---|---|
| 1.1 | Forests still cover most of Virginia, but developed land has expanded | 1 |
| 1.2 | Landscape changes vary widely across Virginia's communities | 2 |
| 1.3 | New development has been concentrated in Northern Virginia | 3 |
| 2.1 | Forests and farmland account for more than 90% of new development | — |
| 2.2 | Farmland has been converted to development at nearly three times the rate of forest | 4 |
| 3.1 | The pace of new development has slowed since the early 2000s | 5 |
| 3.2 | Developed open space accounts for approximately half of Virginia's new development | 6 |

Every figure carries its own finding as a sentence in its rubric, so a figure
lifted out of the page still states what it shows. Sections 1, 2 and 3 each
end with an invitation into the dashboard worded for what that section was
about, and the article ends with one larger call to action.

1. **Virginia's landscape has changed significantly, with new development
   concentrated in Northern Virginia.** In 2025 forest covers about 51% of the
   mapped area, farmland 19%, developed land 11%. Forest 15,501,013 →
   14,083,521 acres (−1,417,492 net); farmland down about 268,000; developed
   2,254,822 → 3,054,326, up about 800,000. Nine Northern Virginia counties
   and independent cities hold **3.3%** of Virginia's land and account for
   **17.1%** of new development. Loudoun alone is 7.4%; Prince William and
   Fairfax add 9.4% between them.

2. **Development has replaced both forests and farmland, with farmland
   converted at a higher rate.** about 394,500 acres of 1985 farmland and 398,100
   acres of 1985 forest have been built on — within 1% of each other, and
   together over nine tenths of all new development. Against what each started
   with: **7.1%** of farmland against **2.6%** of forest, a ratio of about
   **2.8**. Locally the mix flips: Rockingham 86% farmland, Chesterfield 82%
   forest.

3. **The pace of development has stabilized, and developed open space accounts
   for about half of new development.** Peak 2001–2005 at ~141,000 acres per
   five-year interval; 2021–2025 at ~84,000, about **41% below** the peak; each
   interval since about 2010 adds 79,000–84,000. Composition in 2025:
   **51%** open space, **28%** low, **17%** medium, **4%** high. In 1990 open
   space was about 71%; it fell to around 50% by 2005 and has barely moved
   since.

Close with a short "What these changes mean for Virginia" section — four
bullets (farmland preservation, forest conservation, housing and
infrastructure, planning for future growth), no new numbers — then references,
"The data behind this article" (one sentence that ends with the link to the
article's code and data on GitHub: "Please find code and data here: Article code
and data (GitHub)") and the citation.

## 5. The six figures

| # | Figure rubric | What it is |
|---|---|---|
| 1 | Less forest and farmland, more developed land | 1985 and 2025 wiped against each other, with the seven covers as shares below |
| 2 | Virginia's changing landscape at county and local scales | Leaflet map, two tabs, over the five-year snapshots |
| 3 | Northern Virginia: 17% of new development on 3% of the land | Counties and independent cities extruded by share developed since 1985; animated, with a 2D view |
| 4 | 7.1% of farmland converted, against 2.6% of forest | The 1985 forest and farmland as a fixed surface, with conversion layered on by year, and two columns for the statewide rates |
| 5 | New development peaked in 2001–2005 and stabilized after 2010 | Acres first classified as developed per five-year interval |
| 6 | Developed open space is about half of new development, and the mix has been stable since 2010 | 100% stacked bar, four development types, 1990–2025 |

**Figure 2** has two tabs, **County View first and open by default**, then
**Local View**. County View names the largest land-cover type in each county or
independent city in that type's own color, with color intensity set by the
share it holds, from about a third to nearly all of it. Local View is the
classified raster; hovering anywhere reads out the 1985 class, the
selected-year class and the land-cover mix within about 5 km, and says the
frames are drawn at about 250 m. Carrying nine 40-megapixel frames would put
the page past 100 MB. The scroll wheel is disabled on every map — capturing it
traps the reader's scroll inside the figure — and zoom is limited to two steps
past the state view.

**Figure 3** tells the geography of new development. Column height is the
cumulative share of each county's or independent city's mapped area first
classified as developed after 1985; places below about 6.7% (101 of 133) are
drawn flat as an outline on the basemap, so the places where development has
been heaviest stay legible. Height is an analytical extrusion, not terrain or
building height, and the note says so.

**Figure 4** has to be rates, not acres. The paragraph before it says the map shows forest and farmland as they stood in 1985 and reveals where they have since given way to development; it never says the map shows each year's land cover. Forest and farmland gave up almost
exactly the same number of acres, so a chart of acres says "these are the
same"; divided by what each started with, they separate immediately. The
surface is the 1985 forest and farmland, held still; the slider moves only the
layer on top — forest-to-development in pale pink, farmland-to-development in
deep maroon, each pixel tinted in proportion to how much of it converted. Two
columns show the statewide rates and stand where their cover was most
concentrated in 1985 (forest in Russell County, farmland in Augusta County).
Say they are statewide rates, not acreage and not rates for the county they
stand on. The text says "column height represents the measured conversion
rate, not terrain and not buildings."

**Figure 5** is the increments, not the cumulative total. A rising total looks
like acceleration even as each interval adds less; the bars are differences of
the same annual series the tables use, so the chart cannot drift from them.

**Figure 6** is the only chart that has to separate four bands of one hue, so
it gets the widest ramp and lives on the light surface with the maps. Shares
are of the cumulative total in each year, not of the land entering development
in that period — say this wherever a share is shown.

**Figures share a timeline where they can.** Moving the year in one map moves
the others; only reader actions are broadcast, never the animation tick, and a
message is never sent back to the figure it came from.

### Encoding rules that matter

- **Scale to the distribution, not to the extreme.** Virginia's extremes are
  tiny independent cities — Manassas Park has developed 38.4% of its own land.
  Linear scaling against that leaves three quarters of the state flat. Use a
  square root where needed, say that you have, and say that order is preserved
  but magnitude is not proportional.
- **Absolute, not relative, geometry.** An effect sized relative to a polygon
  vanishes in small polygons — which is exactly where this data's signal lives.
  Extrusion height is in screen pixels.
- **One quantity per channel.** If height already carries the amount, color
  carries something else or nothing.
- **Where a figure has nothing to say about a place, show the land.** Below a
  threshold, fall back to that place's land cover held well back, rather than a
  gray "no data" category.
- **Never animate backwards through time.** Loop forward only: a ping-pong
  wipe makes development visibly disappear for half of every cycle.
- **Interpolated frames are not readings.** Where an animation moves between
  two measured snapshots, say that only the ends are measurements.
- **The animated state is opt-in.** Put the finished chart in the resting rule
  and add an `anim` class from script. A chart whose resting style is
  `scaleY(0)` renders *empty* if the animation ever fails to run.
- **No chart under the County View map in Figure 2.** The map carries the
  finding.

## 6. House style

**Palette.** Covers follow the Amazon "Factors of Impact" map: forest
`#2E7D5B`, farmland `#3E5FA3`, shrub/grass `#D9C23A`, wetland `#2FA89B`, water
`#3FBEDC`, bare `#D98FB4`. Development is `#B5527A` — *not* the Virginia Tech
maroon `#861F41`, which the chrome uses. At L\* 30 the maroon read as a dark
blot wherever development is dense and the eye went to it before anything else;
L\* 49 is free, because the palette's worst pair stays at wetland/water (17.2
CIEDE2000) and developed's nearest neighbor is bare ground at 18.1. Surface
`#FBFAF6`, plate `#F3F1EA`, ink `#222A24`, muted `#656B62`, hairline
`#DFDCD2`, brand maroon `#861F41` for rubrics, rules and hover boxes.

Figure 6's four development types are `#F7E2E9 #D6A7B6 #B36D85 #8E3357`
(closest pair 15.2, protan 13.7, deutan 12.1).

**Check every palette change numerically.** Compute CIEDE2000 across all pairs
under normal, protanopic and deuteranopic vision *before* adopting one, and
record the numbers in a comment. A palette that looks good and tests worse is
not an improvement.

**Typography.** The VVN site's own faces, GinesoCond and Acherus Grotesque,
embedded in the stylesheet as data URIs so the page renders in them wherever it
is opened.

**American spelling everywhere** — color, center, gray, meter, analyze.

**Plain words.** Say *new development*, not "newly developed land", where the
subject is acreage. Say *counties and independent cities*, not "jurisdictions";
*land-cover type*, not "category"; *development types*, not "classes" or
"categories"; *hard surfaces*, not "hard cover". "Development intensity"
appears only inside the technical definition. Prefer *changed* to "evolved",
*slowed* to "moderated", *relatively steady* to "notably stable".

**Figure structure, every time:**

1. One or two paragraphs before the figure saying what the finding is and what
   the reader can find in it. No label.
2. A single sentence of interaction instructions, set apart, only where there
   is something to press ("Play the animation to…", "Hover over a location
   to…", "switch to the 2D map").
3. The figure.
4. A note beneath: source line plus how it was measured. Short.

The dashboard invitation closes each of sections 1–3, not each figure.

**Terminology is plain on the face and technical on hover.** Open space is
"golf courses, parks and lawns"; low is "lower-density residential
neighborhoods"; medium is "more densely built neighborhoods and commercial
areas"; high is "commercial centers and large paved parking areas". The
impervious thresholds (under 20 / 20–49 / 50–79 / 80–100% of the ground
covered by hard surfaces) appear only in tooltips and in the Behind the Scenes
box.

## 7. A Note to Our Readers

A collapsible directly below the byline, holding four things:

1. What VVN is — a data science platform at Virginia Tech doing descriptive
   analysis and interactive visualization.
2. An invitation that asks for two kinds of feedback: errors and claims the
   data does not support, *and* better ways to draw it — a chart that would
   have made the point better, a comparison that should have been drawn, a
   color or scale doing the reader no favors. Then an invitation to work on the
   code together, and an explicit welcome to researchers, planners, farmers and
   anyone who knows a place better than a satellite does.
3. **An AI transparency statement.** State that the Earth Engine reductions,
   the figure code, the page build and the prose were written with AI
   assistance, and plainly that every number was computed from source data by
   code in the repository, not generated by a language model, and checked
   against the data before publication. Findings and framing are the authors'.
4. **A link to this prompt**, introduced as what it is: the brief itself, so a
   reader can see how the post was made and reuse it. The code link and the
   prompt link both point to the article's folder in the VVN Insights GitHub
   repository (`VVN-VT/VVN-Insights`, `Land_Cover/`).

## 8. Honesty rules

- Satellite classifications are estimates. Say where the surface changed, never
  why or who decided it.
- *Farmland* means land classified as pasture, hay or crops. A field
  reclassified as developed has not necessarily stopped being farmed.
- A patch's development type is the class it held at the last year it was
  observed as developed; *what it was before* means the 1985 baseline class,
  not the cover immediately preceding first development.
- Shares of development types are shares of the cumulative total in each year,
  not of the land entering development in that period.
- Forest loss is not necessarily permanent development: some of it is timber
  harvest and regrowth. Say so where forest decline is discussed.
- When two legitimate encodings conflict, state the trade with numbers and pick
  one.
- Verify every descriptive geographic claim against the data before writing it.
  "Rockingham is farmland-led" is checkable in one query; check it.

## 9. Build and verification

**Published repository** (`VVN-VT/VVN-Insights`, `Land_Cover/`): `datasets/` (the
reduced data), `prompts/` (this file) and `scripts/`, six scripts numbered in the
order the figures appear, each writing one self-contained HTML figure:

```
01_swipe_change    Figure 1        04_conversion_3d      Figure 4
02_maps            Figure 2        05_pace_chart         Figure 5
03_maps_3d         Figure 3        06_composition_chart  Figure 6
```

**Working project.** Two folders of numbered scripts, one step each, all paths
relative to the folder they live in. `generate/` only makes the maps and charts;
`format/` turns them into the article.

```
generate/
  00_download_nlcd    imagery, boundaries, audit
  01-04               annual series: source by year, cumulative, by class
  05_rasters, 06_dem, 08_annual_frames    map frames and relief
  07_county_cover_annual, 19_county_cover_snapshots    per-county series
  10_maps             Figure 2, the tabbed Leaflet map
  12_pace_chart       Figure 5
  16_maps_3d          Figure 3 (and two dashboard figures)
  17_swipe_change     Figure 1
  20_composition      Figure 6
  22_conversion_3d    Figure 4
format/
  09_embed_fonts      the site's typefaces as data URIs
  11_embed_maps       inline rasters as data URIs
  14_summary_table    the article's tables and its two CSVs (the data CSV is merged
                      from the three annual source tables: all 41 years, no blanks)
  15_build_pages      render the article with Quarto
  18_scrolly          derive the scrolling version from it
  23_verify_numbers   check the prose against the CSVs
```

Steps 10–22 read cached reductions, so the article rebuilds offline.

**The prose keeps its hand-written numbers; the build checks them.** Step 23
recomputes every statistic the article states and fails the build if a page no
longer says it. A claim is checked only as tightly as it is stated, and two
claims are anchored to their own sentence, because a coarse figure can
otherwise be satisfied by an unrelated sentence that happens to state it. When
you reword a sentence the check is anchored to, update the check.

**The recurring failure here was never bad code. It was tests that passed while
the output was broken.** Guard against each of these by name:

- **A string in a file does not mean it renders.** A legend entry referencing
  an undefined identifier throws at load and blanks an entire figure, while a
  grep for its text still passes if the text sits in dead code. Load every
  figure headless and assert nothing throws.
- **`node --check` catches syntax, not runtime.**
- **Headless virtual time does not advance CSS transitions or animations, and
  does not follow programmatic scrolls.** Test animation through
  `element.getAnimations()` and `.finish()`, test hover by injecting
  `transition:none` before forcing the state, and move the viewport by setting
  a negative margin rather than calling `scrollTo`.
- **Check the build is not stale.** A shell `&&` chain that short-circuits
  halfway leaves the page serving an older figure while the source looks
  correct. Assert on the *built* file, and rebuild everything before believing
  a result.
- **A list of files to copy is a claim.** If a figure is missing from it,
  the article still builds whenever an old copy sits in the output folder.
  Rebuild from a clean checkout to find this kind of bug.
- **An edit script that asserts must write nothing.** A partial apply that
  still builds is worse than a clean failure.
- **Pandoc renders two adjacent bracketed spans as siblings, not parents.**
  `[x]{.tip}[y]{.tipbox}` will not match a `.tip > .tipbox` rule; nest the
  brackets.
- **A `srcdoc` iframe resolves relative URLs against its parent**, so links
  inside a figure need the path from the article, not from the figure's own
  folder on disk.
- After any layout change, measure frame height against content height for
  every figure and assert the difference is zero.
- Re-run the spelling and plain-words sweep (§6) after any large prose edit,
  with a matcher that crosses line breaks — a line-based `sed` silently misses
  a phrase that wraps.
