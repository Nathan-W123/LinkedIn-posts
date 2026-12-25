# spinning-black-hole

Traces light around a spinning (Kerr) black hole and renders a 24 s vertical video.
Units: G = c = M = 1. Spin axis is +z, camera sits at azimuth 0 looking at the hole.

Rebuild everything: `pip install -r requirements.txt && make all`  (about 1.5 to 2 hours on 2 cores, nearly all video)

| Folder | What is in it |
|---|---|
| `src/` | C++ ray core, ray maps, disk physics |
| `tests/` | quick physics checks, `make test` |
| `experiments/` | full validation run |
| `results/` | validation numbers, shadow edge points, contact sheet |
| `video/` | shading, scenes, on-screen text, MP4 |
| `post/` | caption, first comment, source of every number |
| `.claude/goatedbackendloop/` | plan, decisions, lessons |

Flow: `src/geodesic.cpp` -> `src/raymap.cpp` -> `build/libkerr.so` -> `src/raymap.py` -> `video/shade.py` -> `video/render.py` -> MP4.

Gotchas
- Needs g++ with OpenMP, ffmpeg, pdflatex and pdftoppm (equations).
- `-march=native`: rebuild on each machine.
- Light is traced as if the scene froze while it travels, so gas motion has no light-delay effects.
- Which parts are artistic is listed at the top of `video/shade.py`.
