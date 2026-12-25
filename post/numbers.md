# Where every number in the post comes from
| Caption says | Value | From |
|---|---|---|
| 256 runs, 19 safe, 102 missed | also 109 too steep, 26 too shallow (would skip) | results/analysis.json `dispersion`; per run in dispersion.csv |
| 1970 Mission Report; burns as radioed | | data/SOURCES.md |
| Without the Sun, too steep | -9.30 deg (limit -7.40) | analysis.json `sensitivity.no_sun` |
| 1% and 1 deg errors | 1-sigma, direction per axis | results/dispersion.cfg |
| 47 hours before the flyby | 77.36 h - 30.68 h = 46.7 h | mission.py, baseline.json |
| Passes at 238 to 271 km (record 254) | 95% range when the last printed digits are redrawn; 254.4 km as printed; nothing fitted, but the latitude reading matters (466 km the other way, see data/SOURCES.md) | analysis.json `perilune_rounding_spread_km`, baseline.json `B_free_return_as_radioed` |
| Ten times smaller errors, 160 of 256 | | analysis.json `dispersion_tight` |
| 0.12 m/s trim, the only fit | 0.119 m/s | baseline.json `nominal.speed_up_trim_norm_ms` |
| 4% too strong or weak still works | limits +5.2% / -4.6%, measured from the trimmed path. Untrimmed, 4% weak gives -7.59 deg, outside | analysis.json `size_only` |
| Quarter of a degree misses | 0.238 deg, worst direction, 1.09 m/s of 262.6 m/s, also measured from the trimmed path. As radioed, without the trim, the figure is 0.264 deg | analysis.json `pointing_only_worst_plane` |
| "no entry" after that burn | perigee 80.6 nmi documented; 72.9 nmi simulated | Mission Report Table 4-III; baseline.json `D_speed_up_as_flown` |
| Two later corrections | 105:18:28 and 137:39:51 | Mission Report Table 4-III |

Fitted: only a 0.12 m/s trim on the 262.6 m/s speed-up burn, so the planned path meets NASA's -6.5 deg target. Without it: -6.85 deg, still inside the corridor.
With errors a tenth as large (dispersion_tight): 160 safe, 45 steep, 45 shallow, 6 miss.
The drawn path round the Moon is the hour-79 state run backwards; it passes at 264.9 km and stays within about 60 km of the 254.4 km path from hour 61 to 78.

# Reel and Instagram caption
| Says | Value | From |
|---|---|---|
| Two hundred thousand miles from home | 205,000 statute miles above the surface at hour 55:55 | coast of the hour-30 row (experiments/baseline.py) |
| About a hundred and sixty miles up | 254 km = 158 miles (238 to 271 km = 148 to 169) | baseline.json, analysis.json |
| Two hours later | closest approach 77:21, burn 79:27:39 | baseline.json, mission.py |
| 256 burns, nineteen gold | 19 safe; 109 steep; 26 skip; 102 miss | analysis.json `dispersion` |
| The real one wasn't gold yet | path as flown: low point 135 km simulated, 80.6 nmi (149 km) documented, "no entry" | baseline.json, Mission Report Table 4-III |
| Correct twice more | 105:18:28 and 137:39:51 | Mission Report Table 4-II |
| Four days after the explosion | 13 to 17 April by US date; 87.0 hours, or 3.6 days, by the clock | Mission Report event times |

Reel picture notes: the blue path in the corridor shot is the flown burn; in between, paths start from states interpolated between that coast and NASA's post-correction row.
The line slides with the first correction. The second moved the low point by under 1 km, so it shows only as a pulse of the ship's light.
Pull arrows: true directions, length = square root of the pull, capped near the Moon; not to scale. "Skips off" is assumed below the shallow limit; no atmosphere is modelled.
