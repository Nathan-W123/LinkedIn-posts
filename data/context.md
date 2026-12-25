# data/ - track and car inputs
| File | Job |
|---|---|
| raw/ | untouched downloads: OpenStreetMap extract, bacinger cross-check line, terrain tiles, the Overpass query |
| build_track.py | OSM ways + published widths -> processed/track.csv (even 2 m spacing, normals, curvature, half width) |
| processed/track_info.json | length check, minimum radius, landmark positions |
| car.json | car parameters, FROZEN before the first lap |
| SOURCES.md | source and license of every input |

Run: `make track`. Used by src/, tests/ and video/scene.py.
Gotchas: widths and heights are published descriptions or estimates, not a survey. Heights are for scenery and one
sensitivity run. Changing track.csv invalidates results/.
