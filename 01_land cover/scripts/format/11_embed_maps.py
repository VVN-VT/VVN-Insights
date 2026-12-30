"""Fold the rasters into the v7 map pages, so each map is a single file.

The maps read their frames from ../frames/*.png. That makes the article a
directory rather than a document: shared on its own, index.html shows three
empty figures. This rewrites every frame reference as a data URI.

Two things make that affordable:

  * the frames are rendered at 3000 px but displayed at 520, so they are
    resampled to EMBED_W with nearest neighbor -- the rasters are classified
    images and a smooth filter would invent colors between classes;
  * they are quantized back to their own palette afterwards, so the PNG keeps
    its small color table.

It also fixes a real bug under file://: canvas reads from a separate PNG taint
the canvas, so the client-side palette swap silently fell back to the original
colors. A data URI is same-origin, so the swap works.
"""
import base64, io, pathlib, re, sys
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent / "assets"
MAPS, FRAMES = ROOT / "maps", ROOT / "frames"
OUT = MAPS / "embedded"
OUT.mkdir(exist_ok=True)
EMBED_W = 1200          # ~2.3x the 520 px display width
# The hillshade is continuous tone, not a classified image. Quantizing it to 64
# colors banded the Blue Ridge into visible steps, so it keeps a wider table.
CONTINUOUS = {"m7_hillshade.png"}

# every frame each page can ask for, by the stems its code builds at runtime
# The relief is wanted by all three, and Maps 1 and 2 each carry a second
# raster for the swipe comparison -- m5_cover_2025 and m7_newdev_2025 are
# already in their globs, so only the hillshade has to be named.
PAGES = {
    # The one remaining raster figure. Its Local View samples the cover frames
    # as well as drawing them, and a canvas cannot read a file:// image without
    # tainting itself -- so inlining them here is what makes the pixel readout
    # work at all, not only what makes the page self-contained.
    "01_v8_map1_land_cover_2d.html":      ["m7_hillshade.png", "m5_cover_"],
}

cache: dict[str, str] = {}

def data_uri(name: str) -> str:
    if name in cache:
        return cache[name]
    im = Image.open(FRAMES / name).convert("RGBA")
    if im.width > EMBED_W:
        h = round(im.height * EMBED_W / im.width)
        im = im.resize((EMBED_W, h), Image.NEAREST)
    buf = io.BytesIO()
    im.quantize(colors=192 if name in CONTINUOUS else 64,
                method=Image.FASTOCTREE).save(buf, "PNG", optimize=True)
    cache[name] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return cache[name]

total = 0
for page, wanted in PAGES.items():
    text = (MAPS / page).read_text()
    names = []
    for w in wanted:
        names += [w] if w.endswith(".png") else sorted(p.name for p in FRAMES.glob(w + "*.png"))
    missing = [n for n in names if not (FRAMES / n).exists()]
    if missing:
        sys.exit(f"{page}: missing frames {missing}")

    table = ",\n".join(f'"{n}":"{data_uri(n)}"' for n in names)
    shim = ("<script>\nconst FRAMEDATA={\n" + table + "\n};\n"
            "// the rasters travel with the page; the directory is the fallback\n"
            "const __f=n=>FRAMEDATA[n]||('../frames/'+n);\n</script>\n")
    before = text
    text = text.replace("'../frames/'+file", "__f(file)")
    text = text.replace("'../frames/m7_newdev_'+snapYear()+'.png'",
                        "__f('m7_newdev_'+snapYear()+'.png')")
    # the relief base is fetched by a literal name, not through `file`
    text = text.replace("'../frames/m7_hillshade.png'", "__f('m7_hillshade.png')")
    if "'../frames/" in text:
        sys.exit(f"{page}: unrewritten frame reference remains")
    if text == before:
        sys.exit(f"{page}: nothing was rewritten")
    text = text.replace("<script>", shim + "<script>", 1)

    out = OUT / page
    out.write_text(text)
    mb = out.stat().st_size / 1048576
    total += mb
    print(f"  {page}: {len(names)} frames inlined -> {mb:.1f} MB", flush=True)
# Figure 2 carries no rasters -- it is an inline SVG built from eight numbers --
# so it is already self-contained and only needs to be where the page builder
# looks for embeddable figures.
for chart in ("04_v8_fig2_pace.html", "05_v8_fig5_composition.html",
              "06_v8_fig2_3d_footprint.html",
              "09_v8_fig1_swipe.html", "11_v8_fig_conversion_3d.html",
              "12_v8_fig_dev_animation.html", "12_v8_fig_newdev_map.html"):
    (OUT / chart).write_text((MAPS / chart).read_text())
    print(f"  {chart}: no rasters, copied as is")
print(f"  {total:.1f} MB in maps/embedded/")
