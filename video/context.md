# video: the Reel's picture

**Does:** renders the 21 shots of `story/shots.md` in Blender (Cycles, CPU) and adds text.

| File | Role |
|---|---|
| `scene.py` | builds the watch once from `src/geometry.py`; materials, lights, swings, case; `Scene.apply(pose)` only moves things |
| `shots.py` | every shot as `pose(v)`, v = video seconds; motion comes from `src/motion.py` |
| `render.py` | `--frames 0-1928 --out DIR`, by default 810x1440 with 3 samples (the final setting); skips frames that exist; `--part i/n` renders every n-th frame |
| `compose.py` | enlarges to 1080x1920 (Lanczos, light sharpening), then headline, captions, part names, vignette, bloom, encode: `python compose.py video DIR mix.mp3 out.mp4` (`--first --last --step --size` for tests) |
| `sheet.py` | two stills a shot into `stills/`: `render.py --times $(python sheet.py --times)`, then `python sheet.py DIR` |
| `check.py` | sync times, overlaps in the escapement, loop, seconds hand (no rendering, about 20 s) |

**Good to know**
- Run `check.py` after any change to `shots.py`. Captions and headline are read from `audio/beats.json`; part names and cuts are typed in `compose.py` and `shots.py`.
- Object colour carries the look of a part: R arriving orange, G dimmed, B glowing.
- Lights turn with the camera. The light `inner` only touches the works, through the dial openings.
- Shots 12 and 14 show the balance alone in the same framing, metal hole against ruby. The decay is the model of `dynamics.free_decay`, dry friction scaled 0.35 to 0.12: 46.9 s against 82.4 s (1.76 times). Both are squeezed 16.7 times; 1.35 swings a second are shown.
- In shot 14 the fork drops in at the end of a swing, so the pin is out of its way. Shot 15 takes over the same swing and slows the first kick.
- Shots 16 to 21 are written in the first edit's time; `LATE` in `shots.py` shifts them.
- Orange goes through gold when it settles, otherwise it turns pink.
- `fit()` in `shots.py` finds the camera that puts given points inside a pixel box; `dx`, `dy` shift the picture without changing the view.
- Frames go to a scratch folder, never here. Font: Inter (SIL Open Font License).
