# video/
Turns moonsim snapshots into two videos: a 23 s short cut (1080x1350) and a 60 s Reel with voiceover (1080x1920).

| File | Job |
|---|---|
| splat.cpp, Makefile | `libsplat.so`, front-to-back kernel splatting, called through ctypes |
| render.py | snapshots, colours and drawing for both videos; camera table of the short cut |
| text.json, add_text.py | short cut: text, equations, MP4 or contact sheet |
| reel.py | Reel: shot table, cutaways and colour modes |
| reel_beats.json | Reel: timeline of voice, captions and sound cues (made with the soundtrack) |
| reel_text.json, reel_text.py | Reel: headline, equations, captions, audio, 4:5 crop |

**In:** a folder of `snap_*.bin`; for the Reel also `audio/mix.mp3` (narration, CC0 music and effects, 60.4 s), made outside this repo together with `reel_beats.json`; the line at 42.6 s was re-recorded later as "When simulated". Both must come from the same soundtrack version.
**Out:** `runs/frames_<name>/`, `runs/frames_reel/`, `layers/`, the MP4 files.

    make -C video
    python3 video/render.py runs/<name>/impact --frames 0:330          # chunks; written frames are skipped
    python3 video/add_text.py runs/frames_<name> video.mp4             # --sheet: contact sheet
    python3 video/reel.py runs/<name>/impact --frames 0:900
    python3 video/reel_text.py runs/frames_reel runs/reel              # reel.mp4 and reel_4x5.mp4

Colour modes: glow = internal energy; cores = iron in steel blue, Theia's iron nearly white after the hit;
pressure = squeezed more than in the calm planet; origin = blue Earth, orange Theia.

Gotchas
- The shot times in `reel.py` are typed in by hand. A new soundtrack means moving them too.
- In the origin shot of the ring every Theia particle is drawn 1.8 times brighter (`THEIA_GAIN`).
- After changing a camera table or colours, delete the old frames: existing ones are skipped.
- Sizes scale with the smoothing length in the first snapshot, so keep that snapshot in the folder.
- `"band": true` in `reel_text.json` darkens the picture behind that equation and its captions.
- The star field is the only thing on screen that is not from the run.
- The pressure equation leaves out the artificial viscosity. R in the orbit condition is the planet's equator.
- Needs numpy, scipy, opencv, matplotlib, Pillow, ffmpeg and the Inter font.

Depends on: `src/moonio.py`. Used by: `rebuild.sh` (the Reel only when the soundtrack is there).
