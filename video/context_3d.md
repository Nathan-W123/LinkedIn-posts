# 3D bridge render (video/)
Cinematic Blender (bpy, Cycles CPU) frames of the bridge, moved only by the span simulation at true scale. No text in the frames.

Files
- `scene.py`: whole scene. Geometry (deck, girders, towers, cables, hangers, bluffs, trees), materials, light, `pose(t)` = deform to sim time t.
- `env_maps.py`: numpy only. Painted storm sky, and `Sea` (FFT wind sea: slopes + whitecap foam at any time t).
- `shots.json`: per shot: `t0` (sim s), `speed` (sim s per video s), `frames`, camera pos/look/lens at start and end (linear move).
- `render.py`: `--shot A|A,B|all --frames a:b --scale s --samples n --step k --out DIR --force`. Skips frames that exist.
- `cache/`: generated sky and gust maps. `stills/`: first/last frame of each shot. `layers/preview_lowres.mp4`: 0.3 scale preview.

Input: `results/span_run.csv`, `data/params.cfg`. Output: `video/frames/<shot>/%05d.png`, 1080x1350, 30 fps.
Run: `flock /tmp/heavy.lock python3.13 video/render.py --shot all` (safe to stop and restart).

Motion rules
- Each deck slice is rigid: lift h, then rotation a. Hangers have fixed length, so cable points follow the deck edges. Side spans are static.
- Rows are linearly interpolated in time. No gain, no keyframes. Asking for a time past the end of the CSV raises an error.
- The sea is scenery. The short cut ran it on the sim clock; the Reel runs it in real time (sea0 in reel_shots.json).

Gotchas
- After changing sea_img, call update_tag(): without it Cycles keeps the first water picture of the process (this froze the sea in the 22 s cut).
- `--water-only DIR` redoes just the rows below the horizon on finished frames.
- Delete `cache/sky_*.hdr` after changing the sky code or `SUN_AZ`; they are only built when missing.
- Scrambling distance 0 + fixed seed: every pixel uses the same 8 samples. This removes grain and flicker, so there is no denoiser.
  Do not turn on glossy sampling or sun MIS: they bring back speckle. Sheen on steel and road is computed in the shader (`lit`).
- `lod()` hides stiffeners and thickens flange edges far away, and wires stay ~1 px wide. This is anti-shimmer only, motion is untouched.
- The bridge is not reflected in the water; towers get a soft dark streak. No motion blur (Cycles `velocity` attribute works, +30% time).
- Not exact: lamp posts, tower ornament, land, floor framing and colours are plausible, not from drawings.
- If you replace the CSV, check the `t0` of A: its first frame must sit on a positive a02 peak (windward edge up reads best from this side).
