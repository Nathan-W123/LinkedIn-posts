# video/ - turns results into the MP4
| File | Job |
|---|---|
| scene.py | city, road, barriers, yachts, trees -> build/scene.bin |
| car_model.py | generic open-wheel car mesh |
| shots.py | camera moves plus logged car state and iteration per frame -> build/frames.bin |
| render.cpp | C++ ray tracer: scene.bin + results/iterations.bin + frames.bin -> raw frames |
| render.sh | resumable render in 45-frame chunks |
| reel.py | the 60.4 s Reel: 14 shots timed to audio/beats.json -> build/reel_frames.bin |
| reel_text.py, reel_text.json | Reel headline, word captions, equations, soundtrack, and the 4:5 crop |
| audio/ | ready-made soundtrack and its timeline |
| text.json, add_text.py, layers/ | all on-screen text, drawn once and burned in |

Run: `make video` (short cut, about 50 minutes on 2 cores) or `make reel` (about 4 hours). One still: `still()` in shots.py.
Needs: numpy, scipy, shapely, mapbox_earcut, opencv, Pillow, ffmpeg, pdflatex, pdftoppm, the Inter font.
Not data: yachts, trees, street lamps, lit windows, hill lights, untagged building heights. Buildings are cut away over the road
(the tunnel) and lowered around the hairpin so the line stays visible.
A clean copy needs `make lap` first: results/iterations.bin is not in the public repo.
Gotchas: street lamps closer than about 28 m to the camera fade out, so they do not flash past it. Delete build/chunks after any change, finished chunks are reused. The line colors in render.cpp speedColor()
and the key in add_text.py must match. Frame layout in shots.py pack() must match struct Frame in render.cpp.
