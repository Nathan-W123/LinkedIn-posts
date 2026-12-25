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

Claims without a number
- "The shortest way around": minimum path length inside the same limits, then driven at the car's limit (src/objective.hpp, goal=length).
- "Its own saved steps": the video draws results/iterations.bin. Between two saved steps it blends linearly.
- "No driving data": the only inputs are data/processed/track.csv and data/car.json.
- "Entering wide and clipping the inside": see results/lap.csv `offset` through Mirabeau, the hairpin and Portier.
- The car in the video moves in real time at true size. In the grip shot it drives the first line (step 0). The ring and the arrow are the friction limit and the tire force, drawn at 0.29 m per m/s2.
- On the end card a light runs the finished lap 23 times faster than real time.
