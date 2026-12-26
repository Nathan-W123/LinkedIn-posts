# video: the renderer and the shots

Own 3D renderer (moderngl on the CPU, no GPU needed). Each frame is the average of `--sub` sub-frames, each with its own
pixel offset, shutter time, light position and reflection/occlusion directions: that gives anti-aliasing, motion blur, soft
shadows and depth of field in one go.

| File | What |
|---|---|
| render.py | command line: `--look`, `--stills`, `--frames a:b` (b not included), `--scale`, `--sub`, `--shots module`, `--set exposure=1.2` |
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

## Rules that are easy to break
- Casings are cut from 158 to 360 degrees; the camera belongs near +z. Fire needs `sector` or it floats in front of the cut.
- Wall thickness is drawn thicker than real (WALL, liner). The big blade is 25 times life size.
- `alpha` of a flow and `density` of a fire can fade; changing `rate` or `speed` over time makes them jump: use Fire's `travel` instead.
- Render full quality as two processes with LP_NUM_THREADS=1, cut at shot changes, then join the files with ffmpeg concat.
