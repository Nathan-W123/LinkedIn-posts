# video

Two videos share the same shading: the 24 s short cut (LinkedIn) and the 60.4 s Reel (Instagram).

| File | Job |
|---|---|
| `shade.py` | ray map -> picture; all artistic choices are listed at the top |
| `render.py`, `text.json`, `add_text.py`, `layers/` | short cut: scenes, words, text layers |
| `reel.py` | Reel: shot list, frames, sound, 4:5 crop |
| `reel_text.py`, `reel_text.json` | Reel headline, word captions, equations |
| `audio/` | ready-made soundtrack and its timeline |
| `work/` | sky textures and finished frames (generated, not shipped) |

Run: `python3 video/render.py` (short), `python3 video/reel.py` then `python3 video/reel.py --finish` (Reel).
Previews: `--stills` on either one. One Reel shot: `--only 6`.
In: `build/libkerr.so`, `src/disk.py`, `src/critical.py`. Out: MP4s in this folder.

Gotchas
- Finished frames are reused. Delete `work/s1080` or `work/reel` after changing shading or shots. Text changes need no re-render.
- Steady views trace rays once; anything that moves the camera or the spin traces a new map per frame.
- Reel shot times are tied to `audio/beats.json`. If the soundtrack changes, check SHOTS in `reel.py` and the times in `reel_text.json`.
- The Reel's last frame runs into its first, so it loops.
- Fonts: Inter Display if installed, otherwise DejaVu Sans Bold.
