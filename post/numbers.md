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
