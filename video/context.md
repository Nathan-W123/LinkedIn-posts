# video/ - turns results into the MP4
| File | Job |
|---|---|
| scene.py | city, road, barriers, yachts, trees -> build/scene.bin |
| car_model.py | generic open-wheel car mesh |
| shots.py | camera moves plus logged car state and iteration per frame -> build/frames.bin |
| render.cpp | C++ ray tracer: scene.bin + results/iterations.bin + frames.bin -> raw frames |
| render.sh | resumable render in 45-frame chunks |
| text.json, add_text.py, layers/ | all on-screen text, drawn once and burned in |

Run: `make video` (about 50 minutes on 2 cores). One still: `still()` in shots.py.
Needs: numpy, scipy, shapely, mapbox_earcut, opencv, Pillow, ffmpeg, pdflatex, pdftoppm, the Inter font.
Not data: yachts, trees, lit windows, hill lights, untagged building heights. Buildings are cut away over the road
(the tunnel) and lowered around the hairpin so the line stays visible.
Gotchas: delete build/chunks after any change, finished chunks are reused. The line colors in render.cpp speedColor()
and the key in add_text.py must match. Frame layout in shots.py pack() must match struct Frame in render.cpp.
