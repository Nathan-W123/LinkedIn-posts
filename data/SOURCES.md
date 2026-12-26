# Sources and licenses

## Track and scenery
| Input | Source | License |
|---|---|---|
| Centerline, buildings, coastline, piers | OpenStreetMap (relation 148194), via the Overpass API, 2026-12-25 | ODbL 1.0. Credit "© OpenStreetMap contributors" wherever the video is shown |
| Cross-check centerline | github.com/bacinger/f1-circuits, mc-1929.geojson | MIT (raw/bacinger_LICENSE.md) |
| Terrain shape (scenery only) | Mapzen/AWS Terrain Tiles, Terrarium zoom 15, EU-DEM | Contains EU-DEM data, Copernicus programme, European Union |
| Official length 3.337 km | formula1.com circuit guide | fact |
| Height range 42 m | formula1.com "Highs and lows", 2016 | fact |

All raw files are in data/raw/ (list, addresses and licenses in data/raw/context.md). The OpenStreetMap extract is a
database under ODbL: share it, or anything made from it as a database, under the same license.

OpenStreetMap was chosen over the bacinger file for the line because it has denser points: the bacinger tunnel is
drawn with a few straight chords.
OSM has a 38 m hole in the relation near the top of Avenue d'Ostende; it is bridged with a straight segment.

Road widths are not surveyed. They come from published descriptions, joined smoothly, and are an ASSUMPTION at any
exact spot: about 12 m at start/finish, about 8 m at Tabac, 8.87 m at Portier (kymillman.com, "Why overtaking is
nearly impossible at the Monaco Grand Prix"); 9-10 m for most of the lap, about 7 m between the pool and Rascasse
(driven.site, "How can the Monaco Grand Prix be fixed?"). We use 7.5 m for that last stretch and 8 m at the hairpin.

## Car (data/car.json, frozen before the first lap)
| Parameter | Value | Source |
|---|---|---|
| Mass | 768 kg | 2026 FIA minimum with driver, no fuel (formula1.com, "12 rule changes") |
| Power unit | 750 kW | 400 kW engine + 350 kW electric (global.honda, 2026 regulations overview) |
| Driveline efficiency | 0.85 | Maya HTT, "Chasing 400 km/h", assumes 15% losses |
| ClA, CdA | 2.18, 0.88 m2 | Maya HTT CFD of a simplified 2026 car, cornering mode |
| Air density, Crr | 1.225 kg/m3, 0.012 | Maya HTT, same page |
| Peak tire friction vs load | mu_x 1.75 to 1.40, mu_y 1.80 to 1.45 at 2 to 6 kN | Perantoni and Limebeer 2014, Table 3 (doi 10.1080/00423114.2014.889315) |
| Wheelbase, axle, pressure center, CG height | 3.4, 1.8, 1.9, 0.3 m | Perantoni and Limebeer 2014, Table 4 |
| Car width | 1.9 m | 2026 FIA maximum (silverstone.co.uk) |
| Wall margin | 0.10 m | ASSUMPTION |

Alternative aero for the sensitivity run: Cd 0.9, Cl 3.0, A 1.5 m2 (ClA 4.5, CdA 1.35), Perantoni and Limebeer 2014, Table 4.

## Real lap
2026 Monaco pole: 1:12.051, FIA final qualifying classification, document 63, 6 June 2026
(fia.com/system/files/decision-document/2026_monaco_grand_prix_-_final_qualifying_classification.pdf).
