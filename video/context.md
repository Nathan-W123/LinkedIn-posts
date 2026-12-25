# video/

Turns trajectories into the 1080x1350, 30 fps LinkedIn video. CPU only (numba, cv2, ffmpeg, pdflatex, pdftocairo, Inter fonts).

| File | Job |
|---|---|
| engine.py | Renderer: Camera, look_two, orbit, Frame (stars, sphere, tracks, dot, finish), render_video |
| add_text.py | Typesets text.json into layers/ and composites it (TextOverlay.apply, or --video in out) |
| text.json | ALL on-screen text and timing |
| demo.py | Three stills from MADE-UP paths, only to check the look: `python3 demo.py 0.5` -> stills/ |
| test_engine.py | Numeric checks and timings, about 30 s: `python3 test_engine.py` |
| scene.py | Loads results into the frame that turns with the Moon |
| paint.py | One picture: bodies, path, fan, pull arrows, ship |
| render.py | THE VIDEO: camera and clock per beat. `python3 render.py`, or `--still 0 6 11` |
| apollo13_return.mp4 | Short LinkedIn cut, 23.9 s |
| reel.py | THE REEL: 1080x1920, 60.4 s. One function per shot; cut times in CUTS. `python3 reel.py`, or `--still 1 8 --sheet x.png` |
| reel_text.py, reel_text.json | Headline, word captions, equations (one centred block) |
| reel_beats.json, audio/mix.mp3 | Soundtrack and its timeline, copied from the private artifact "Reels soundtracks" (version 1798233454-6210). Voice: Kokoro am_adam. Music: CC0. Do not stretch it |
| make_reel.sh | Extra paths, render, sound, 4:5 crop |
| layers/, chunks/, stills/ | Cached text layers, finished video chunks, test pictures. Safe to delete |

Inputs: ../data/textures/ (see SOURCES.md), text.json, simulation output from ../results/.
Output: the MP4. Nothing else in the repo depends on this folder.

## Rules
- Units km, float64. Bodies and paths are at true relative scale. Only line width, dots, stars and glow are in pixels.
- Draw order: stars, all spheres, then tracks and dots, then finish(). sphere() after tracks() raises an error.
- The camera matrix rows are right, up, forward. sphere() needs an inertial->body matrix: body_matrix(pole, prime).
- One tracks() call is one light layer: put the whole fan in one call, highlights in later calls.
- stars() assumes scene axes = J2000 equatorial. Otherwise pass rot = matrix J2000 -> scene.
- Text raises an error if a sentence has a digit outside "Apollo 13". Keep the block off the subject: its shade darkens what is behind.
- render_video reuses finished chunks by tag. Use tag=file_tag(files...) so edits force a new render.

## Gotchas
- Pull arrows: true directions, length = square root of the true pull. Moon's point of glow in wide shots is not to scale.
- After the fan reaches Earth, red and blue are dimmed and the 19 safe paths are painted on top in flat gold (no added light), each ending in a dot at entry. Clock speed changes between beats.
- Kernels are single-threaded; speed comes from 2 worker processes. First call compiles for about 15 s, then cached.
- Never compile the kernels with full fastmath: it breaks the NaN test that separates tracks.
- The ffmpeg on the build machine is a wrapper that swaps `medium crf 16` for `veryfast crf 13`, and says so.
- Craters shade at the terminator from real heights, but do not cast shadows. The Earth cloud map is not 1970 weather.
