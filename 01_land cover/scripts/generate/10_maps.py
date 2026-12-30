"""v8 -- the v7 figures on the VVN_v8_Design_Package visual identity.

The machinery is v7's and is not re-litigated here: the cumulative rasters, the
annual footprint, the relief, the two tabs, the shared timeline, the class
filter. What changes is how the figure looks and how it introduces itself.

v7 drew dark plates, after the USDA LCMS sheets: near-black ground, saturated
classes, the caption in a box floating over the map. The design package asks
for the opposite -- an editorial page on warm white, the figure titled above
the map like a newspaper graphic, and the headline statistic set beside the map
rather than on top of it. So:

  * the plate is warm white (#FBFAF6) and the ink is dark
  * the caption box comes OUT of the map and becomes a header row: a figure
    rubric, a sentence-headline, a standfirst, and the year
  * the statistic moves to a panel on the right of the map, where it can be
    read without covering Virginia
  * the class colors move to the package palette

What is NOT changed: the article's structure, its prose, its tables, and the
order of its sections. This is a re-skin of the figures, not a re-cut of the
piece.
"""
_V7_NOTES = """v7 -- the three tabbed figures, rebuilt on one definition and given relief.

What changed from v6, and why each change was needed:

1. THE RASTERS ARE CUMULATIVE NOW. v6 drew m7_newdev_<year>, which is snapshot
   status: `developed_now AND NOT developed_1985`. A pixel that left the
   developed classes vanished from the map, while the caption under it promised
   "a pixel counts from the first year it appears and keeps counting" and the
   stat line above it read from the cumulative series. v7 draws m7_newdev_<year>
   from 11_v7_rasters.py, whose mask is the annual cumulative footprint and
   whose color is the class held at the last year the pixel was developed.
   Figure, key, stat line and county tab finally describe the same pixels.

2. ONE DENOMINATOR. v6 carried three totals for the same quantity -- 832,559
   (endpoint), 844,668 (five-year cumulative) and 848,490 (annual cumulative)
   -- and quoted the headline from the third while taking the class split from
   the first. Every number here comes from the annual cumulative reductions:
   08_v6_cumulative_annual.py and 10_v7_cumdev_class_annual.py.

3. RELIEF. A hillshade sits under the land cover at low opacity. Virginia's
   development follows the valleys, the fall line and the coastal flats, and a
   flat plate hides the one variable that explains the pattern. Kept subtle on
   purpose: the land cover is the subject, the relief is texture.

4. SCALE BAR AND NORTH ARROW, inside the frame, after the convention the
   printed land-cover plates use.

5. SWIPE, and CLASS ISOLATION. Both come from Esri's Land Cover Explorer: drag
   a divider to put any year against 2025, or click a legend swatch to drop
   every other class. The swatch filter is nearly free here, because the pixel
   tabs already repaint themselves through a canvas lookup table.

The legend stays BELOW the frame rather than docked inside it. That was a
deliberate v6 decision -- these figures are 2.4:1, and their keys carry a
sentence of explanation, so an in-map legend covered the thing it described.
The compact swatch row inside the frame is the part that moved in; the sentence
stayed out.

No Earth Engine here: rasters come from frames/, every county number from the
cached reductions, so this rebuilds offline.
"""
# No Earth Engine here: the rasters are read from frames/ and every county
# number from the cached reductions, so this rebuilds offline.
from pathlib import Path
import html as _html
import collections
import json, re
import pandas as pd

HERE = Path(__file__).resolve().parent   # the scripts folder
ROOT = HERE.parent.parent / "assets"            # beside the scripts
(ROOT / "maps").mkdir(parents=True, exist_ok=True)   # a fresh checkout has no assets/maps yet
MAPS, FRAMES, CACHE = ROOT/"maps", ROOT/"frames", ROOT/"_checkpoints"
DATA = ROOT.parent/"datasets"               # beside assets/
# The county tabs read year by year, so the slider carries all 41 years.
# The state-level rasters are rendered at the nine five-year snapshots only;
# SNAPS is what those frames are named by, and the page snaps to the nearest.
YEARS = list(range(1985, 2026))
SNAPS = list(range(1985, 2026, 5))
BOUNDS = [[36.35, -83.9], [39.55, -75.15]]
# What the rasters cover and what the VIEW should frame are not the same
# thing. BOUNDS is the frame the PNGs were cut to, so every imageOverlay and
# the pixel lookup have to keep using it. Fitting the view to it as well
# spent 6% of the height on empty ground south of the state and left the map
# floating in its box. VIEW is Virginia's own extent, from the county
# outlines, with a hair of padding.
VIEW = [[36.52, -83.72], [39.49, -75.13]]
M2_PER_ACRE = 4046.8564224
# ---- palette -------------------------------------------------------------
# Okabe-Ito, the published color-vision-safe set already used by Map 2's
# development classes, carried across all three figures. Light surfaces and a
# heavily muted base so the changing layer is what the eye lands on.
OI = {"orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73", "yellow": "#F0E442",
      "blue": "#0072B2", "vermillion": "#D55E00", "purple": "#CC79A7", "gray": "#9A9A9A"}
# The figures are dark plates, as the USDA LCMS land-cover sheets are: classes
# carry saturated color and the surround drops away. VT maroon is lifted to
# #C44569, which the dark ground needs to stay legible as an accent.
# The package's identity. Warm white, not white: on a screen a pure #FFF plate
# next to a photograph of farmland reads cold, and the figures sit in a page
# that is itself #FBFAF6.
SURFACE, INK, MUTED, RULE = "#FBFAF6", "#222A24", "#656B62", "#861F41"
PLATE, HAIR = "#F3F1EA", "#DFDCD2"

# The four development classes are ordered -- open space to high intensity is a
# scale of hard surface -- so they take a ramp rather than four unrelated hues.
# Intensity is a scale within one class, so it stays a ramp -- but a ramp in the
# developed hue, so Map 2's land is recognizably the same maroon as Maps 1 and 3.
# A sequential ramp running up to the brand maroon, as the package's Figure 3
# does. Light enough at the open-space end to read on warm white, which the
# dark-plate ramp was not.
DEV_LUT = {"#E69F00": "#C97E99",   # open space, mostly vegetation
           "#56B4E9": "#B55E7E",   # low
           "#009E73": "#9C3D5D",   # medium
           "#CC79A7": "#861F41"}   # high -- the brand maroon anchors the scale
DEV_KEY = [("#C97E99", "Developed, open space"), ("#B55E7E", "Developed, low intensity"),
           ("#9C3D5D", "Developed, medium intensity"), ("#861F41", "Developed, high intensity")]
# Map 1 and Map 3's rasters still carry the older palette, so their pixel-tab
# keys describe what is actually on screen. Recoloring needs Earth Engine.
# Map 1's pixel tab follows Map 2: the landscape drops to a pale base and the
# built-up land is picked out on top, in Map 2's leading class color.
#
# One limit. The four-class split (open space / low / medium / high) exists only
# for *newly* developed land, in m5_newdev. Map 1 shows **all** developed land,
# including what was already built in 1985, and no rendered raster carries that
# split -- so it is a single color until Earth Engine can render one. Keeping
# it one color is also what stops Map 1 from simply restating Map 2.
# One palette for the whole set: a class is the same color in every map, and
# developed land is always maroon. The rasters carry EE's baked colors, so each
# map maps those keys onto these.
# Straight from the design guide, with two additions it does not name: water,
# which the land-cover map needs, and pre85, the already-built land Map 3 holds
# back. Both are tuned to sit with the five it does name.
# The cover classes are drawn in the tones of an old printed atlas -- olive
# green, wheat, khaki, sage, a dusty slate blue -- so the map sits with the
# warm paper the page is already on. Developed stays maroon: it is the thing
# the article is about, and it is the one color that has to carry.
# Checked for separation the same way as before, as CIEDE2000 over all pairs:
# normal vision 16.0, protanopia 9.1, deuteranopia 9.5 -- better on all three
# than the palette this replaced (13.6 / 6.3 / 1.9).
# Developed is the Virginia Tech maroon, the same color the page uses for
# its figure numbers and headline figures. It was tried in Global Nature
# Watch's settlements purple (#A354A0) and came back: the purple separates
# from the olive and wheat a little more cleanly, but the maroon carries
# further against the paper -- 61.0 CIEDE2000 against the plate, where the
# purple was 46.4 -- and it is what this publication looks like.
# The cover classes follow the Amazon "Factors of Impact" map: saturated
# green forest, blue for agriculture, yellow, teal and cyan. That reference
# sits on black; these are the same hues held a little deeper so they still
# read on the warm paper this page uses. Measured the same way as before,
# CIEDE2000 over all pairs: normal 17.2, protanopia 8.9, deuteranopia 7.4,
# and the faintest class is 26.9 from the plate against the previous
# palette's 17.1 -- they carry further on this ground, not less far.
# Developed is drawn at #B5527A, not the Virginia Tech maroon #861F41 the
# chrome uses. At L* 30 the maroon read as a dark blot wherever development
# is dense, and the eye went to it on every map before anything else.
# Lightening to L* 49 is free: the palette's worst pair stays where it was,
# at wetland/water (17.2 CIEDE2000), and developed's own nearest neighbor is
# bare ground at 18.1. A step lighter and developed/bare becomes the worst
# pair, which is why it stops here.
CANON = {"developed": "#B5527A", "forest": "#2E7D5B", "farmland": "#3E5FA3",
         "shrub": "#D9C23A", "wetland": "#2FA89B", "water": "#3FBEDC",
         "bare": "#D98FB4", "pre85": "#C6A9B4"}

COVER_LUT = {"#8A6F5C": CANON["developed"],   # developed
             "#238443": CANON["forest"],     # forest
             "#E6C84F": CANON["farmland"],   # farmland
             "#B8AA78": CANON["shrub"],      # shrub and grass
             "#55A8A2": CANON["wetland"],    # wetland
             "#477BAC": CANON["water"],      # open water
             "#969696": CANON["bare"]}      # bare ground
COVER_KEY = [(CANON["developed"], "Developed land"), (CANON["forest"], "Forest"),
             (CANON["farmland"], "Farmland"), (CANON["shrub"], "Shrub and grass"),
             (CANON["wetland"], "Wetland"), (CANON["water"], "Open water"),
             (CANON["bare"], "Bare ground")]

# checked with the palette validator on the dark surface, all pairs:
# worst CVD separation 9.8 (protan), worst normal-vision 20.7
SRC_LUT = {"#238443": CANON["forest"],
           "#E6C84F": CANON["farmland"],
           "#B8AA78": CANON["shrub"],
           "#55A8A2": CANON["wetland"],
           "#BDBDBD": CANON["bare"]}     # "something else"
SRC_KEY = [(CANON["forest"], "Forest"), (CANON["farmland"], "Farmland"),
           (CANON["shrub"], "Shrub and grass"), (CANON["wetland"], "Wetland"),
           (CANON["bare"], "Something else")]

# Sequential ramps for the county tabs, one hue each, light to dark.
# Map 2's county ramp takes the maroon half of the v2 county map's palette
# (#EFD3D8 #E0A3AE #C7697C #A83250 #7A1533 are its exact steps, with three
# interpolated to reach eight). Only the maroon half: that palette is
# diverging, maroon for loss and green for gain, and "share of land
# developed" is never negative, so the green end would promise a gain that
# cannot occur. Maps 1 and 3 keep the county colors they had.
# On warm white the ramp CAN start at the paper, which the dark plate forbade:
# a county with almost no development should look like almost nothing, and the
# scale should climb from there to the brand maroon.
RAMP_DEV = ["#F6E4E9", "#EBC7D2", "#DDA8B9", "#CC869D",
            "#B86580", "#A84A68", "#963352", "#861F41"]
# Map 1's county tab is bivariate: forest lost on one axis, land developed on
# the other, nine cells from two ramps blended over a neutral dark base. The
# scheme follows Milan Janosov's bivariate climate maps -- a 2D legend rather
# than a single bar, so a county reads as a pair of values at once.
# Columns run left to right as forest lost -> forest kept, so gray is loss and
# green is land that held its forest. Rows run bottom to top as little built ->
# heavily built, so the maroon deepens with development.
# Map 3's county tab keeps the origin in the hue and takes it to maroon as the
# development takes the land: green for a county whose new development replaced
# forest, amber for one that replaced farmland, maroon for all developed. The two
# ramps end on the same maroon, so the deepest-converted counties read alike
# whatever they used to be.
# Map 3's state tab: the 1985 landscape as the base, muted, with everything
# developed since then painted the same maroon the county ramps end on.
PINK = CANON["developed"]
BASE85_LUT = {"#8A6F5C": CANON["pre85"],      # already developed in 1985
              "#238443": CANON["forest"],
              "#E6C84F": CANON["farmland"],
              "#B8AA78": CANON["shrub"],
              "#55A8A2": CANON["wetland"],
              "#477BAC": CANON["water"],
              "#969696": CANON["bare"]}
BASE85_KEY = [(CANON["forest"], "Forest in 1985"), (CANON["farmland"], "Farmland in 1985"),
              (CANON["shrub"], "Shrub and grass"), (CANON["wetland"], "Wetland"),
              (CANON["water"], "Open water"), (CANON["pre85"], "Already developed in 1985"),
              (PINK, "Developed since 1985")]
# Figure 3's base: the land cover of the year shown, held well back. Pale
# enough that the development ramp reads on top of it, saturated enough that a
# reader can still tell forest from farmland from water underneath -- which a
# flat gray wash could not.
# Washed 26% toward the paper. At 46% the base still read as a ghost -- a
# gray-green wash rather than land -- which is what it was being asked not
# to be.
#
# This is a straight trade and there is no setting that wins both ways: the
# less the base is washed, the better it reads as land cover, and the less
# the development painted on top of it separates from it. The way out was
# to move BOTH: a solid base at 26% (its own worst pair 6.7 -> 11.9) with a
# darker development ramp, which puts the worst development-against-base
# pair at 11.4 where the old pale ramp on this base would have been 2.2.
# The old ramp's palest step was the whole problem: it was a tint of the
# paper, so any base with color in it swallowed it.
SOFT_COVER_LUT = {"#8A6F5C": "#DACBD1",   # developed before, muted toward the ramp
                  "#238443": "#619B80",   # forest
                  "#E6C84F": "#6D85B5",   # farmland
                  "#B8AA78": "#E0CE68",   # shrub and grass
                  "#55A8A2": "#62BBB0",   # wetland
                  "#477BAC": "#6ECBE0",   # open water
                  "#969696": "#E0A8C2"}   # bare ground
SOFT_COVER_KEY = [("#619B80", "Forest"), ("#6D85B5", "Farmland"),
                  ("#62BBB0", "Wetland"), ("#6ECBE0", "Open water")]

# the four development classes all collapse to one maroon here
PINK_LUT = {c: PINK for c in ("#E69F00", "#56B4E9", "#009E73", "#CC79A7")}

# re-walked in Lab from the new cover colors to the maroon they end on
# anchored on the old cover colors, not CANON, for the same reason
# Green where development replaced forest, wheat where it replaced farmland,
# and both ramps running to #B5527A -- the development color the rest of the
# article uses, not the darker brand maroon. The hue says which cover a
# county gave up and the walk toward the development color says how much of
# it. The two converge at the top by design: a county that has lost nearly
# all of a cover is a developed county first, and a former-forest or
# former-farmland one second.
#
# Lightened with the rest of the palette. The old pair started at a dark
# olive and ended on #861F41, which on this light ground read as four shades
# of brown and made the map the heaviest thing on the page.
REPL_FOREST = ["#A8C6A4", "#B1A296", "#B57C88", "#B5527A"]
REPL_FARM   = ["#E8D39B", "#D9A991", "#C87E86", "#B5527A"]
REPL_BRK    = [3.7, 11.8, 43.1]      # the 33rd, 66th and 88th percentiles
# Re-mixed twice. First for the light ground, which the dark-base blend went
# muddy on. Then again because the bottom row was too pale to see: the breaks
# are fixed at 2025 terciles so the map genuinely fills in over the record, but
# that puts 78% of counties in the palest cell in 1991 against 14% in 2025 --
# so for the first half of the animation the map was very nearly blank paper.
# Every cell now carries a tone. The early years still read as "little has
# happened", which is true, but they read as a map rather than as nothing.
# The green corner is turned halfway toward the new olive so it sits with the
# cover palette. Only halfway: taken all the way to olive the greens drift
# into the neutral middle column and the worst pair in the grid falls from
# 11.1 to 8.9. At halfway it is still 11.1, unchanged.
BIV = ["#A7C3A5", "#B9B8A7", "#CBAC9B",      # little built:  kept / middling / lost
       "#709C6E", "#94867A", "#B4737B",      # some built
       "#3B603B", "#7A4A52", "#861F41"]      # heavily built
# Forest ramp, dark green for most lost down to the paper for least.
# The county choropleths keep the colors they had before the cover classes
# moved to the Amazon palette. These are a different encoding -- a share of
# a jurisdiction, not what is on the ground -- and they are read against
# their own legends, not against the pixel maps.
RAMP_FOR = ["#3D5225", "#455B2D", "#586F3D", "#6E8751", "#8AA070", "#ABBC96", "#CED8C1", "#EAEFE4"]


def leaflet_lib():
    """Leaflet 1.9.3, from _lib/ alongside the MapLibre build v5 uses.

    v6 lifted it out of 02_v2_map2_forest_farm_decline_by_county_light.html at
    build time, which quietly made a superseded v2 figure a build dependency of
    the current article: archiving the old maps broke the new one. It lives in
    _lib/ now, so v7 builds from its own copy.
    """
    lib = ROOT / "_lib"
    js, css = lib / "leaflet.js", lib / "leaflet.css"
    for f in (js, css):
        if not f.is_file():
            raise RuntimeError(f"{f} is missing; it is extracted from any v2-v6 "
                               f"map page by the snippet in the v7 notes.")
    return js.read_text(), css.read_text()


CSS = """
*{box-sizing:border-box}
/* Transparent, so the figure sits on whatever ground the page gives it.
   What is NOT transparent is each figure's own content: the land-cover
   base and the extruded blocks in Figures 3 and 6 are drawn solid onto
   the canvas and do not depend on this. */
html,body{width:100%%;margin:0;padding:0;background:transparent;color:#2E2E2E;overflow-x:hidden;
  font:15px/1.55 "Libre Franklin","Helvetica Neue",Helvetica,Arial,sans-serif}
/* The figure is deliberately narrower than the column: at full width the
   state is a thin band and the change is hard to see. */
/* centered in the article's column */
.fig{max-width:none;margin:0 auto}
/* only the map is narrowed and centered; tabs, timeline, key and source
   keep the full column width and their current positions. */
.bars{margin:0 0 9px}
.bars-head{display:flex;align-items:baseline;gap:10px;margin-bottom:7px}
.bars-head #barswho{font:700 12px/1 "Libre Franklin",sans-serif;color:%(rule)s;
  letter-spacing:.02em}
.bars-head button{font:600 10px/1 "Libre Franklin",sans-serif;padding:4px 8px;
  border:1px solid #D6D2CC;background:#fff;color:%(muted)s;cursor:pointer}
.bars-row{display:flex;flex-wrap:wrap;align-items:flex-start;gap:10px 18px;min-height:64px}
.dbars{display:grid;grid-template-columns:repeat(auto-fit,minmax(248px,1fr));
  gap:2px 22px;flex:1 1 420px}
.dbars.flat{opacity:.45}
.drow{display:flex;align-items:center;gap:7px;font-size:9.5px;color:#6B6B6B}
.drow .dn{flex:0 0 74px;text-align:right;line-height:1.2}
.drow .dtrack{display:flex;align-items:center;flex:0 0 auto}
.drow .dhalf{display:flex;width:74px;height:11px;align-items:center}
.drow .dhalf.l{justify-content:flex-end}
.drow .dax{width:1px;height:15px;background:#A9A49C;flex:none}
.drow .db{height:11px;display:block}
.drow .dv{flex:0 0 46px;font:700 11px/1 "Libre Franklin",sans-serif;color:#2E2E2E;
  font-variant-numeric:tabular-nums}
.drow .dv.neg{color:%(rule)s}
.bars-note{flex:1 1 180px;align-self:flex-end;font-size:9.5px;color:#8A8A8A;
  line-height:1.4;padding-bottom:2px}

/* The figure is a card on the page's warm ground, as the design package's
   preview builds it: the title inside the card, the map on a pale plate, the
   key under the map, the controls in a footer strip, and the source note last.
   The controls sit BELOW the map there, not above it, so the reader meets the
   picture before the machinery. */
.figcard{background:transparent;border:0;border-radius:0}
.fighead{display:flex;justify-content:space-between;align-items:flex-start;
  gap:15px;margin:0;padding:0 0 14px}
.figlead{flex:1;min-width:0}
/* the figure's name, beside its number: same line, but set as a name
   rather than as a label, so the rubric stays a rubric */
.figname{text-transform:none;letter-spacing:0;font-weight:600;color:%(ink)s}
.figname::before{content:"·";padding:0 9px;opacity:.5}
.figrub{font:800 17px/1.15 "Libre Franklin",sans-serif;letter-spacing:.045em;
  text-transform:uppercase;color:%(rule)s;margin-bottom:4px}
.figtitle{font:800 20px/1.2 "Libre Franklin",sans-serif;color:%(ink)s;margin:0;
  letter-spacing:-.025em}
.figsub{font-size:12px;color:%(muted)s;margin-top:4px;line-height:1.45}
.figyear{font:800 29px/1 "Libre Franklin",sans-serif;color:%(rule)s;
  font-variant-numeric:tabular-nums;letter-spacing:-.02em}
/* The headline number sits ABOVE Virginia, not beside her. A right-hand rail
   cost the map about 190px of width -- on a 2.4:1 figure in a text column that
   is most of the Eastern Shore -- and the stat is two short lines that the
   header had room for. */
.figstat{flex:0 0 auto;max-width:44%%;text-align:right;padding-top:2px}
.figstat .stat{font-size:12.5px;color:%(ink)s;line-height:1.55;margin-top:3px}
/* Inline, not display:block. Every figure's stat line is a sentence carrying
   one or two numbers ("848,000 acres, or 3.34 percent of Virginia's land"),
   and stacking each <b> broke the sentence into fragments. */
.figstat .stat b{font-weight:800;font-size:16px;color:%(rule)s;white-space:nowrap;
  font-variant-numeric:tabular-nums;letter-spacing:-.015em}
.figstat .sub{font-size:10.5px;color:%(muted)s;margin-top:5px;line-height:1.4}
.mapbox{width:100%%}
/* The intensity selector: four tiles across the top of the figure, each one a
   share, a texture and a label, and each one a switch over the class filter.
   Selected takes a tint and a bar along its foot. */
.tiles{display:flex;margin:0 0 2px;border-top:1px solid %(hair)s;
  border-bottom:1px solid %(hair)s}
.tile{flex:1 1 0;min-width:0;display:block;text-align:left;cursor:pointer;
  background:%(surface)s;border:0;border-bottom:3px solid transparent;
  border-right:1px solid %(hair)s;padding:13px 14px 11px;font:inherit;color:inherit;
  transition:background .14s}
.tile:last-child{border-right:0}
.tile:hover{background:#F6F0EE}
.tile.on{background:#F2EAE8;border-bottom-color:%(rule)s}
.tile:focus-visible{outline:2px solid %(rule)s;outline-offset:-2px}
.tiletop{display:flex;align-items:center;justify-content:space-between;gap:8px}
.tile .pct{font:400 30px/1 "Lora",Georgia,serif;color:%(rule)s;
  font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.tile .tex{width:34px;height:34px;flex:none}
.tile .tname{font:700 12px/1.2 "Libre Franklin",sans-serif;color:%(ink)s;margin-top:9px}
.tile .trange{font-size:11px;color:%(muted)s;margin-top:2px}
.tiles.hide{display:none}
@media(max-width:680px){
  .tiles{flex-wrap:wrap}
  .tile{flex:1 1 50%%;border-bottom:1px solid %(hair)s}
  .tile .pct{font-size:24px}
}
@media(max-width:680px){
  .fighead{flex-direction:column;gap:9px}
  .figstat{max-width:none;text-align:left}
  .figtitle{font-size:19px}
}
/* The frame spans the column; the legend and the note line up with its edges. */
.mapwrap{position:relative;width:100%%;margin:0}
.figctl{padding:13px 0 2px;border-top:0;background:transparent}
.figctl .tabs{margin-bottom:9px}
.figctl .timeline{margin:0}
.figctl .modes{margin:0 0 9px}
/* Everything that sits ON the map is positioned against this box, not against
   .mapwrap -- .mapwrap also holds the key, so a `bottom` offset measured from
   it put the scale bar on top of the legend. */
/* no line-height reset here: #map is a block and needs none, and setting it
   collapsed the caption's own lines on top of each other. */
.mapbox{position:relative;width:100%%}
#map{position:relative;width:80%%;margin:0 auto;aspect-ratio:2.29;height:auto;background:transparent;
  border:0}
.leaflet-container{background:transparent;outline:none;font-family:inherit;border:0}
.leaflet-control-container{display:none!important}
.leaflet-pane img{border:0;image-rendering:auto}
/* tabs: the two readings of one question */
.tabs{display:flex;gap:0;margin:0 0 7px;border-bottom:2px solid #E6E2DC}
.tabs.hidden{display:none}
.tabs button{font:600 11.5px/1 "Libre Franklin",sans-serif;padding:7px 12px;border:0;
  background:none;color:%(muted)s;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-2px}
.tabs button.on{color:%(rule)s;border-bottom-color:%(rule)s}
.tabs .note{margin-left:auto;align-self:center;font-size:11.5px;color:#8A8A8A;padding-bottom:6px}
/* Zoom, on the one view that has anything finer to show. Leaflet's own
   control is hidden by .leaflet-control-container above, so these are plain
   buttons calling the same methods. The wheel stays off: inside an article
   iframe, capturing the wheel stops the page scrolling past the figure. */
.zoomctl{position:absolute;left:9px;top:9px;z-index:500;display:none;
  flex-direction:column;gap:3px}
.zoomctl.on{display:flex}
.zoomctl button{width:27px;height:27px;border:1px solid %(hair)s;background:%(surface)s;
  color:%(ink)s;font:700 15px/1 "Libre Franklin",sans-serif;cursor:pointer;
  border-radius:2px;padding:0}
.zoomctl button:hover{background:#F2EAE8}
.zoomctl button[disabled]{opacity:.4;cursor:default}
.zoomctl .rst{font-size:9.5px;font-weight:700;letter-spacing:.04em;height:auto;
  padding:5px 0}
/* What is under the pointer, read off the raster itself. Fixed to a corner
   rather than following the cursor: at this scale a floating box covers the
   thing the reader is pointing at. */
.pixread{position:absolute;right:9px;top:9px;z-index:500;width:min(16rem,54%%);
  background:%(surface)s;border:1px solid %(hair)s;border-left:3px solid %(rule)s;
  box-shadow:0 6px 18px rgba(34,42,36,.13);padding:8px 10px;
  font:400 11.5px/1.5 "Libre Franklin",sans-serif;color:%(ink)s;
  opacity:0;visibility:hidden;transition:opacity .12s,visibility .12s;
  pointer-events:none}
.pixread.on{opacity:1;visibility:visible}
.pixread b{display:block;font-size:12px;margin-bottom:3px}
.pixread .r{display:flex;align-items:center;gap:6px;margin-top:2px}
.pixread i{width:10px;height:10px;border-radius:2px;flex:none;
  border:1px solid rgba(34,42,36,.12)}
.pixread .ch{margin-top:5px;padding-top:4px;border-top:1px solid %(hair)s;
  color:%(rule)s;font-weight:700}
.pixread .ch.same{color:%(muted)s;font-weight:400}
.pixread .pct{margin-left:auto;font-variant-numeric:tabular-nums;color:%(ink)s;font-weight:600}
.pixread .mix{margin-top:6px;padding-top:5px;border-top:1px solid %(hair)s;color:%(muted)s;font-size:10.5px}
.pixread .hintline{color:%(muted)s;font-size:10.5px;margin-top:4px}
@media(max-width:620px){ .pixread{position:static;width:auto;margin-top:7px;
  opacity:1;visibility:visible;box-shadow:none} }
.timeline{display:flex;gap:10px;align-items:center;margin:0 0 8px}
.timeline button{font:600 11px/1 "Libre Franklin",sans-serif;padding:6px 11px;
  border:1px solid #D6D2CC;background:#fff;color:%(muted)s;cursor:pointer}
.timeline button.on{background:%(rule)s;border-color:%(rule)s;color:#fff}
.timeline input{flex:1;accent-color:%(rule)s;min-width:110px;max-width:360px}
.timeline input:disabled{opacity:.35}
/* the floating caption box is gone: all four of its parts now live in
   .fighead -- the rubric and year, then the stat and its sub -- keeping their
   element ids, so the figures' own draw() never had to change */
/* Legend docked inside the map, bottom right, after the USDA LCMS viewer:
   the key belongs to the picture, not to the page under it. */
/* The legend sits under the map, as it does on the LCMS plates: full width,
   wrapping into rows, so it never covers the thing it describes. */
.key{display:flex;flex-wrap:wrap;gap:9px 14px;align-items:center;
  margin:0;padding:11px 0 2px;background:transparent;
  font-size:11px;line-height:1.4;color:%(muted)s}
.key > span{display:flex;align-items:center}
.key > span.ends{display:block}
.key.shut span:not(.lab){display:none}
.key i{display:inline-block;width:13px;height:13px;border-radius:2px;
  border:1px solid rgba(34,42,36,.10);margin-right:5px;vertical-align:-2px}
.key .ramp{display:flex;align-items:center;gap:0}
.key .ramp i{width:17px;height:9px;margin:0}
/* the sentence drops to its own full-width line under the swatches, where it
   reads as a note rather than as one more legend entry */
.key .ends{flex:0 0 100%%;margin:6px 0 0;color:%(muted)s;font-size:11px;
  line-height:1.5;max-width:62rem}
.key .ends2{margin:0 10px 0 5px;color:%(muted)s}
/* the 2D legend: a square of nine, with an axis label on each side */
.key > span.biv{display:grid;grid-template-columns:auto auto;grid-template-rows:auto auto;
  gap:4px 5px;align-items:center;justify-items:start}
.key .bivgrid{display:grid;grid-template-columns:repeat(3,21px);
  grid-template-rows:repeat(3,21px);gap:2px}
.key .bivgrid i{width:21px;height:21px;margin:0;border-radius:0;border:0}
.key .bivy{writing-mode:vertical-rl;transform:rotate(180deg);height:82px;
  justify-self:center;font-size:7.5px;letter-spacing:.02em;text-transform:uppercase;
  color:%(muted)s;line-height:1;white-space:nowrap}
.key .bivx{grid-column:2;font-size:7.5px;letter-spacing:.02em;text-transform:uppercase;
  color:%(muted)s;line-height:1;white-space:nowrap}
.key .lab{width:100%%;font-weight:700;letter-spacing:.1em;text-transform:uppercase;
  color:%(ink)s;font-size:9px;margin-bottom:5px;cursor:pointer}
.fade-ctl{position:absolute;right:4px;top:4px;z-index:500;display:flex;align-items:center;
  gap:5px;padding:2px 0;background:none;border:0;
  font-size:8.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:%(muted)s;
  text-shadow:0 0 3px %(surface)s,0 0 5px %(surface)s}
.fade-ctl input{opacity:.85}
.fade-ctl input{width:66px;accent-color:%(rule)s}
/* --- v7 furniture, all of it inside the frame ------------------------- */
/* A swatch that has been switched off keeps its place in the legend and loses
   its color, so the reader can see what is missing from the map. */
.key > span.sw{cursor:pointer;user-select:none}
.key > span.sw:hover{color:#000}
.key > span.sw.off{opacity:.42}
.key > span.sw.off i{background:transparent!important;
  box-shadow:inset 0 0 0 1px #B4AFA7}
/* The compact swatch row that used to sit here is gone. Rendered, it repeated
   the key's seven swatches about twenty pixels above the key itself -- the
   same legend twice, once over the map it was describing. The key below is
   the legend, and it is the click target for the class filter; only the scale
   bar and the north arrow stayed inside the frame. */
/* scale bar and north arrow, by the convention the printed plates use */
.scalebar{position:absolute;right:4px;bottom:4px;z-index:500;background:none;
  padding:0;pointer-events:none;font:700 8px/1 "Libre Franklin",sans-serif;
  letter-spacing:.07em;color:%(muted)s;text-transform:uppercase;
  text-shadow:0 0 3px %(surface)s,0 0 5px %(surface)s}
.scalebar .bar{height:2px;background:%(ink)s;margin-bottom:4px;
  box-shadow:0 0 0 1px rgba(251,250,246,.6)}
.northarrow{position:absolute;right:6px;top:34px;z-index:500;width:15px;height:23px;
  pointer-events:none}
/* the swipe divider: a hairline with a grab handle, after the Explorer's */
.swipe{position:absolute;top:0;bottom:0;width:2px;background:%(ink)s;z-index:520;
  cursor:col-resize;display:none;box-shadow:0 0 0 1px rgba(20,19,17,.45)}
.swipe.on{display:block}
.swipe .grab{position:absolute;top:50%%;left:50%%;transform:translate(-50%%,-50%%);
  width:26px;height:26px;border-radius:50%%;background:%(ink)s;
  box-shadow:0 1px 4px rgba(0,0,0,.4);display:flex;align-items:center;
  justify-content:center;font-size:10px;color:#141311;letter-spacing:-1px}
.swipe .yr{position:absolute;top:9px;transform:translateX(-50%%);left:50%%;
  background:rgba(251,250,246,.92);color:%(ink)s;font:700 9px/1 "Libre Franklin",sans-serif;
  padding:4px 6px;white-space:nowrap}
.modes{display:flex;gap:0;margin:0 0 7px}
.modes button{font:600 10.5px/1 "Libre Franklin",sans-serif;padding:6px 11px;
  border:1px solid #D6D2CC;background:#fff;color:%(muted)s;cursor:pointer;
  margin-right:-1px}
.modes button.on{background:%(rule)s;border-color:%(rule)s;color:#fff;position:relative}
.modes .note{margin-left:10px;align-self:center;font-size:10.5px;color:#8A8A8A}
.src{margin:10px 0 0;padding:10px 0 0;font-size:11px;color:%(muted)s;line-height:1.5;
  background:transparent;border-top:1px solid %(hair)s}
/* the note is a note: its emphasis should not shout over the figure */
.src b{font-weight:600;color:%(ink)s}
.fig>*:last-child{margin-bottom:0}
/* county names, drawn on the polygons themselves. No box: a white halo keeps
   them readable over both ends of every ramp. */
.ctylab{background:none;border:0;box-shadow:none;padding:0;white-space:nowrap;
  font:600 8.5px/1 "Libre Franklin",sans-serif;color:#1C211D;
  text-shadow:0 0 2px #FBFAF6,0 0 3px #FBFAF6,0 0 4px #FBFAF6;pointer-events:none}
.ctylab:before{display:none}
.tipbox{font:12.5px/1.45 "Libre Franklin",sans-serif}
.tipbox b{font-size:13px}
.leaflet-tooltip.tipbox{background:#FFFFFF;color:%(ink)s;border:1px solid %(hair)s;
  box-shadow:0 2px 8px rgba(34,42,36,.12)}
.leaflet-tooltip.tipbox:before{display:none}
""" % {"surface": SURFACE, "ink": INK, "muted": MUTED, "rule": RULE,
       "plate": PLATE, "hair": HAIR}

TAIL = """
<script>
(function(){
 // Measure the figure itself, not the document. scrollHeight rounds up to the
 // viewport and carries any trailing margin with it, which left a visible gap
 // between the map and the article's figure caption.
 function h(){var f=document.querySelector('.fig');
   if(!f) return Math.ceil(document.documentElement.scrollHeight);
   var r=f.getBoundingClientRect();
   return Math.ceil(r.bottom + (window.pageYOffset||0) + 2);}
 function post(){try{parent.postMessage({vvnMapHeight:h()},'*');}catch(e){}}
 if(document.readyState==='complete')post();
 window.addEventListener('load',post);
 [200,800,1600].forEach(function(t){setTimeout(post,t);});
 window.addEventListener('resize',post);
 // Watch the figure, not just the window. Switching tabs swaps the legend
 // for a longer one, which pushed the tabs and the timeline below the
 // bottom of the iframe -- the controls were still there, just outside the
 // frame the parent had sized on first paint.
 try{ if(typeof ResizeObserver==='function'){
  var _t=document.querySelector('.fig')||document.body;
  new ResizeObserver(post).observe(_t); } }catch(e){}
})();
</script>"""


def page(title, rubric, tabs_note, county_animates, data_js, logic_js, source, lib,
         county_tab="County level", modes=False, headline="", fignum=1, tiles="",
         cty_snaps=False, pix_tab="State level", first_tab="pix",
         hide_tabs=False):
    # An empty headline prints no element at all, rather than an empty h2 that
    # still takes its margin.
    headline_html = (f'<h2 class="figtitle">{headline}</h2>' if headline else "")
    js, css = lib
    dis = "" if county_animates else " data-static-county=\"1\""
    # Year-against-year comparison, after the Land Cover Explorer's step and
    # swipe modes. Only offered where a figure has two states worth holding
    # side by side; Map 1's landscape is the clearest case.
    extra = ('<button id="mGhost">Against 2025</button>' if modes == "ghost"
             else '<button id="mSwipe">Swipe against 2025</button>')
    # Which tab the figure opens on. The county reading comes first where the
    # county reading is the point of the figure.
    cty_on = "on" if first_tab == "cty" else ""
    pix_on = "on" if first_tab == "pix" else ""
    # The buttons stay in the DOM when a figure offers only one view -- the
    # shared script wires them unconditionally -- but the row is hidden.
    tabs_hide = " hidden" if hide_tabs else ""
    modes_html = ("""<div class="modes">
  <button id="mStep" class="on">Step</button>
  %s
  <span class="note" id="modenote">two readings of the same year</span>
</div>""" % extra if modes else "")
    return f"""<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_html.escape(title)}</title>
<style>{css}</style><style>{CSS}</style>
<script>{js}</script>
</head><body{dis}>
<div class="fig"><div class="figcard">
<noscript><p style="padding:14px;background:#FBEFF3;border-left:4px solid #861F41;font-size:13px">This figure needs JavaScript. The same numbers are in the article summary table and CSV.</p></noscript>
<div class="fighead">
  <div class="figlead">
    <div class="figrub">Figure {fignum}<span class="figname">{FIGNAMES[fignum]}</span></div>
    {headline_html}
    <div class="figsub" id="rub" hidden>{rubric}</div>
  </div>
  <div class="figstat">
    <div class="figyear" id="yearbox">{YEARS[0]}</div>
    <div class="stat" id="statbox"></div>
    <div class="sub" id="subbox"></div>
  </div>
</div>
{tiles}
<div class="mapwrap"><div class="mapbox"><div id="map"></div>
  <div class="swipe" id="swipe"><div class="grab">&#9664;&#9654;</div>
    <div class="yr" id="swipeyr"></div></div>
  <svg class="northarrow" viewBox="0 0 17 25" aria-label="North">
    <polygon points="8.5,0 13,13 8.5,10 4,13" fill="#222A24"/>
    <text x="8.5" y="23" font-size="8.5" font-weight="700" fill="#222A24"
          text-anchor="middle" font-family="Libre Franklin,sans-serif">N</text>
  </svg>
  <div class="scalebar" id="scalebar"><div class="bar"></div><span id="scaletxt"></span></div>
  <div class="fade-ctl"><label for="fade">Layer</label>
    <input id="fade" type="range" min="20" max="100" value="100" step="5"
           aria-label="Data layer opacity"></div>
  <div class="zoomctl" id="zoomctl">
    <button id="zin" type="button" aria-label="Zoom in">+</button>
    <button id="zout" type="button" aria-label="Zoom out">&minus;</button>
    <button id="zrst" class="rst" type="button" aria-label="Back to the whole state">ALL</button>
  </div>
  <div class="pixread" id="pixread" role="status" aria-live="polite"></div>
  </div>
  </div>
  <div class="key" id="key"></div>
</div>
<div class="figctl">
  <div class="tabs{tabs_hide}">
    <button id="tabCty" class="{cty_on}">{county_tab}</button>
    <button id="tabPix" class="{pix_on}">{pix_tab}</button>
    <span class="note">{tabs_note}</span>
  </div>
  {modes_html}
  <div class="timeline">
    <button id="play" class="on">Pause</button>
    <input id="slider" type="range" min="0" max="{len(YEARS)-1}" value="0" step="1" aria-label="Year">
    <span class="note" id="hint" style="font-size:11.5px;color:#8A8A8A">playing 1985&ndash;2025</span>
  </div>
</div>
</div></div>
<script>
const YEARS={json.dumps(YEARS)}, SNAPS={json.dumps(SNAPS)}, BOUNDS={json.dumps(BOUNDS)};
const VIEW={json.dumps(VIEW)};
{data_js}
{COMMON_JS}
{logic_js}
</script>
{TAIL}
</body></html>"""


COMMON_JS = r"""
const map=L.map('map',{zoomControl:false,attributionControl:false,scrollWheelZoom:false,
  dragging:false,doubleClickZoom:false,boxZoom:false,keyboard:false,touchZoom:false,
  zoomSnap:0.01});
map.createPane('base');   map.getPane('base').style.zIndex=350;
map.getPane('base').style.pointerEvents='none';
map.createPane('data');   map.getPane('data').style.zIndex=400;
map.getPane('data').style.pointerEvents='none';
map.createPane('cty');    map.getPane('cty').style.zIndex=450;
map.getPane('cty').style.cursor='pointer';
map.createPane('line');   map.getPane('line').style.zIndex=440;
map.getPane('line').style.pointerEvents='none';
// Relief goes ABOVE the land cover, not under it, and multiplies.
// Underneath it would be invisible: the land-cover rasters are opaque wherever
// they are classified, which is the whole state. Multiply darkens the shaded
// side of a slope and leaves flat ground alone -- white is the identity for
// multiply -- so the class colors keep their hue instead of being grayed, and
// the Tidewater stays clean while the Blue Ridge gains its ridging.
map.createPane('relief'); map.getPane('relief').style.zIndex=430;
map.getPane('relief').style.pointerEvents='none';
map.getPane('relief').style.mixBlendMode='multiply';
map.createPane('swipe');  map.getPane('swipe').style.zIndex=410;
map.getPane('swipe').style.pointerEvents='none';
// under the data pane: the year shown has to sit ON its own future
map.createPane('ghost');  map.getPane('ghost').style.zIndex=390;
map.getPane('ghost').style.pointerEvents='none';
function overlay(file,pane,opacity){
  return L.imageOverlay('../frames/'+file,BOUNDS,{pane:pane,opacity:opacity}).addTo(map);}

// The rasters carry their palette baked in by Earth Engine, but each is a
// classified image with at most seven exact colors and no antialiasing, so the
// palette can be swapped here instead of re-rendering. Results are cached, and
// anything unexpected falls back to the original file.
const _rc=new Map();
// HIDDEN holds the classes the reader has switched off from the legend. A
// color listed there is written to alpha 0 rather than remapped, so isolating
// a class costs the same canvas pass the palette swap already made. It joins
// the cache key: the same raster under a different filter is a different image.
let HIDDEN=new Set();
const _fkey=()=>HIDDEN.size?('|-'+[...HIDDEN].sort().join(',')):'';
function recolor(file, lut, cb){
  const key=file+'|'+LUTKEY+'|'+(lut&&lut[Object.keys(lut)[0]]||'')+_fkey();
  if(_rc.has(key)){cb(_rc.get(key));return;}
  const img=new Image();
  img.onerror=()=>cb('../frames/'+file);
  img.onload=()=>{
    try{
      const c=document.createElement('canvas');
      c.width=img.naturalWidth; c.height=img.naturalHeight;
      const g=c.getContext('2d',{willReadFrequently:true});
      g.drawImage(img,0,0);
      const d=g.getImageData(0,0,c.width,c.height), p=d.data;
      const m=new Map(), hide=new Set();
      for(const k in lut){
        const a=parseInt(k.slice(1),16), b=parseInt(lut[k].slice(1),16);
        m.set(a,[(b>>16)&255,(b>>8)&255,b&255]);
        if(HIDDEN.has(lut[k])) hide.add(a);
      }
      for(let i=0;i<p.length;i+=4){
        if(p[i+3]<10) continue;
        const s0=(p[i]<<16)|(p[i+1]<<8)|p[i+2];
        if(hide.has(s0)){p[i+3]=0;continue;}
        const t=m.get(s0);
        if(t){p[i]=t[0];p[i+1]=t[1];p[i+2]=t[2];}
      }
      g.putImageData(d,0,0);
      c.toBlob(b=>{const u=b?URL.createObjectURL(b):('../frames/'+file);
                   _rc.set(key,u); cb(u);},'image/png');
    }catch(e){cb('../frames/'+file);}
  };
  img.src='../frames/'+file;
}
function paint(layer, file, lut){
  if(!lut){ layer.setUrl('../frames/'+file); return; }
  const w={}; for(const k in lut) w[k]=wash(lut[k]);
  recolor(file, w, u=>layer.setUrl(u));
}

let tab=(typeof FIRSTTAB==='string'?FIRSTTAB:'pix'), k=0, timer=null;
// every figure registers the layers the opacity control governs
const _fade=[];
function fadeable(layer){ if(layer) _fade.push(layer); return layer; }
function applyFade(){
  const v=Number(byId('fade').value)/100;
  _fade.forEach(l=>{
    if(!l || !map.hasLayer(l)) return;
    if(l.setOpacity) l.setOpacity(v);
    else if(l.setStyle) l.setStyle({fillOpacity:v, opacity:v});
  });
}
const STEP=5;   // the state tab moves five years at a time
const byId=i=>document.getElementById(i);
const fmt=n=>Math.round(n).toLocaleString();
// headline figures round to the nearest thousand: the classification does not
// support six significant figures. Exact values stay in the article's table.
const approx=n=>(Math.round(n/1000)*1000).toLocaleString();

// Map 1's county tab is reduced at the nine five-year snapshots, so it steps
// on them. Stepping annually moved the slider four times out of five without
// moving the map, which reads as a broken control rather than as steady data.
// The other two figures carry annual county series and keep stepping yearly.
function snapped(){ return tab==='pix' || CTY_SNAPS; }
function setTab(t){
  tab=t;
  byId('tabPix').classList.toggle('on',t==='pix');
  byId('tabCty').classList.toggle('on',t==='cty');
  // the state tab lands on a snapshot; the county tab keeps the year it is on
  // Both views begin at the beginning. Switching tabs used to keep the year
  // the other tab had reached, so a reader who pressed County level four
  // seconds in started reading at 2000 with no sense of what 1985 looked
  // like. Now either tab opens on 1985 and plays forward from there.
  if(CTY_SNAPS){ k=0; } else if(t==='pix'){ k=snapIdx(k); }
  _fade.length=0;                   // the tab we leave takes its layers with it
  clearFilter();                    // a county choropleth has no classes to hide
  tilesSync();
  sl.step = (t==='pix'||CTY_SNAPS) ? STEP : 1;
  if(t!=='cty') sel=null;
  applyTab();                       // each figure supplies this
  draw();
  renderBars();
}
byId('tabPix').onclick=()=>setTab('pix');
byId('tabCty').onclick=()=>setTab('cty');

// ---------------------------------------------------------------- zoom ---
// Off everywhere by default: these maps are read at state scale and a figure
// that pans under the reader's thumb is worse than one that does not move.
// The land-cover figure is the exception -- 30-meter pixels carry detail the
// state view throws away -- and it turns this on for its local view only.
//
// The wheel stays disabled in every case. Capturing it would stop the article
// scrolling whenever the pointer crossed the figure.
const _zc=byId('zoomctl');
// How far in it is worth going. The frames the page carries are about 250 m
// to the rendered pixel, so there is no pixel-level detail waiting: two steps
// is enough to look at a region closely and stops before the cells themselves
// become the thing on screen. The ceiling is set from the figure's own base
// zoom rather than a constant, because the base depends on the frame width.
// inside=false, to match what fitBounds() actually lands on. With
// inside=true this read 7.33 where fitBounds gave 7.17, so the floor sat
// above the view the ALL button returns to and the minus button would
// have zoomed IN from it.
function baseZoom(){ return map.getBoundsZoom(VIEW); }
function maxZoom(){ return baseZoom()+2; }
function zoomUI(){
  const z=map.getZoom(), lo=baseZoom();
  byId('zout').disabled = z<=lo+0.05;
  byId('zin').disabled  = z>=maxZoom()-0.01;
  byId('zrst').disabled = z<=lo+0.05;
}
// animate:false everywhere. Leaflet's zoom animation finishes on a CSS
// transitionend, and when that does not arrive the map is left stranded
// part-way; stepping straight to the new view cannot stall.
function zoomTo(z, ll){
  z = Math.max(baseZoom(), Math.min(maxZoom(), z));
  if(ll) map.setView(ll, z, {animate:false}); else map.setZoom(z, {animate:false});
  zoomUI();
}
function setZoomable(on){
  if(!_zc) return;
  _zc.classList.toggle('on', !!on);
  if(on){ map.dragging.enable(); map.doubleClickZoom.enable();
          map.touchZoom.enable(); map.keyboard.enable();
          map.getContainer().style.cursor='grab'; zoomUI(); }
  else  { map.dragging.disable(); map.doubleClickZoom.disable();
          map.touchZoom.disable(); map.keyboard.disable();
          map.getContainer().style.cursor='';
          map.fitBounds(VIEW); }
}
if(_zc){
  byId('zin').onclick=()=>zoomTo(map.getZoom()+1);
  byId('zout').onclick=()=>zoomTo(map.getZoom()-1);
  byId('zrst').onclick=()=>{ map.fitBounds(VIEW,{animate:false}); zoomUI(); };
  map.on('zoomend moveend', zoomUI);
}

// ------------------------------------------------- reading the raster ---
// What is under the pointer, taken from the source PNG rather than from any
// vector: these figures have no vector land cover, only the classified frames
// Earth Engine rendered. Each frame is decoded once into an offscreen canvas
// and kept, so moving the pointer costs one array lookup.
// null while the frame is decoding, false if it will not load, otherwise the
// pixels. Callers that arrive mid-flight queue rather than being told "no":
// the first version answered them immediately with null and the readout stuck
// on "Reading the map" with nothing to wake it up.
const _samp=new Map(), _wait=new Map();
function sampler(file, cb){
  if(_samp.has(file)){
    const v=_samp.get(file);
    if(v===null){ _wait.get(file).push(cb); } else { cb(v); }
    return;
  }
  _samp.set(file, null); _wait.set(file, [cb]);
  const settle=v=>{ _samp.set(file, v);
                    const q=_wait.get(file)||[]; _wait.set(file, []);
                    q.forEach(f=>{ try{ f(v); }catch(e){} }); };
  const img=new Image();
  img.onerror=()=>settle(false);
  img.onload=()=>{
    try{
      const c=document.createElement('canvas');
      c.width=img.naturalWidth; c.height=img.naturalHeight;
      const g=c.getContext('2d',{willReadFrequently:true});
      g.drawImage(img,0,0);
      const d=g.getImageData(0,0,c.width,c.height);
      settle({w:c.width,h:c.height,p:d.data});
    }catch(e){ settle(false); }
  };
  img.src='../frames/'+file;
}
// Leaflet stretches an imageOverlay between its corners in PROJECTED space,
// so the pixel is found by projecting the point and the two corners at one
// zoom and taking the ratio. Interpolating in latitude instead is wrong by
// kilometers at this latitude, because Mercator y is not linear in latitude.
function framePx(s, ll){
  const z=map.getZoom();
  const nw=map.project(L.latLng(BOUNDS[1][0], BOUNDS[0][1]), z);
  const se=map.project(L.latLng(BOUNDS[0][0], BOUNDS[1][1]), z);
  const q=map.project(ll, z);
  const x=Math.floor((q.x-nw.x)/(se.x-nw.x)*s.w);
  const y=Math.floor((q.y-nw.y)/(se.y-nw.y)*s.h);
  return (x<0||y<0||x>=s.w||y>=s.h) ? null : [x,y];
}
// undefined = the frame is still decoding; null = outside, or nothing there,
// or the frame could not be read at all
function hexAt(file, ll){
  const s=_samp.get(file);
  if(s===false) return null;                  // will not load; stop asking
  if(!s){ sampler(file, ()=>{}); return undefined; }
  const xy=framePx(s, ll); if(!xy) return null;
  const i=(xy[1]*s.w + xy[0])*4;
  if(s.p[i+3]<10) return null;
  return '#'+[s.p[i],s.p[i+1],s.p[i+2]]
    .map(v=>v.toString(16).padStart(2,'0')).join('').toUpperCase();
}
// The frames are classified images with one color per class, but the state
// outline is drawn with antialiasing, so a pixel on the coast or the border
// can be a blend of a class and nothing. Snap those back to the class they
// came from; anything further away than that stays unnamed.
function snapTo(hex, palette){
  if(!hex) return hex;
  if(palette[hex]!==undefined) return hex;
  const r=parseInt(hex.slice(1,3),16), g=parseInt(hex.slice(3,5),16),
        b=parseInt(hex.slice(5,7),16);
  let best=null, bd=1e9;
  for(const k in palette){
    const n=parseInt(k.slice(1),16);
    const d=Math.pow(r-((n>>16)&255),2)+Math.pow(g-((n>>8)&255),2)+Math.pow(b-(n&255),2);
    if(d<bd){ bd=d; best=k; }
  }
  return bd<=3600 ? best : hex;              // within 60 units of RGB distance
}
const _pr=byId('pixread');
function readout(html){
  if(!_pr) return;
  if(html){ _pr.innerHTML=html; _pr.classList.add('on'); }
  else _pr.classList.remove('on');
}

byId('fade').oninput=applyFade;
const sl=byId('slider'), btn=byId('play'), hint=byId('hint');
sl.step=STEP;            // five-year steps unless a county tab says otherwise
// The three figures share one timeline. A map broadcasts only what the reader
// does to it -- scrubbing, playing, pausing -- never its own animation tick,
// which would have the three talking over each other. `_remote` stops a
// relayed message from echoing straight back out.
let _remote=false;
function tell(msg){ if(_remote) return;
  try{ parent.postMessage(Object.assign({vvnMap:1}, msg), '*'); }catch(e){} }
function play(quiet){timer=setInterval(()=>{
    const step = snapped() ? STEP : 1;
    k=(k+step)%YEARS.length;
    if(snapped()) k=snapIdx(k)%YEARS.length;
    draw();},snapped()?1100:420);
  btn.textContent='Pause'; btn.classList.add('on'); hint.innerHTML = snapped() ? 'playing 1985&ndash;2025, every five years' : 'playing 1985&ndash;2025, year by year';
  if(!quiet) tell({vvnMapPlay:true});}
function pause(quiet){clearInterval(timer);timer=null;btn.textContent='Play';
  btn.classList.remove('on'); hint.textContent='paused — drag the slider';
  if(!quiet) tell({vvnMapPlay:false});}
btn.onclick=()=>timer?pause():play();
sl.oninput=()=>{if(timer)pause(); k=Number(sl.value);
  if(snapped()) k=snapIdx(k);
  draw(); tell({vvnMapYear:k});};
window.addEventListener('message', e=>{
  const d=e.data; if(!d||!d.vvnMap) return;
  _remote=true;
  try{
    if(typeof d.vvnMapYear==='number'){
      // a figure on the county tab broadcasts any year; one on the state tab
      // takes the nearest snapshot of it rather than a year it cannot render
      const want = tab==='pix' ? snapIdx(d.vvnMapYear) : d.vvnMapYear;
      if(want!==k){ if(timer) pause(true); k=want; draw(); }
    }
    if(typeof d.vvnMapPlay==='boolean'){
      if(d.vvnMapPlay && !timer) play(true);
      if(!d.vvnMapPlay && timer) pause(true);
    }
  } finally { _remote=false; }
});

// Names for a handful of jurisdictions, not for all 133: at this size the full
// set is a thicket of type over the thing the map is about. The largest
// polygons win, since they are the ones a reader navigates by, and every county
// still names itself on hover. LABELS=0 turns them off.
const LABELS=8;
// the two the article names are worth keeping even where they are tight
const PRIORITY=['Rockingham','Chesterfield'];
const SHORT=[[/ County$/,''],[/ city$/,''],[/ City$/,'']];
function labelCounties(layer){
  const fits=[];
  layer.eachLayer(l=>{
    const b=l.getBounds();
    const a=map.latLngToContainerPoint(b.getNorthWest());
    const c=map.latLngToContainerPoint(b.getSouthEast());
    const w=c.x-a.x, h=c.y-a.y;
    let name=l.feature.properties.NAMELSAD||'';
    SHORT.forEach(([re,to])=>{name=name.replace(re,to);});
    const keep=PRIORITY.indexOf(name)>=0;
    if(keep ? (w<14 || h<9) : (w < Math.max(20, name.length*4.1) || h < 11)) return;
    fits.push({l:l, name:name, area:w*h, keep:keep});
  });
  fits.sort((p,q)=>(q.keep-p.keep)||(q.area-p.area)).slice(0,LABELS).forEach(({l,name})=>{
    l.bindTooltip(name,{permanent:true,direction:'center',className:'ctylab',
                        opacity:1,interactive:false});
  });
}

// Jurisdiction boundaries over the rasters. Lines only, no fill and no
// interaction: on the state tabs they are there to locate what the pixels are
// doing, not to be read as a layer of their own.
function outlineLayer(){
  return L.geoJSON(OUTLINES,{pane:'line',interactive:false,
    style:()=>({fill:false,color:'#CFCAC2',weight:0.5,opacity:0.34})});
}

// ---------------------------------------------------------------------------
// v7 additions
// ---------------------------------------------------------------------------

// The relief base. One hillshade, reused by all nine years and all three
// figures, held at low opacity: Virginia's development follows the valleys and
// the fall line, and the relief is there to make that legible, not to be read
// as a layer. It goes in its own pane UNDER the muted land cover, so the land
// cover's colors are never mixed with gray.
// Measured against the rendered figure, not guessed. At 0.20 the relief was
// invisible -- the Blue Ridge looked identical with the layer on and off. At
// 1.0 the ridging reads but starts to mottle the class colors. 0.45 gives
// visible structure in the mountains while the Tidewater stays clean and the
// land cover is still plainly the subject.
const RELIEF_OPACITY=0.45;
function reliefLayer(){
  return L.imageOverlay('../frames/m7_hillshade.png',BOUNDS,
    {pane:'relief',opacity:RELIEF_OPACITY,interactive:false}).addTo(map);
}

// The compact legend inside the frame: color and name, nothing else. It
// mirrors whatever the key below is showing, including which classes the
// reader has switched off, and hides itself on the county tabs, whose key is a
// ramp rather than a set of classes.
function frameKey(){ /* the in-frame swatch row was removed; see the CSS note */ }

// A scale bar that means what it says: measured along the map's own latitude,
// recomputed on resize, and snapped to a round number of miles.
function scalebar(){
  const el=byId('scalebar'), tx=byId('scaletxt'); if(!el||!tx) return;
  const y=map.getSize().y/2;
  const a=map.containerPointToLatLng([0,y]), b=map.containerPointToLatLng([100,y]);
  const perPx=(a.distanceTo(b)/100)/1609.344;          // miles per pixel
  const want=[10,25,50,100,150,200];
  const px=w=>w/perPx;
  const pick=want.filter(w=>px(w)<=Math.min(110,map.getSize().x*0.22)).pop()||want[0];
  el.querySelector('.bar').style.width=Math.round(px(pick))+'px';
  tx.textContent=pick+' mi';
}

// Swipe, after the Land Cover Explorer: the year on the slider on the left,
// 2025 on the right, with a draggable divider between them. The right-hand
// layer is a second overlay of the final year, revealed by clipping; nothing
// is re-rendered, so dragging stays smooth.
// Two ways of holding a year against 2025.
//
// SWIPE puts them side by side. It works where the layer fills the frame, so
// both halves of the divider show the same kind of thing.
//
// GHOST lays the 2025 extent underneath the year shown, pale, across the whole
// map. That is what Map 2 needs: Virginia is three times wider than it is tall
// and its development is concentrated in the east, so a left/right divider
// compares Lee County against Fairfax, and the reader cannot tell whether the
// right side is busier because it is 2025 or because it is Northern Virginia.
// The underlay carries no such confound -- every pixel shows its own future in
// place, and playing the timeline fills the pale in.
let mode='step', swipeX=0.5, _swipeLayer=null, _ghostLayer=null;
function swipeOn(){ return mode==='swipe' && tab==='pix'; }
function ghostOn(){ return mode==='ghost' && tab==='pix'; }
// The underlay has to be a DIFFERENT COLOR, not a fainter one. Drawn in the
// same pink ramp at 30% it was invisible: "already developed" and "still to
// come" were the same hue, so the layer added nothing. A flat slate reads as a
// separate category against both the gray relief and the pink.
const GHOST_OPACITY=0.85;
// Slate failed: the base is gray relief, so a gray-blue underlay vanished into
// it. Amber is the one hue that separates from BOTH the gray ground and the
// pink that sits on top of it.
const GHOST_FLAT='#E8A33D';
function setMode(m){
  mode=m;
  const st=byId('mStep'), sw=byId('mSwipe'), gh=byId('mGhost');
  if(st) st.classList.toggle('on',m==='step');
  if(sw) sw.classList.toggle('on',m==='swipe');
  if(gh) gh.classList.toggle('on',m==='ghost');
  byId('swipe').classList.toggle('on',swipeOn());
  const note=byId('modenote');
  if(note) note.textContent =
      m==='swipe' ? 'drag the divider: the year shown on the left, 2025 on the right'
    : m==='ghost' ? 'amber is everything developed by 2025 \u2014 pink is what had arrived by the year shown'
    : 'two readings of the same year';
  if(!swipeOn() && _swipeLayer){ map.removeLayer(_swipeLayer); _swipeLayer=null; }
  if(!ghostOn() && _ghostLayer){ map.removeLayer(_ghostLayer); _ghostLayer=null; }
  if(timer && swipeOn()) pause();
  applyTab(); draw();
}
// Each figure says which raster its swipe compares; returning null opts out.
let swipeFile=()=>null;
function drawGhost(){
  if(!ghostOn()){ if(_ghostLayer){map.removeLayer(_ghostLayer);_ghostLayer=null;} return; }
  const file=swipeFile(); if(!file) return;
  if(!_ghostLayer) _ghostLayer=L.imageOverlay('../frames/'+file,BOUNDS,
      {pane:'ghost',opacity:GHOST_OPACITY,interactive:false}).addTo(map);
  // every developed class collapses to one flat tone: in this mode the
  // question is whether a pixel is ever developed, not how hard its surface is
  const flat={}; for(const k in LUT) flat[k]=GHOST_FLAT;
  paint(_ghostLayer,file,flat);
}

function drawSwipe(){
  drawGhost();
  const el=byId('swipe'), lab=byId('swipeyr');
  if(!swipeOn()){ if(el) el.classList.remove('on'); return; }
  el.classList.add('on');
  const w=map.getSize().x, x=Math.round(w*swipeX);
  el.style.left=x+'px';
  const file=swipeFile();
  if(file){
    if(!_swipeLayer) _swipeLayer=L.imageOverlay('../frames/'+file,BOUNDS,
        {pane:'swipe',opacity:1,interactive:false}).addTo(map);
    paint(_swipeLayer,file,typeof LUT!=='undefined'?LUT:null);
    // Reveal only the right-hand side of the comparison layer.
    // clip-path is resolved in the pane's OWN box, which Leaflet positions by
    // a transform, so a container-space x would clip at the wrong column.
    // Convert through the layer point, which is the space the pane is in.
    const pane=map.getPane('swipe');
    const lx=map.containerPointToLayerPoint([x,0]).x;
    pane.style.clipPath='inset(0 0 0 '+lx+'px)';
  }
  if(lab) lab.innerHTML=YEARS[k]+' &nbsp;&#9668;&#9658;&nbsp; 2025';
}
(function swipeDrag(){
  const el=byId('swipe'); if(!el) return;
  let on=false;
  const to=e=>{
    const r=byId('map').getBoundingClientRect();
    const cx=(e.touches?e.touches[0].clientX:e.clientX)-r.left;
    swipeX=Math.max(0.02,Math.min(0.98,cx/r.width));
    drawSwipe();
  };
  const down=e=>{on=true;e.preventDefault();};
  const up=()=>{on=false;};
  el.addEventListener('mousedown',down); el.addEventListener('touchstart',down,{passive:false});
  window.addEventListener('mousemove',e=>{if(on)to(e);});
  window.addEventListener('touchmove',e=>{if(on)to(e);},{passive:true});
  window.addEventListener('mouseup',up); window.addEventListener('touchend',up);
})();
if(byId('mStep')) byId('mStep').onclick=()=>setMode('step');
if(byId('mSwipe')) byId('mSwipe').onclick=()=>setMode('swipe');
if(byId('mGhost')) byId('mGhost').onclick=()=>setMode('ghost');

let _rz=null;
window.addEventListener('resize',()=>{
  clearTimeout(_rz);
  _rz=setTimeout(()=>{ map.invalidateSize(); map.fitBounds(VIEW);
                       scalebar(); drawSwipe(); }, 120);
});

// The panel above the map, after the Urban Institute's county pages: the
// statewide figures by default, one county's when a county is clicked.
let sel=null;
// The statewide / per-county change panel that used to sit under the map was
// removed from the article (2026-12-29); renderBars stays as a no-op so the
// callers need no change. barsFor() in the data block is now unused.
function renderBars(){}
function paintSel(){
  if(!cty) return;
  cty.eachLayer(l=>{
    const g=String(l.feature.properties.GEOID).padStart(5,'0');
    l.setStyle(g===sel ? {color:'#FFFFFF',weight:2} : {color:'#141311',weight:0.6});
    if(g===sel && l.bringToFront) l.bringToFront();
  });
}

function countyLayer(fillFor, tipFor){
  const layer = L.geoJSON(OUTLINES,{pane:'cty',
    style:f=>({fillColor:fillFor(String(f.properties.GEOID).padStart(5,'0')),
               fillOpacity:1,color:'#141311',weight:0.6}),
    onEachFeature:(f,l)=>{
      l.on('mouseover',()=>l.setStyle({weight:2,color:'#FFFFFF'}));
      l.on('mouseout', ()=>l.setStyle({weight:0.6,color:'#141311'}));
      l.on('mouseover',()=>{
        const html=tipFor(f.properties);
        if(!l._hoverBox){
          l._hoverBox=L.tooltip({sticky:true,className:'tipbox',pane:'tooltipPane'});
        }
        l._hoverBox.setContent(html);
      });
      l.on('mousemove',e=>{
        if(!l._hoverBox) return;
        l._hoverBox.setLatLng(e.latlng);
        if(!map.hasLayer(l._hoverBox)) l._hoverBox.addTo(map);
      });
      l.on('mouseout',()=>{ if(l._hoverBox && map.hasLayer(l._hoverBox)) map.removeLayer(l._hoverBox); });
      l.on('click',()=>{
        const g=String(f.properties.GEOID).padStart(5,'0');
        sel = (sel===g) ? null : g;
        paintSel(); renderBars();
      });
    }});
  layer.on('add', ()=>labelCounties(layer));
  return layer;
}
function rampFor(v, breaks, ramp){
  if(v===null||v===undefined) return '#4A4641';
  for(let i=0;i<breaks.length;i++) if(v<breaks[i]) return ramp[i];
  return ramp[ramp.length-1];
}
// The state-level rasters are rendered at the five-year snapshots, so the state
// tab moves in fives and its label is always a year that was rendered. The
// county tab keeps every year. YEARS is consecutive from 1985, so a snapshot is
// exactly an index divisible by five.
function snapIdx(i){return Math.min(Math.round(i/STEP)*STEP, YEARS.length-1);}
function snapYear(){return YEARS[tab==='pix' ? k : snapIdx(k)];}
function snapNote(){ return ''; }

function setKey(html){ byId('key').innerHTML=html; keyToggle(); keyFilter(); applyFade();
  frameKey(); }

// Clicking a swatch drops that class from the raster, after the Land Cover
// Explorer's class filter. Only the pixel tab can answer it: the county tabs
// are choropleths of a single number, with no classes to drop. Switching tab
// or figure clears the filter, so a reader is never left looking at a filtered
// map without the legend that says so.
function keyFilter(){
  const kb=byId('key');
  if(!kb.querySelector('[data-filter]')) return;
  kb.querySelectorAll('[data-filter]').forEach(el=>{
    const c=el.getAttribute('data-c');
    el.classList.toggle('off', HIDDEN.has(c));
    el.onclick=()=>{
      if(HIDDEN.has(c)) HIDDEN.delete(c); else HIDDEN.add(c);
      // all four off reads as a bug, not a choice
      if(HIDDEN.size>=kb.querySelectorAll('[data-filter]').length) HIDDEN.clear();
      keyFilter(); frameKey(); draw();
    };
  });
}
function clearFilter(){ if(HIDDEN.size){ HIDDEN.clear(); } }

// The intensity tiles. A tile is a one-class view of the same filter the key
// swatches drive: pressing it hides the other three, pressing it again brings
// them all back. They only mean anything over the pixels, so the county tab
// grays them out rather than letting a reader press something inert.
function tilesInit(){
  const box=byId('tiles'); if(!box) return;
  box.querySelectorAll('.tile').forEach(t=>{
    t.addEventListener('click',()=>{
      if(tab!=='pix') return;
      const mine=t.getAttribute('data-c');
      const all=[...box.querySelectorAll('.tile')].map(x=>x.getAttribute('data-c'));
      const already = HIDDEN.size===all.length-1 && !HIDDEN.has(mine);
      HIDDEN.clear();
      if(!already) all.forEach(c=>{ if(c!==mine) HIDDEN.add(c); });
      tilesSync(); keyFilter(); draw();
    });
  });
}
function tilesSync(){
  const box=byId('tiles'); if(!box) return;
  box.classList.toggle('hide', tab!=='pix');
  const all=[...box.querySelectorAll('.tile')];
  all.forEach(t=>{
    const c=t.getAttribute('data-c');
    const on = HIDDEN.size===all.length-1 && !HIDDEN.has(c);
    t.classList.toggle('on', on);
    t.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
}
// the share each class holds of the cumulative footprint in the year shown
function tilesFigures(split){
  const box=byId('tiles'); if(!box || !split) return;
  const tot=split.reduce((a,b)=>a+b,0)||1;
  split.forEach((v,i)=>{
    const el=byId('pct'+i);
    if(el) el.textContent = Math.round(100*v/tot)+'%';
  });
}

// the legend collapses, as the viewer's does, for readers who want the map back
function keyToggle(){
  const kb=byId('key'), lab=kb.querySelector('.lab');
  if(lab) lab.onclick=()=>kb.classList.toggle('shut');
}

// One strip with its two ends labeled: at this size a stacked list of eight
// classes covers the state it is describing.
// A 3x3 square instead of a bar: across is the first variable, up the second.
function bivKey(xlab, ylab, biv){
  let cells='';
  for(let r=2;r>=0;r--)
    for(let c=2;c>=0;c--)
      cells+="<i style='background:"+biv[r*3+c]+"'></i>";
  return '<span class="lab">Forest lost, and land developed, since 1985</span>'+
    '<span class="biv"><span class="bivy">'+ylab+'</span>'+
    '<span class="bivgrid">'+cells+'</span>'+
    '<span class="bivx">'+xlab+'</span></span>';
}

function rampKey(label, breaks, ramp, unit){
  let h='<span class="lab">'+label+'</span><span class="ramp">';
  ramp.forEach(c=>{ h+="<i style='background:"+c+"'></i>"; });
  h+='</span><span class="ends">under '+breaks[0]+unit+
     ' &rarr; over '+breaks[breaks.length-1]+unit+'</span>';
  return h;
}
"""
# ---- data ----------------------------------------------------------------
def load():
    fc = json.loads((DATA/"county_outlines.json").read_text())
    try:
        from shapely.geometry import shape, mapping
        feats = []
        for f in fc["features"]:
            g = shape(f["geometry"]).buffer(0).simplify(0.004, preserve_topology=True)
            if g.is_empty: continue
            p = dict(f["properties"]); p["GEOID"] = str(p["GEOID"]).zfill(5)
            feats.append({"type":"Feature","properties":p,
                "geometry": json.loads(json.dumps(mapping(g)),
                                       parse_float=lambda v: round(float(v),4))})
        fc = {"type":"FeatureCollection","features":feats}
    except ImportError:
        for f in fc["features"]:
            f["properties"]["GEOID"] = str(f["properties"]["GEOID"]).zfill(5)
    geoids = [f["properties"]["GEOID"] for f in fc["features"]]
    names  = {g: f["properties"]["NAMELSAD"] for g, f in zip(geoids, fc["features"])}

    DEVELOPED = {21,22,23,24}
    GROUP = {41:"Forest",42:"Forest",43:"Forest",81:"Agriculture",82:"Agriculture",
             21:"Developed",22:"Developed",23:"Developed",24:"Developed",
             90:"Wetlands",95:"Wetlands",11:"Open water",52:"Shrub/grass",
             71:"Shrub/grass",31:"Barren",12:"Ice/snow"}
    land, src = {}, {}
    for g in geoids:
        rec = json.loads((CACHE/"endpoint_1985_2025"/f"{g}.json").read_text())
        mapped = water = 0.0; by = {}
        for e in rec.get("groups") or []:
            key, ac = int(e["key"]), float(e["sum"])/M2_PER_ACRE
            frm, to = key//100, key%100
            if frm not in GROUP or to not in GROUP: continue
            mapped += ac
            if frm == 11 and to == 11: water += ac
            if to in DEVELOPED and frm not in DEVELOPED:
                by[GROUP[frm]] = by.get(GROUP[frm], 0.0) + ac
        land[g] = max(mapped - water, 1.0)
        tot = sum(by.values())
        order = ["Forest","Agriculture","Shrub/grass","Wetlands"]
        named = [by.get(o,0.0) for o in order]
        other = sum(v for kk,v in by.items() if kk not in order)
        acres = named + [other]
        src[g] = [round(tot), (max(range(5), key=lambda i: acres[i]) if tot > 100 else -1),
                  [round(100*a/tot) if tot > 100 else 0 for a in acres]]

    # the cover CSV is already annual; it was being read at five-year steps
    cov = pd.read_csv(DATA/"county_cover_by_year.csv").fillna(0)
    cov["GEOID"] = cov.GEOID.astype(str).str.zfill(5)
    piv = {g: {int(r.year): (r.forest, r.ag) for r in d.itertuples()}
           for g, d in cov.groupby("GEOID")}
    forest = {g: [round(piv.get(g,{}).get(y,(0,0))[0]) for y in YEARS] for g in geoids}
    farm   = {g: [round(piv.get(g,{}).get(y,(0,0))[1]) for y in YEARS] for g in geoids}

    # Cumulative: a pixel counts from the first snapshot in which it is classified
    # developed and keeps counting, so the footprint only grows. The snapshot-status
    # series it replaces let land leave the count again; the two differ by 1.45% at
    # 2025 (844,668 against 832,559 acres).
    # Annual, from 08_v6_cumulative_annual.py: same first-observed rule and the
    # same nine-snapshot footprint as the five-year run, stepped every year.
    cumA = {y: json.loads((CACHE/"cumulative_annual"/f"{y}.json").read_text())
            for y in YEARS}
    dev = {g: [round(sum(cumA[y]["cum_src"].get(g, [0]*5))) for y in YEARS] for g in geoids}
    # newly developed by its 1985 cover
    srcy = {g: [[round(v) for v in cumA[y]["cum_src"].get(g, [0]*5)] for y in YEARS] for g in geoids}
    # class mix of all developed land is only reduced at the snapshots; Map 1's
    # stat line carries the nearest one and says so.
    cum = {y: json.loads((CACHE/"cumulative"/f"{y}.json").read_text()) for y in SNAPS}
    # The cover that covers MOST of a jurisdiction, at each snapshot, with the
    # share it holds. Map 1's county tab says what each place IS, in that
    # cover's own color, and the slider walks it through the record.
    #
    # Worth knowing before reading it: this barely moves. Across forty years
    # the leading cover changes in three jurisdictions out of 133 -- Isle of
    # Wight to agriculture, Prince William and Buena Vista to developed. The
    # map is a portrait of Virginia's structure, not of its change.
    #
    # It needs all seven groups, which the annual county file does not carry:
    # 19_county_cover_snapshots.py reduces them per jurisdiction per snapshot.
    snap = json.loads((DATA / "county_cover_snapshots.json").read_text())
    GRP2CANON = {"Forest": "forest", "Agriculture": "farmland",
                 "Developed": "developed", "Wetlands": "wetland",
                 "Open water": "water", "Shrub/grass": "shrub", "Barren": "bare"}
    LOSSCOL = [CANON[GRP2CANON[g]] for g in snap["groups"]]
    loss = {}
    for g, rows in snap["counties"].items():
        out = []
        for r in rows:
            tot = sum(r) or 1
            j = max(range(len(r)), key=lambda i: r[i])
            out.append([j, round(100.0 * r[j] / tot, 1)])
        loss[g] = out
    LOSSBRK = []
    cover = {g: [[round(x) for x in r] for r in rows]
             for g, rows in snap["counties"].items()}
    _c = collections.Counter(LOSSCOL[v[-1][0]] for v in loss.values())
    print(f"  leading cover in 2025: {len(_c)} distinct colors over "
          f"{len(loss)} jurisdictions", flush=True)
    # The class mix of newly developed land. v6 read _checkpoints/cumdev_recent,
    # the FIVE-YEAR accumulation (844,668 ac at 2025); the stat line beside it
    # reported the ANNUAL one (848,490). 10_v7_cumdev_class_annual.py reduces
    # the class split on the annual mask, so the two agree county by county.
    rec = {y: json.loads((CACHE/"cumdev_class_annual"/f"{y}.json").read_text())
           for y in SNAPS}
    devcls = {g: [[round(v) for v in rec[y].get(g, [0]*4)] for y in SNAPS] for g in geoids}
    alld = {g: [[round(v) for v in cum[y]["alldev"].get(g, [0]*4)] for y in SNAPS] for g in geoids}


    state = {
        "forest":  [round(sum(forest[g][i] for g in geoids)) for i in range(len(YEARS))],
        "farm":    [round(sum(farm[g][i]   for g in geoids)) for i in range(len(YEARS))],
        "dev":     [round(sum(dev[g][i]    for g in geoids)) for i in range(len(YEARS))],
        # all developed land by class, statewide, for Map 1
        "cls":     [[round(sum(alld[g][i][c] for g in geoids)) for c in range(4)]
                    for i in range(len(SNAPS))],
        # newly developed land by its latest class -- what the intensity tiles
        # read. Distinct from "cls", which is ALL developed land.
        "newcls":  [[round(sum(devcls[g][i][c] for g in geoids)) for c in range(4)]
                    for i in range(len(SNAPS))],
        "land":    round(sum(land.values())),
    }
    return (fc, geoids, names, land, src, forest, farm, dev, state, srcy, devcls,
            alld, loss, LOSSCOL, LOSSBRK, snap["groups"], cover)


FIGNAMES = {1: "Less forest and farmland, more developed land", 2: "Virginia's changing landscape at county and local scales", 3: "Northern Virginia: 17% of new development on 3% of the land", 4: "7.1% of farmland converted, against 2.6% of forest", 5: "New development peaked in 2000–2005 and stabilized after 2010", 6: "Developed open space is about half of new development, and the mix has been stable since 2010"}


def build(name, title, rubric, note, keys_pix, keys_cty_js, data_js, logic, source, lib,
          county_animates=True, county_tab="County level", modes=False,
          headline="", fignum=1, tiles="", cty_snaps=False,
          pix_tab="State level", first_tab="pix", zoomable=False,
          hide_tabs=False):
    target = MAPS/name
    data_js = ("const CTY_SNAPS=" + ("true" if cty_snaps else "false")
               + ";\nconst ZOOMABLE=" + ("true" if zoomable else "false")
               + ";\nconst FIRSTTAB=" + json.dumps(first_tab)
               + ";\n" + data_js)
    target.write_text(page(title, rubric, note, county_animates, data_js,
                           logic, source, lib, county_tab, modes, headline, fignum,
                           tiles, cty_snaps, pix_tab, first_tab, hide_tabs))
    print(f"wrote {target.name}  ({target.stat().st_size/1024:.0f} KB)")


# The impervious texture each class carries, as a 5x5 of 25 squares: the
# midpoint of the class's own range, rounded. It is a pictogram, not a sample
# of real ground -- the design guide allows either, and a verified aerial crop
# for all four classes is a licensing job, not a rendering one.
TILE_FILL = [3, 9, 16, 22]        # of 25 squares, for <20, 20-49, 50-79, 80-100
TILE_VEG = "#A9C2AC"

def texture(n_filled, color, cells=25, cols=5):
    """A 5x5 pictogram: `n_filled` squares in the class color, the rest green.

    Filled cells are spread through the grid rather than packed into the first
    rows, so the icon reads as a density instead of a bar chart."""
    sq, gap = 4.6, 1.4
    out = []
    step = cells / n_filled if n_filled else cells + 1
    hot = {int(i * step) for i in range(n_filled)}
    for i in range(cells):
        r, c = divmod(i, cols)
        out.append(f'<rect x="{c*(sq+gap):.1f}" y="{r*(sq+gap):.1f}" width="{sq}" '
                   f'height="{sq}" rx="0.7" fill="{color if i in hot else TILE_VEG}"/>')
    side = cols * sq + (cols - 1) * gap
    return (f'<svg class="tex" viewBox="0 0 {side:.1f} {side:.1f}" aria-hidden="true">'
            + "".join(out) + "</svg>")


def tiles_html(pairs):
    """The four intensity tiles. Each is a switch over the class filter."""
    out = []
    for i, (color, name, rng) in enumerate(pairs):
        out.append(
            f'<button class="tile" type="button" data-i="{i}" data-c="{color}" '
            f'aria-pressed="false">'
            f'<div class="tiletop"><span class="pct" id="pct{i}">&nbsp;</span>'
            f'{texture(TILE_FILL[i], color)}</div>'
            f'<div class="tname">{name}</div><div class="trange">{rng}</div></button>')
    return '<div class="tiles" id="tiles">' + "".join(out) + "</div>"


def keyhtml(pairs, label, filterable=False):
    """The legend. With filterable=True each swatch carries its own color, and
    the page turns it into a switch: clicking drops that class from the raster.
    Only the pixel tabs can honor it, so the county keys are left plain."""
    cls = ' class="sw"' if filterable else ''
    tag = ' data-filter="1"' if filterable else ''
    return ('<span class="lab">%s</span>' % label) + "".join(
        f"<span{cls}{tag} data-c='{c}'><i style='background:{c}'></i>{n}</span>"
        for c, n in pairs)


def main():
    lib = leaflet_lib()
    (fc, geoids, names, land, src, forest, farm, dev, state, srcy, devcls,
     alld, loss, LOSSCOL, LOSSBRK, LOSSNAME, cover) = load()
    J = lambda o: json.dumps(o, separators=(",", ":"))
    common = ("const OUTLINES=" + J(fc) + ";\nconst NAMES=" + J(names) +
              ";\nconst LAND=" + J({g: round(land[g]) for g in geoids}) + ";\n")
    # The bivariate breaks are the 2025 terciles of each axis, computed once and
    # held fixed, so a county's cell moves only when the county does.
    last = len(YEARS) - 1
    ok = [g for g in geoids if land[g] >= 500]
    lostv = sorted(100 * (forest[g][0] - forest[g][last]) / land[g] for g in ok)
    devv = sorted(100 * dev[g][last] / land[g] for g in ok)
    cut = lambda a, p: round(a[int(len(a) * p)], 2)
    bx = [cut(lostv, 1/3), cut(lostv, 2/3)]
    by = [cut(devv, 1/3), cut(devv, 2/3)]
    print(f"  bivariate breaks: forest lost {bx} pts, developed {by} pts", flush=True)

    SRCNOTE = ("2025 Annual NLCD Collection 1.2 (USGS) &middot; "
               "five-year snapshots, 1985&ndash;2025. ")

    # ================= Map 1 — what the landscape is ======================
    build("01_v8_map1_land_cover_2d.html",
          "Virginia's land cover, 1985 to 2025", "Land cover",
          "county: the leading land cover &middot; local: hover to read the map",
          None, None,
          common + "const FOREST=" + J(forest) + ";\nconst FARM=" + J(farm) +
                   ";\nconst DEV=" + J(dev) + ";\nconst ST=" + J(state) +
                   ";\nconst LOSS=" + J(loss) + ";\nconst LOSSCOL=" + J(LOSSCOL) +
                   ";\nconst COVER=" + J(cover) +
                   ";\nconst LOSSNAME=" + J(LOSSNAME) +
                   ";\nconst LOSSBRK=" + J(LOSSBRK) + ";",
          r"""
// No sentence under this key: the seven swatches name themselves, and the
// figure's title and note already say what the map is doing. NB this region is
// JS inside a Python string -- a # comment here lands in the script and kills
// the figure, which is exactly what happened when it was written that way.
const PIXKEY = """ + J(keyhtml(COVER_KEY, "Land cover in the year shown",
                               filterable=True)) + r""";
const LUT = """ + J(COVER_LUT) + r""", LUTKEY='cover-oi';
// What each color in the SOURCE frame means. The readout samples the frame
// Earth Engine rendered, before the palette swap, so it has to name the
// original colors rather than the ones on screen.
const SRCNAME = """ + J({k.upper(): n for k, (_, n) in zip(COVER_LUT, COVER_KEY)}) + r""";
// Forest lost since 1985, in percentage points of county land. Measured, 132
// of 133 jurisdictions lose forest over the record and the largest gain is
// +0.65 points, so a diverging ramp would promise a gain that does not occur.
// The breaks follow the distribution: the median county loses 4.4 points.
// On the dark plate the ramp runs with the data: nearly the ground itself
// where no forest went, brightest where the most did.
const BRK=[0.5,1.5,3,5,8,12,18];
const RAMP=""" + J(RAMP_FOR) + r""";
// Hue is the cover that holds most of a jurisdiction; depth is how much of it
// that cover holds. Hue alone made a map the slider could not move -- the
// leading cover changes in three jurisdictions in forty years -- while the
// share it holds moves in 114 of the 133, so the depth is what the year
// actually drives.
// Every fill on these maps is washed toward the plate by the same 20% that
// Figure 3's basemap uses, so the three maps of Virginia on this page are one
// palette rather than three. The key swatches are not washed: they name a
// class, and Figure 3 keeps its key at full strength for the same reason.
const WASH=0.20;
const wash=hex=>{const n=parseInt(hex.slice(1),16), P=[0xF3,0xF1,0xEA];
  return '#'+[n>>16,(n>>8)&255,n&255].map((v,i)=>
    Math.round(v*(1-WASH)+P[i]*WASH).toString(16).padStart(2,'0')).join('');};
const tint=(hex,f)=>{const n=parseInt(hex.slice(1),16),
  r=n>>16, g=(n>>8)&255, b=n&255, P=[0xF3,0xF1,0xEA];
  const g2=f*(1-WASH);
  return '#'+[r,g,b].map((v,i)=>Math.round(v*g2+P[i]*(1-g2)).toString(16)
    .padStart(2,'0')).join('');};
const LOSSKEY = '<span class="lab">The largest land-cover type in each '
  + 'county and independent city</span>'
  // The reading of these swatches -- what the color says, what the depth
  // says, and the three jurisdictions whose leading cover ever changes --
  // is in the article's note under this figure, not repeated in here.
  + LOSSNAME.map((n,i)=>"<span><i style='background:"+LOSSCOL[i]+"'></i>"+n+"</span>")
      .join('');
const CTYKEY = LOSSKEY;
let cover=null, cty=null, lines=null, relief=null;
// positive means forest lost; the handful of gains fall in the lowest class
function lost(g,i){const b=LAND[g]; return (!b||b<500)?null:100*(FOREST[g][0]-FOREST[g][i])/b;}
// the panel above the map: the same two measures the colors encode
// All seven covers, as the change since 1985 -- the panel used to carry two
// of them, which meant the map named a cover the panel could not show.
function barsFor(g,i){
  // Change between the year on the slider and 2025, not the share in that
  // year. A row of seven shares barely moves as the years play -- forest is
  // half the state at every frame -- so the panel repeated what the map
  // already said. The difference is what the slider actually drives.
  const si = SNAPS.indexOf(YEARS[snapIdx(i)]);
  const ei = SNAPS.length - 1;                 // 2025
  const acres = (j, t) => {
    if(g){ const v=COVER[g]; return v ? v[t][j] : 0; }
    let a=0; for(const x in COVER) a+=COVER[x][t][j]; return a;
  };
  let tot=0;
  for(let j=0;j<LOSSCOL.length;j++) tot += acres(j, si);
  tot = tot || 1;
  const items = LOSSCOL.map((c,j)=>{
    const d = acres(j, ei) - acres(j, si);     // + is a gain by 2025
    const pts = 100*d/tot;                     // percentage points of the land
    // a change that rounds to nothing gets no sign: "-0.0" reads as a loss
    const r = Math.abs(pts).toFixed(1);
    return {n:LOSSNAME[j], v:pts, c:c,
            t:(r === '0.0' ? '' : pts > 0 ? '+' : '\u2212') + r};
  });
  const same = YEARS[snapIdx(i)] === SNAPS[ei];
  return {who: (g?(NAMES[g]||''):'Virginia') + ' \u00b7 '
               + (same ? '2025' : YEARS[snapIdx(i)] + ' \u2192 2025'),
    items: items, same: same,
    note: same
      ? 'Drag the slider back from 2025 to see what changed since that year.'
      : 'Change between ' + YEARS[snapIdx(i)] + ' and 2025, in percentage '
        + 'points of the county\u2019s or independent city\u2019s land: losses left, gains right. '
        + 'Click any county on the map; click it again to come back to the state.'};
}
function built(g,i){const b=LAND[g]; return (!b||b<500)?null:100*DEV[g][i]/b;}
// Breaks are the 2025 terciles, held fixed across the years so a county's cell
// changes only when the county does.
const cls=(v,b)=>v<b[0]?0:(v<b[1]?1:2);
// indexed off the year passed in, not the global one: snapYear() ignores its
// argument and reads k, so every year came back as the year on screen
function lossAt(g,i){ const r=LOSS[g]; if(!r) return null;
  const v=r[SNAPS.indexOf(YEARS[snapIdx(i)])]; return (!v||v[0]<0)?null:v; }
function fill(g,i){ const v=lossAt(g,i); if(!v) return '#E4E4DC';
  const f=Math.max(0.38, Math.min(1, 0.38+0.62*(v[1]-35)/55));
  return tint(LOSSCOL[v[0]], f); }
function applyTab(){
  setZoomable(tab==='pix');
  if(tab!=='pix') readout('');
  if(tab==='pix'){
    if(cty){map.removeLayer(cty);cty=null;}
    if(!relief) relief=reliefLayer();
    if(!cover){cover=fadeable(overlay('m5_cover_'+snapYear()+'.png','data',1));
               paint(cover,'m5_cover_'+snapYear()+'.png',LUT);}
    if(!lines) lines=outlineLayer().addTo(map);
    setKey(PIXKEY);
    sampler('m5_cover_1985.png', ()=>{});
    sampler('m5_cover_'+snapYear()+'.png', ()=>{});
  }else{
    if(cover){map.removeLayer(cover);cover=null;}
    if(lines){map.removeLayer(lines);lines=null;}
    if(relief){map.removeLayer(relief);relief=null;}
    if(!cty) cty=fadeable(countyLayer(g=>fill(g,k),
      p=>{const g=String(p.GEOID).padStart(5,'0'), s=lost(g,k);
          return '<div class="tipbox"><b>'+(NAMES[g]||'')+'</b> &middot; '+YEARS[k]+'<br>'+
            fmt(FOREST[g][k])+' acres forest &middot; '+fmt(FARM[g][k])+' acres farmland<br>'+
            (s===null ? 'too little land to compare'
                      : (s<=0 ? 'no net forest lost since 1985'
                              : s.toFixed(1)+' points of its land lost from forest'))+
            (built(g,k)===null ? '' : '<br>'+built(g,k).toFixed(2)+' points developed since 1985')+
            '</div>';}
      )).addTo(map);
    setKey(CTYKEY);
  }
}
function draw(){
  const y=YEARS[k];
  byId('yearbox').textContent = tab==='pix' ? snapYear() : y;
  const si=SNAPS.indexOf(snapYear()), c=ST.cls[si], ct=c.reduce((a,b)=>a+b,0)||1;
  // The acreage line and the intensity split used to sit here. They are gone:
  // the bars below carry all seven covers as shares, which is the same thing
  // said once instead of twice, and said for every class rather than two.
  byId('statbox').innerHTML='';
  byId('subbox').textContent='';
  if(tab==='pix'){ if(cover) paint(cover,'m5_cover_'+snapYear()+'.png',LUT); }
  else if(cty){ cty.setStyle(f=>({fillColor:fill(String(f.properties.GEOID).padStart(5,'0'),k),
                 fillOpacity:1,color:'#141311',weight:0.6})); }
  sl.value=k;
  scalebar(); drawSwipe();
  renderBars();
}
swipeFile=()=>'m5_cover_2025.png';

// ----------------------------------------------- the local-view readout --
// Two samples of the same spot: what it was in 1985, what it is in the year
// on the slider, and whether those differ. Both come out of the rendered
// frames, which are about 250 meters to the pixel -- the full 30-meter
// classification is a tile service, not something a self-contained page can
// carry -- so the box says what it is reading rather than implying it is
// reading a single NLCD cell.
const COVCOLOR = LUT;
function swatch(h){ return '<i style="background:'+(COVCOLOR[h]||'#E4E4DC')+'"></i>'; }
// A single sample names one spot and nothing else, which is the one thing a
// land-cover map is worst at: at 250 m to the pixel the cursor can land on
// the one wooded lot in a subdivision. So the box also tallies the covers in
// a window around the point and gives each as a share. WIN is a radius in
// frame pixels; the frames are about 257 m to the pixel, so 10 is a square
// roughly 5 km across, which is a neighborhood rather than a parcel.
const WIN = 10;
function compAt(file, ll){
  const s=_samp.get(file);
  if(!s || s===false) return null;
  const xy=framePx(s, ll); if(!xy) return null;
  const tal={}; let n=0;
  for(let dy=-WIN; dy<=WIN; dy++){
    for(let dx=-WIN; dx<=WIN; dx++){
      const x=xy[0]+dx, y=xy[1]+dy;
      if(x<0||y<0||x>=s.w||y>=s.h) continue;
      const i=(y*s.w+x)*4;
      if(s.p[i+3]<10) continue;            // outside the mapped footprint
      const h='#'+[s.p[i],s.p[i+1],s.p[i+2]]
        .map(v=>v.toString(16).padStart(2,'0')).join('').toUpperCase();
      const k=snapTo(h, SRCNAME);
      if(!k || SRCNAME[k]===undefined) continue;
      tal[k]=(tal[k]||0)+1; n++;
    }
  }
  if(!n) return null;
  return Object.keys(tal).map(k=>[k, 100*tal[k]/n])
    .sort((a,b)=>b[1]-a[1]).filter(r=>r[1]>=0.5);
}
function pixReadout(ll){
  if(tab!=='pix'){ readout(''); return; }
  const y=snapYear();
  let a=hexAt('m5_cover_1985.png', ll), b=hexAt('m5_cover_'+y+'.png', ll);
  if(a===undefined||b===undefined){
    readout('<b>Reading the map\u2026</b>');
    // come back when both frames have decoded, with the same point
    let n=0; const again=()=>{ if(++n===2) pixReadout(ll); };
    sampler('m5_cover_1985.png', again); sampler('m5_cover_'+y+'.png', again);
    return;
  }
  a=snapTo(a, SRCNAME); b=snapTo(b, SRCNAME);
  if(a===null&&b===null){ readout(''); return; }
  const na=a?(SRCNAME[a]||'Unclassified'):'Outside the mapped area';
  const nb=b?(SRCNAME[b]||'Unclassified'):'Outside the mapped area';
  // Only a change is worth a line of its own. "Unchanged since 1985" was
  // restating the two rows directly above it, which already read the same.
  let chg='';
  if(a && b && a!==b) chg='<div class="ch">'+na+' \u2192 '+nb+'</div>';
  const comp=compAt('m5_cover_'+y+'.png', ll);
  let mix='';
  if(comp && comp.length){
    mix='<div class="mix">Around this point, about 5 km across</div>'
      + comp.map(r=>'<div class="r">'+swatch(r[0])+(SRCNAME[r[0]]||'Unclassified')
          +'<span class="pct">'+(r[1]<1?'<1':Math.round(r[1]))+'%</span></div>').join('');
  }
  readout('<b>'+ll.lat.toFixed(3)+'\u00b0N, '+Math.abs(ll.lng).toFixed(3)+'\u00b0W</b>'
    +'<div class="r">'+swatch(a)+'1985 &middot; '+na+'</div>'
    +'<div class="r">'+swatch(b)+y+' &middot; '+nb+'</div>'
    + chg + mix);
}
let _rt=null;
map.on('mousemove', e=>{
  if(tab!=='pix') return;
  if(_rt) return;                       // one read a frame, not one per event
  _rt=requestAnimationFrame(()=>{ _rt=null; pixReadout(e.latlng); });
});
map.on('mouseout', ()=>readout(''));
// A click reads the spot and nothing else. It used to zoom there as well,
// which sounds helpful and is not: at 250 m to the rendered pixel there is
// no finer detail waiting underneath, so zooming in only magnifies cells
// the reader has already seen, and a map that jumps on every click is hard
// to read a second place from. The buttons are still there for a deliberate
// closer look at a region.
//
// It doubles as the touch path: a tap has no hover to fall back on, so the
// same handler puts the readout up.
map.on('click', e=>{ if(tab==='pix') pixReadout(e.latlng); });

map.fitBounds(BOUNDS); applyTab(); draw(); play(true);
""",
          SRCNOTE + "<b>County View:</b> the largest land-cover type in each "
          "county and independent city, with color intensity set by the share it holds. "
          "<b>Local View:</b> the classified map for the year shown \u2014 hover or tap "
          "anywhere to read what was there in 1985, what is there now, whether it "
          "changed, and the share of each cover within about 5 km of that point, "
          "and use + to zoom in. The frames are drawn at about 250 m to the "
          "pixel; the underlying classification is 30 m.", lib,
          fignum=2, cty_snaps=True,
          county_tab="County View", pix_tab="Local View",
          first_tab="cty", zoomable=True)

    # Map 2 -- the four development classes across the state -- is no longer
    # built. Its reading was county by county, and county by county is the
    # dashboard's job now; Figure 5 carries the one statewide claim it was
    # making (the composition and how it moved) for all four classes at once.
    # The built figure is still readable in v1/virginia_land_cover_v1.html,
    # which is self-contained.

    # ================= Map 3 — what it replaced ===========================
    # v6 read data/new_development_by_1985_class.json here, which is the
    # endpoint 1985-vs-2025 comparison: 832,558 acres, against the 848,490 the
    # stat line above it was already reporting. Same quantity, two answers. The
    # split now comes from the annual cumulative reduction that everything else
    # on the page uses.
    order = ["Forest", "Agriculture", "Shrub/grass", "Wetlands", "Other"]
    endpoint = {o: sum(srcy[g][-1][i] for g in geoids) for i, o in enumerate(order)}
    tot = sum(endpoint.values())
    split = {k2: round(100*v/tot, 1) for k2, v in endpoint.items()}
    # Map 3 is built only when the article asks for it. Section 3.2 was cut,
    # so nothing does; the county reading of what development replaced is
    # the dashboard's. Un-comment to bring it back as a figure.
    # build("03_v8_map3_what_was_before_2d.html", ...)

main()