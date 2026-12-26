# video: the Reel's picture

**Does:** renders the 21 shots of `story/shots.md` in Blender (Cycles, CPU) and adds text.

| File | Role |
|---|---|
| `scene.py` | builds the watch once from `src/geometry.py`; materials, lights, swings, case; `Scene.apply(pose)` only moves things |
| `shots.py` | every shot as `pose(v)`, v = video seconds; motion comes from `src/motion.py` |
| `render.py` | `--frames 0-1892 --res 1080 1920 --samples 6 --out DIR`; skips frames that exist; `--part i/n` renders every n-th frame |
| `compose.py` | headline, captions, part names, vignette, bloom, encode: `python compose.py video DIR mix.mp3 out.mp4` |
| `sheet.py` | two stills a shot into `stills/`: `render.py --times $(python sheet.py --times)`, then `python sheet.py DIR` |
| `check.py` | sync times, overlaps in the escapement, loop, seconds hand (no rendering, about 20 s) |

**Good to know**
- Run `check.py` after any change to `shots.py`. Captions and headline are read from `audio/beats.json`; part names and cuts are typed in `compose.py` and `shots.py`.
- Object colour carries the look of a part: R arriving orange, G dimmed, B glowing.
- Lights turn with the camera. The light `inner` only touches the works, through the dial openings.
- Shots 12, 14 and 15 compress the 80 s decay and show 1.35 swings a second; the fork follows through the real contact table.
- Frames go to a scratch folder, never here. Font: Inter (SIL Open Font License).
