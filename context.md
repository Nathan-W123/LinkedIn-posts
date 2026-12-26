# Jet engine Reel

A 65 s vertical Reel that invents an airliner engine one problem at a time. A second cut uses the same picture with a Jamaican Patois voice. All geometry, flow and engine sounds come from one small model.

| Folder | What |
|---|---|
| src/ | the engine model, its checks and its sources |
| story/ | direction, script, hooks, shot list |
| audio/ | story.json (script and effects) and beats.json (the words), lock.json (the timing the frames were rendered to) |
| video/ | our own 3D renderer and the shots |
| post/ | captions and claim-by-claim sources |

Rebuild everything, from the repo root:

    ./rebuild.sh OUT_DIR            # silent main cut from the committed timeline, about 2.5 hours on 2 cores
    KIT=path/to/kit ./rebuild.sh OUT_DIR   # also remakes and adds the sound (the kit is private)
    TAKE=denzel.mp3 KIT=... ./rebuild.sh OUT_DIR   # and the Jamaican cut

Needs Python 3.13, `pip install moderngl numpy scipy matplotlib pillow soundfile`, ffmpeg, EGL (Mesa is enough, no GPU) and the Inter font. Audio and video files are never committed.
