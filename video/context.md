# video: pictures of the car engine film

**What it does.** Builds the engine in Blender (bpy, Cycles on CPU) from `src/engine.py`, poses it for any film
frame and puts the words and sound on top. `shots.state(frame)` holds the whole film: no frame needs another one.

**Key files**
- `parts.py`: every part as a mesh; `scene.py`: materials, light, camera, `pose(state)`
- `shots.py`: shot table (times come from `audio/beats.json`), cameras, crank angle, gas, puffs
- `render.py`: PNG frames, skips the ones already there; `text.py`: headline, captions, part names
- `assemble.py`: frames + mix.mp3 -> reel, 4:5 and preview; `contact.py`: stills and sheets
- `check_parts.py`: do meshes cut through each other; `check_motion.py`: frozen frames, flashes, cuts, loop

**Run** (from the repo root)
- `python3 video/render.py --scale 0.7 --spp 4 --out DIR` (about 6 s a frame on 2 cores)
- `python3 video/assemble.py DIR mix.mp3 OUT`

**Good to know.** 1 unit = 100 mm. The camera side is -Y: block cut at y = -28 mm, head at y = 0. The first tube is a
separate part with a thicker wall than the finished block. The spark plug stands in front of the cut (parts.PLUG), not
where src puts it, so that it can be seen. Object colour carries effects: R arriving, G dimmed, B heat.

**Depends on it.** Nothing; it reads `src/` and `audio/beats.json`.
