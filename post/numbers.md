# Where every number in the post comes from

| Claim | Value | Source |
|---|---|---|
| Particles | 200,000 | `results/summary.json`, particles |
| Impact angle, speed | 46 degrees, escape speed (9.05 km/s at contact) | `experiments/run_impact.sh`; arXiv:1608.08959 |
| Mars-sized body | 0.1375 Earth masses (Mars is 0.107) | `experiments/run_impact.sh`; arXiv:2311.00516 |
| 15 hours after contact | hour 16.2 of the run; contact is 1.0 hours in by construction | `results/summary.json`, hours |
| 1.7 Moon masses in orbit | 1.70 (1.76 with a second counting method; 1.33 if the closest approach must also clear the planet) | `results/summary.json`, disk_mass_* |
| 60% from the impactor | 0.605 | disk_impactor_fraction |
| 4% iron | 0.045 | disk_iron_fraction |
| Energy drifted 0.03% | largest change 0.027% of the starting total | energy_error_max |
| Clump heavier than the Moon | 3.2 Moons at hour 5, 3.8 at hour 6, linked particles | `results/clumps.txt` |
| 1.6 to 2.3 Moons in a small run | 20,000 particles at hour 13, same start and settings, without and with the pressure floor in `src/eos.hpp`: 1.56 and 2.27 Moons, iron 27% and 8% | two runs, not kept in the repo. Repeat by removing the line `if (Pc < 0) ...` |
| At least 10 million particles | arXiv:2210.01814, introduction | published |

## The Reel (voiceover and `instagram_caption.md`)

| Claim | Value | Source |
|---|---|---|
| Most of the ring came from Theia, about 60% | 60.5% at hour 16.2, 66% at hour 12 | `results/story_checks.txt` |
| Theia's iron sank onto Earth's core | 97% of it is in the planet; half of it sits within 3,260 km of the centre, just outside Earth's own core | `results/story_checks.txt`; radii from the last snapshot |
| Too fast to fall back | of the arm and spray outside the planet at hour 9, 60% is still outside at hour 16.2: 38% in orbit, 22% gone for good. The rest falls back | `results/story_checks.txt` |
| Rang like a bell | the core's half-mass radius swells and shrinks by about 1%, every 20 to 25 minutes | `results/story_checks.txt` |
| 1.7 times the Moon's mass | 1.70 | `results/summary.json` |
| Moon rocks almost match Earth | published, see Canup 2012, https://pmc.ncbi.nlm.nih.gov/articles/PMC6476314 | published |

The orbiting mass was still falling slowly when the run stopped: 1.86 Moons at hour 12.9, 1.69 at hour 15.9. Published disk masses are usually quoted after about 24 hours.
The angular momentum changed by at most 0.29%.
