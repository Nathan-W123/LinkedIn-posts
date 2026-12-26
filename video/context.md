# video: the renderer and the shots

Own 3D renderer (moderngl on the CPU, no GPU needed). Each frame is the average of `--sub` sub-frames, each with its own
pixel offset, shutter time, light position and reflection/occlusion directions: that gives anti-aliasing, motion blur, soft
shadows and depth of field in one go.

| File | What |
|---|---|
| render.py | command line: `--look`, `--stills`, `--frames a:b` (b not included), `--scale`, `--sub`, `--shots module`, `--set exposure=1.2` |
| shots.py | the Reel, one function per shot; every time comes from ../audio/beats.json (`cut`, `cap`). Shots 16a, 16b, 17 and 1 share one clock, and 17 and 1 share one camera speed, which is what makes the loop seamless; `python3 video/shots.py` prints the event times (locks, flame lit/out, spin-ups) for the sound |
| farm.py | full render in restartable chunks with two workers: `python3 video/farm.py OUT` (again = resume), `--redo shot8,shot12` after a fix. Log and finish time in OUT/farm.log, result OUT/video.mp4. It works on a copy of the code; after an edit, --redo every shot the edit touches |
| demo.py | smallest working shots file; copy its pattern into shots.py (render.py loads `shots` and calls `at(t)`) |
| look.py | the approved looks: hero, tube, compressor, film, can, corkscrew. Start every shot from one of these |
| scene.py | Scene (parts, camera, lights, flows, fires), its defaults, Timeline (shots + captions + names + headline) |
| model.py | parts built from ../src/engine.json, materials, story steps, gas-path helpers, the big cooled blade |
| flow.py | Annulus / Lines (streaks of air), Fire (ray-marched flame) |
| anim.py | K (keyframes), path (smooth camera), spin (angle from a speed) |
| gl.py, shaders.py, mesh.py, text.py | renderer, GLSL, mesh builders, on-screen text (Inter, SIL Open Font License, from /usr/share/fonts/opentype/inter) |

Needs: moderngl with EGL, numpy, scipy, matplotlib, Pillow, ffmpeg.

## Writing a shot
Any value may be a constant or a function of t (seconds in the Reel).
- `parts=[(name pattern or tag, {...}), ...]`, later rules win. State: visible 0..1, offset (x,y,z m), accent 0..1 (amber), ghost 0..1
  (glass), glow 0..1 (hot metal), film 0..1 (cooling film, big blade only), grow, shadow, firelit. `look.only('c')` hides what a story step does not have yet.
- Names: tube*, hpc.r1..7, hpc.s1..7 (+ .disc), hpc.drum, hpc.shroud, hpt.s1, hpt.r1, lpt.*, lpc.*, fan.*, ogv, nacelle*, cowl*, liner.*, injector.*,
  combustor.*, shaft.hp.front, shaft.hp, shaft.lp, exhaust.*. Tags: rotor, stator, compressor, turbine, casing, combustor, step_a.. and engine.json row names.
- `spin=dict(lp=, hp=)` in radians. True ratio is 1 : 3.68, too fast to read; keep under half a blade spacing per frame.
- Scene globals: eye, target, roll, fov, focus, lens, shutter, dim (everything that is not amber), key, env, exposure, bg, lights; defaults in scene.py.
- Give fire lights, shadow_center and shadow_radius to match what is in view.

- Anything whose speed changes: `travel=phase(rate, t0, t1)` for flows and fires, `spin=dict(hp=phase(...))` for shafts.
- Big blade: `drill` (holes on/off), `bend` (tip shift x, z between two radii), `film`, `glow`; `.lid` is the top that is cut off, `.passages` the inside.
- `Fire(smoke=1)` is grey smoke, `sector` keeps fire to one side, `reveal` on a flow shows how far the air has got.
- Equations: `(t0, t1, y, 'energy = (1/2) × air × speed^2')`; `(1/2)` is a stacked fraction, `^2` a raised 2.

## Rules that are easy to break
- Casings are cut from 158 to 360 degrees; the camera belongs near +z. Fire needs `sector` or it floats in front of the cut.
- Wall thickness is drawn thicker than real (WALL, liner). The big blade is 25 times life size.
- `alpha` of a flow and `density` of a fire can fade; changing `rate` or `speed` over time makes them jump: use Fire's `travel` instead.
- `edge=1` puts the amber accent on cut faces only. `Fire(wall=(r, x0, x1))` keeps flame inside a tube. `amber=[(t0, t1, word)]` in Timeline colours a caption word.
