"""The elevation frame, for the isometric block in Figure 5.

Every other frame on this page is a classified image: it says what is at a
pixel, not how high it is. The block figure needs the second thing, because
the surface it drapes the land cover on has to have the Blue Ridge in it.

NASADEM, over the same window and projection as every other frame, so it
registers pixel for pixel with the cover rasters that sit on top of it. It is
written as a 16-bit grayscale PNG: 8 bits quantizes Virginia's 0-1746 m range
into 7-meter steps, and at this scale that terraces the Piedmont into visible
contour bands.
"""
import pathlib
import sys

import ee

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vvn_common as C

print("Earth Engine:", C.EE_PROJECT, f"({C.initialize_earth_engine()})", flush=True)

dem = ee.Image("NASA/NASADEM_HGT/001").select("elevation")
counties = C.counties_fc()
# clamped and scaled to the full 16-bit range; the floor is sea level and the
# ceiling is Mount Rogers at 1746 m, so nothing in Virginia clips
VMIN, VMAX = 0, 1800
scaled = (dem.clamp(VMIN, VMAX).unitScale(VMIN, VMAX).multiply(65535)
          .toUint16().clipToCollection(counties))

path = C.render(scaled.visualize(min=0, max=65535, palette=["000000", "FFFFFF"]),
                "m8_dem", {"v": 1, "src": "NASADEM", "min": VMIN, "max": VMAX})
print(f"wrote {path.name}  (elevation {VMIN}-{VMAX} m across the full gray range)")
