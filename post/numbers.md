# Where every number comes from

| Number | Where used | Source |
|---|---|---|
| 1,501 steps | caption | results/summary.json `iterations` |
| 95.3 s, middle of the road | caption | summary.json `lap_time_start_center_s` 95.301 |
| 77.1 s, fastest line | caption | summary.json `lap_time_final_s` 77.116 (solver accuracy about 0.1 s) |
| about 93 s, shortest way | caption | summary.json `comparison_lines.shortest_path` 93.267 (91 to 93 s depending on solver settings) |
| 72.051 s, 2026 pole | caption | FIA final qualifying classification, doc 63, 6 June 2026 (data/SOURCES.md) |
| 7% slower | caption | summary.json `gap_to_pole_pct` 7.03 |
| six starts within 0.06 s | caption | summary.json `multi_start.lap_time_spread_s` 0.053 |
| 72.9 s with older published aero | first comment | summary.json `sensitivity_reoptimised.perantoni_aero` 72.894 |
| half a metre of width, about 0.7 s | first comment | summary.json `road_width_plus_0.5m` -0.70, `minus` +0.78 |
| four hundredths of a second | Reel voice, Instagram | 0.043 s, FIA qualifying report, 6 June 2026 (fia.com) |
| twenty-three seconds off the pace | Reel voice | 95.301 - 72.051 = 23.25 s |
| fifteen hundred times | Reel voice, Instagram | summary.json `iterations` 1501 |
| seventy-seven, seventy-two, "that last five" | Reel voice | 77.116 and 72.051, gap 5.07 s |

Claims without a number
- "That last five is the car, the track, and the human being" (Reel voice): the car and the track are supported by the
  sensitivity runs (aero 4.2 s, half a metre of road 0.7 s, 5% grip 2 s). The human part is NOT measured. The Instagram
  caption says the gap is mostly estimates of the car and the road.
- "Go in wide. Clip the inside. Let it run." is shown at Sainte Devote: the final line is at 100% of the outside limit
  before the corner, 97% of the inside limit at the apex, and 100% outside after it (results/lap.csv, s = 210, 250, 290 m).
- "Go faster ... more grip": the solid ring is the friction limit at the car's speed, the dashed ring the limit at rest.
- "The shortest way around": minimum path length inside the same limits, then driven at the car's limit (src/objective.hpp, goal=length).
- "Its own saved steps": the video draws results/iterations.bin. Between two saved steps it blends linearly.
- "No driving data": the only inputs are data/processed/track.csv and data/car.json.
- "Entering wide and clipping the inside": see results/lap.csv `offset` through Mirabeau, the hairpin and Portier.
- The car in the video moves in real time at true size. In the grip shot it drives the first line (step 0). The ring and the arrow are the friction limit and the tire force, drawn at 0.29 m per m/s2.
- On the end card a light runs the finished lap 23 times faster than real time.
