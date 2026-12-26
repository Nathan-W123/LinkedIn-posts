# Where every number in the post comes from
Runs: `python3 experiments/validate.py` -> `results/validation.json` (V below). Sources: `data/SOURCES.md`.

| Claim | Value | From |
|---|---|---|
| Wind in 1940 | 42 mph (18.8 m/s) | aapt, starossek2021 |
| Half a degree passes 35 in two minutes | 121 s | V growth_at_42mph.half_to_35deg_s. Half a degree is my starting value, not a measurement. With other published inputs it takes 2 to 10 minutes |
| Vertical waves 35.6 per minute | eight-segment wave | V vertical_modes. From cable sag, weight and girder stiffness, not fitted |
| Witnesses counted 36 | 8 to 9 segments, 36 per minute, morning of 7 Nov | aapt (structuremag prints 36 to 38). My nine-segment wave gives 41.2, so the match holds for eight |
| Twist starts growing at 24 mph | 23.5 mph (10.5 m/s) | V critical_speed.main_mph |
| Published studies hit the same gap | 12.8 m/s (Starossek), about 12.5 m/s (Liu), 8 to 9 m/s (JFM 2022) against 18.8 observed | starossek2021, liu_iawe, jfm2022 |
| Vortices about once a second | 0.85 per second | V vortex_only.at_42mph.f_shed_Hz; the literature rounds to 1 Hz |
| Each twist took five seconds | 0.20 Hz | aapt, starossek2021 |
| Less than a tenth of a degree from vortices alone | 0.065 deg | V vortex_only, with moment coefficient 0.2 (sine amplitude, my assumption). The still-deck 2D flow gives about 0.16; 0.3 would still give under 0.1 deg. Reaching 35 deg would need 108, over 500 times more |
| 4x faster | 4 simulated seconds per video second | video/shots.json, video/flow_render.py |

Range, not in the caption: published inputs move the critical speed from 21 to 38 mph (V critical_speed.range_mph). All stay below 42.

On screen, the last equation is the twist-only damping, -2.1 % at 42 mph. The motion in the video comes from the coupled model, -2.9 % (V growth_at_42mph): the small vertical motion that follows the twist adds the rest.

## The Reel: what the voice says
| Line | From |
|---|---|
| November 7, 1940; twisting from around ten; in the water an hour later | aapt: torsion began about 10 a.m., centre span fell at 11:10 a.m. |
| Four months old | opened 1 July 1940 (aapt, wsdot) |
| People already called it Galloping Gertie; the road bounced | wsdot; aapt: only vertical waves were seen before 7 November |
| Designed for 120 miles an hour | structuremag, "Revisiting the Galloping Gertie" |
| Forty-two that morning | aapt, starossek2021 (18.8 m/s) |
| Textbooks blamed resonance | billah1991 surveyed textbooks that do |
| The wind pulsed about once a second, each twist took five | 0.85 Hz: V vortex_only; 0.20 Hz: aapt. Beat 6 shows both in real time |
| The air twisted the deck even more | V growth_at_42mph; results/flow_check.json (air does positive work every cycle) |
| More energy in than the bridge could lose | results/span_run.csv: over one cycle from t = 90 s the wind puts in 2.2 MJ and damping takes out 0.5 MJ |
| Big bridges get tested in a wind tunnel | wsdot: the 1950 replacement was tested as a 1:50 model; standard practice since |

Scenes: beat 8 jumps ahead inside each run (no wind: 0, 150, 350 s; 42 mph: 76, 91, 111 s). Beat 5 is a push at exactly the twist frequency, which in the model needs about 10 mph of wind, not 42. Its strength (coefficient 0.2) is assumed. The arcs are drawn; only their timing is computed.

Sea clock: the water is scenery and runs in real time, while the bridge runs at 4x (beat 6: real time).

