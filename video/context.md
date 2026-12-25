# video/
Turns moonsim snapshots into the LinkedIn video (1080x1350, 30 fps, 23 s, H.264, no audio).

## Files
- `render.py`: camera and time keyframes (`SHOTS`), colour ramp (`RAMP`), look settings, frame loop. No text.
- `splat.cpp`, `Makefile`: `libsplat.so`, front-to-back kernel splatting, called through ctypes.
- `text.json`: all on-screen text and equations with start and end seconds.
- `add_text.py`: draws `layers/block*.png`, burns them in, encodes the MP4 or makes a contact sheet.

## Inputs and outputs
- In: a folder of `snap_*.bin`, read with `src/moonio.py`.
- Out: `runs/frames_<name>/f0000.png` ... `f0689.png`, `layers/`, the MP4.

## Run (from the repo root)
    make -C video
    python3 video/render.py runs/<name>/impact --frames 0:330      # chunks; written frames are skipped
    python3 video/render.py runs/<name>/impact --frames 330:690
    python3 video/render.py runs/<name>/impact --at 0 12 --scale 0.5 --out /tmp/stills
    python3 video/add_text.py runs/frames_<name> sheet.png --sheet
    python3 video/add_text.py runs/frames_<name> video.mp4

## How the picture is made
- Colour comes only from internal energy u, brightness falls towards the limb, and shocked matter lights cool rock near it.
- Surface normals come from the particle density on a grid. The star field is the only thing not from the run.
- Particles with a large h become a short streak (motion during the frame) plus a faint mist.

## Gotchas
- After changing `SHOTS`, `RAMP` or the look, delete the old frames: existing ones are skipped.
- Sizes scale with h of undisturbed rock, read from the first snapshot, so keep that snapshot in the folder.
- `exp` drops after the impact because the whole planet is white-hot by then.
- The equations match `src/tree.cpp` (softened gravity) and `src/sph.cpp` (pressure force, viscosity left out).
- Needs numpy, scipy, opencv, matplotlib, Pillow, ffmpeg and the Inter font.

Used by: `post/` (the final MP4). Depends on: `src/moonio.py`.
