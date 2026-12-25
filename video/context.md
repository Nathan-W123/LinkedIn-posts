# video

| File | Job |
|---|---|
| `render.py` | scenes, spin ramps, frames, cross-fades, encode |
| `shade.py` | ray map -> picture; all artistic choices are listed at the top |
| `text.json` | every word and equation on screen |
| `add_text.py` | draws the text layers |
| `layers/` | text layers as transparent PNGs (generated) |
| `work/` | sky textures and finished frames (generated, not shipped) |

Run: `python3 video/render.py` (full), `--scale 0.5` (preview), `--stills` (contact sheet), `--only shadow` (one scene).
In: `build/libkerr.so`, `src/disk.py`. Out: `video/spinning-black-hole.mp4`, 1080x1350, 30 fps.

Gotchas
- Finished frames are reused. Delete `work/s1080` after changing shading or scenes. Text changes need no re-render.
- Steady scenes trace rays once; spin ramps trace a new map per frame.
- Fonts: Inter Display if installed, otherwise DejaVu Sans Bold.
