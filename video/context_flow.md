# Flow visual (5 s beat: "The twist changes the wind, and the wind feeds the twist.")
**Visual only.** A real 2D flow simulation, but the deck's twist is prescribed: `a02(t)` from `results/span_run.csv`.
Nothing computed here drives the bridge model. Do not present its numbers as the bridge result.

Files
- `src/flow2d.cpp`: D2Q9 lattice Boltzmann (central-moment collision, Smagorinsky, moving interpolated bounce-back).
- `video/flow_render.py`: advects smoke with the saved velocity and draws the frames.
- `experiments/run_flow.sh [all|sim|static|check|render]`: everything; heavy steps take `flock /tmp/heavy.lock`.
- In: `results/span_run.csv`. Out: `video/flow_frames/%05d.png` (150, 1080x1350, 30 fps),
  `results/flow_twist.csv`, `results/flow_static.csv` (loads, 120 Hz), `results/flow_check.json`.
- Scratch: `build/flow/final.bin` (1 GB velocity snapshots, git-ignored; `render` needs it, `sim` recreates it).

Setup: window t = 93-113 s at 4x real time, run-in from t = 78 s. 1265 x 817 cells, 40 per girder depth.
U = 18.8 m/s, U/(fB) = 8.0. Wind left to right; windward edge = left; positive twist = left edge up.

What is drawn: pale smoke sheets enter with the wind (strength varies slowly in time so they show movement);
amber smoke is released at the windward girder's surface. Darker patches = strong spin. Deck drawn as simulated.

Honest limits
- Re on depth is 5,000; the real bridge was about 3 million. 2D only, smooth uniform wind, no railing or road detail.
- Walls are 0.305 m thick (5 cells) so the grid can resolve them; the real plates were far thinner.
- Still deck: Strouhal 0.113 from the moment, 0.124 wake probe, 0.094 lift; published 0.11. Lift is dominated by
  slow drift, so its peak is weak evidence. Only 33 s analysed, so St is resolved to about 0.004 at best.
- Work by the air on the twist is positive in all 5 full cycles, but only about 35-60 % of what the bridge model has
  (1.6, 1.4, 3.4, 3.9, 4.3 kJ/m). Nothing was tuned. Supports the sign, not the size.
- One large vortex per half-cycle is clearest late in the window; smaller ones form alongside it.

Gotchas
- Re-render after any change to `span_run.csv` needs `sim` first. `a02` is found by column name.
- The tracers are faded out over the top 24-36 % of the frame (cosmetic, for the text). Frame speed-up is set by `SPEED`.
