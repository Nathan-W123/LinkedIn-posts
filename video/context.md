# video: the picture

Real-time style 3D (three.js in headless Chromium, software GL), driven only by `../src/machine.py` and `../audio/`.

- `scene.py`: builds every solid (distance fields, rounded edges) into `$SEWING_BUILD/parts` (default `build/`). About 30 s.
- `scene.js`, `page.html`: materials, lights, thread tubes, cloth, soft shadows, 8 accumulated passes per frame (anti-aliasing, motion blur), tone map, left-right mirror.
- `shots.py`: the 18 shots: shaft angle against time, camera, light, what is shown. Cuts come from `beats.json`; shots 17-18 follow `rhythm.json`.
- `render.py`: frames without text. Resumable; `--stills`, `--shots 7,10`, `--list 52,399`, `--scale .5`, `--passes 7`, `--workers 1`, `--force`.
- `text.py`: headline, captions with part names in orange, from `beats.json`, drawn after the mirror (no re-render needed).
- `assemble.py`: frames + mix -> reel.mp4, reel_4x5.mp4, preview.mp4. Second voice, after its recording exists: same frames, `BEATS=audio/beats-jam.json python3 video/assemble.py build/frames MIX_JAM build/out-jam`.
- `clearance.py`: thread-to-solid distances as drawn, whole video.
- `fonts/`: Inter Display ExtraBold (SIL Open Font Licence). `requirements.txt`: pinned Python packages.

Rebuild from the repo root (about 3 h on 2 CPU cores, no GPU, two render processes: `--workers`; MIX is the soundtrack, which is not in the repo):

    pip install -r video/requirements.txt && playwright install chromium && python3 video/render.py --out build/frames && python3 video/assemble.py build/frames MIX build/out

The first run builds the solids into `build/parts` and installs `three@0.188.0` with npm into `build/npm` (needs node; or set `THREE_DIR` to a folder with three.module.js). `SEWING_BUILD` moves the build folder. ffmpeg must be on the path.
All times come from beats.json and rhythm.json; after new words, copy both and re-render. After editing `scene.py`, delete `build/parts`.

Not from the model: hand sewing (2), thread route (3), hole sliding to the tip (4), loop slipping out with no bobbin (8), the one big loose loop and the slack arc on the cloth (11, 12), ghost of the straight needle (15).
Drawn for clarity: threads 0.38-0.54 mm thick in close-ups, up to 1.6 mm above the needle in wide shots (real 0.24); needle 1.8x thicker in shots 1, 17, 18; the leg behind the bobbin case shows through it; guide on the arm 5 mm further forward so the lever clears the thread; bobbin lead leaves the case beside the stop finger.
Passes per frame are raised where parts move fast (`quality` in shots.py: shot 17 up to 32, full shutter). `fade` darkens a soft patch behind the headline in shot 1 while the close view is behind it.
