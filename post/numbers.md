# Where every number comes from

M is the hole's mass in length units. Spin is a/M.

| Claim | Value | Source |
|---|---|---|
| 99.8% of the maximum spin | a = 0.998 M | `src/disk.py` A_MAX; Thorne 1974, ApJ 191, 507 |
| Gas stably orbits "almost five times closer" | 6 M to 1.237 M, ratio 4.85 (radius coordinate, not ruler distance) | `isco()`, checked in `results/validation.md`; Bardeen, Press & Teukolsky 1972, ApJ 178, 347 |
| Edge matches within one part in ten million of the width | worst of 720 points: 3.7e-7 M on a 9.108 M wide shadow = 4.1e-8 | `experiments/validate.py`, render tolerance 1e-6, 85 deg |
| Edge in the finished video, t = 15 s | median offset 0.0 px from a separately derived outline at the video's camera distance (r = 60) | independent review, 360 directions |
| Perfect circle without spin | worst of 540 points: 1.0e-7 M off 3*sqrt(3) M, 6 viewing angles | same |
| Light traced for every pixel | 1080 x 1350 rays per map, 9 per pixel on edges | `src/raymap.cpp` |

Not in the caption, useful in replies:

| Fact | Value | Source |
|---|---|---|
| Shadow shifts sideways at 85 deg | 2.435 M, 23% of its zero-spin width | `results/validation.md` |
| Shadow gets narrower | 12.4% | same |
| Second, independent integrator (Kerr-Schild coordinates) | 188 rays, same outcome for all; escape directions within 6e-6 rad away from the edge at render tolerance | same |
| Worst drift of a ray's constants, 800,000 rays | axis angular momentum 2.2e-7, Carter constant 2.2e-6 (scaled) | same |

Playback: gas scenes run at 13 M of hole time per second of video, the dust spokes at 10 M per second.
For a hole of 10 solar masses 1 M is about 49 microseconds; for the one in M87 it is about 9 hours.
