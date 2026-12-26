# Sewing machine Reel

Invents a lockstitch sewing machine one problem at a time (65 s vertical video).

- src/: real mechanism and both thread paths, checks, sources
- story/: problem-and-fix chain, script, shot list
- audio/: story.json (words, timing, effects), beats.json (the timeline)
- video/: scene, cameras, render
- post/: caption and sources

Audio files, frames and the final video are not in the repo.

Rebuild everything (from the repo root; MIX is the private soundtrack, see audio/context.md):

    pip install -r video/requirements.txt && playwright install chromium && python3 video/render.py --out build/frames && python3 video/assemble.py build/frames MIX build/out
