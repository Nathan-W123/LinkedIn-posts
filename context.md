# Jet engine Reel

A 65 s vertical Reel that invents an airliner engine one problem at a time. All geometry, flow and engine sounds come from one small model.

| Folder | What |
|---|---|
| src/ | the engine model, its checks and its sources |
| story/ | direction, script, hooks, shot list |
| audio/ | story.json (script and effects) and beats.json (the timeline) |
| video/ | our own 3D renderer and the shots |
| post/ | caption and claim-by-claim sources |

Rebuild everything, from the repo root:

    ./rebuild.sh OUT_DIR            # silent video from the committed beats.json, about 2 hours on 2 cores
    KIT=path/to/kit ./rebuild.sh OUT_DIR   # also remakes the soundtrack and adds it (the sound kit is private)

Needs Python 3.13, `pip install moderngl numpy scipy matplotlib pillow soundfile`, ffmpeg, EGL (Mesa is enough, no GPU) and the Inter font. Audio and video files are never committed.
