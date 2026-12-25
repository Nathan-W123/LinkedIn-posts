# Textures used by video/engine.py

All maps are equirectangular, north up, longitude 0 in the middle. Checked on 2026-12-25.
NASA's own servers were not reachable from the build machine, so files came from public mirrors.

| File | What | Origin and credit | Licence | Obtained from | Change made |
|---|---|---|---|---|---|
| moon_color.jpg | 6144x3072 colour | CGI Moon Kit 2019, `lroc_color_poles_8k.tif`, https://svs.gsfc.nasa.gov/4720/ . Credit: NASA's Scientific Visualization Studio; LRO/LROC, NASA GSFC, Arizona State University | Public domain (NASA) | raw.githubusercontent.com CarlosEOL/Render-Engine `assets/moon/lroc.jpg` | resized from 8192x4096, JPEG q88 |
| moon_height.png | 2880x1440 heights, 16-bit, 2 m per step (0 = -10 km) | CGI Moon Kit, `ldem_16_uint.tif` (LOLA). Credit: NASA SVS; LRO/LOLA, NASA GSFC, MIT | Public domain (NASA) | same repo, `assets/moon/lola.png` | area average 2x2, divided by 4 |
| earth_color.jpg | 5400x2700 colour | Blue Marble Next Generation with bathymetry. Credit: NASA Earth Observatory, Reto Stockli (NASA GSFC) | Public domain (NASA) | PyPI `basemap_data` 2.0.0, `bmng.jpg` | none (sea colour evened out at load time) |
| earth_clouds.jpg | 2048x1024 clouds | Blue Marble 2002, `cloud_combined_2048.jpg`. Credit: NASA GSFC, image by Reto Stockli and Robert Simmon | Public domain (NASA) | raw.githubusercontent.com DannyMichaud/expanse-style-starship-shooter `assets/earth/` | grey JPEG q90 |
| stars.csv | 5044 stars to magnitude 6: RA, Dec (J2000 deg), V, B-V | d3-celestial `data/stars.6.json`, (c) 2015 Olaf Frohn; its star data come from XHIP, Anderson & Francis 2012, VizieR V/137D | BSD 3-clause, text in stars_LICENSE.txt (keep it) | raw.githubusercontent.com ofrohn/d3-celestial | GeoJSON to CSV |

Checks: the Moon colour map matches a second, separate mirror of `lroc_color_poles_2k.tif` (correlation 0.9997);
the heights match `ldem_4_uint.tif` (sha256 e6668bec27fc..., the value two other projects record for the NASA file), correlation 0.999.
The Earth and cloud maps were identified by name, size and look only.

Not real data: stars fainter than magnitude 6 are random (fixed seed); the clouds are a 2001-02 composite, not
the April 1970 weather; the Moon map's contrast is raised at load time.

## If these files are missing (for example in the GitHub copy)
The physics (run_all.sh) does not need them; only video/ does. To rebuild them:
| File | Download | Then |
|---|---|---|
| moon_color.jpg | https://raw.githubusercontent.com/CarlosEOL/Render-Engine/main/assets/moon/lroc.jpg | resize to 6144x3072 (area), JPEG quality 88 |
| moon_height.png | https://raw.githubusercontent.com/CarlosEOL/Render-Engine/main/assets/moon/lola.png | 2x2 area average, divide by 4, 16-bit PNG |
| earth_color.jpg | `pip download --no-deps basemap-data==2.0.0`, unzip the wheel, take bmng.jpg | rename |
| earth_clouds.jpg | https://raw.githubusercontent.com/DannyMichaud/expanse-style-starship-shooter/main/assets/earth/cloud_combined_2048.jpg | convert to grey, JPEG quality 90 |
| stars.csv | https://raw.githubusercontent.com/ofrohn/d3-celestial/master/data/stars.6.json | one row per star: RA (longitude, add 360 if negative), Dec, mag, bv; first line `# ra_deg_J2000,dec_deg_J2000,vmag,b_minus_v`, sorted by magnitude |
