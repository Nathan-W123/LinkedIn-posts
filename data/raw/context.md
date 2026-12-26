# data/raw/ - inputs, included so the track and the scene rebuild offline
| File | What | License |
|---|---|---|
| osm_monaco.json | OpenStreetMap extract of 25 Dec 2026, trimmed to the elements and tags used here | ODbL 1.0, © OpenStreetMap contributors |
| overpass_query.txt | the query that made it (POST to any Overpass API server, field `data`) | |
| terr_15_X_Y.png | 16 terrain tiles, X 17058 to 17061, Y 11946 to 11949, from https://s3.amazonaws.com/elevation-tiles-prod/terrarium/15/X/Y.png | EU-DEM, Copernicus programme, European Union |
| bacinger_mc-1929.geojson | cross-check centerline from github.com/bacinger/f1-circuits | MIT, bacinger_LICENSE.md |

Read by ../build_track.py and video/scene.py. Never edit. A new Overpass download will differ, because the map changes.
