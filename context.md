# Mechanical watch Reel

How a mechanical watch is invented, one problem at a time. 64.3 s, 1080x1920. See DESIGN.md for the design contract.

**Rebuild everything:** `bash build.sh KIT_DIR OUT_DIR` (KIT_DIR holds reelkit.py, music.mp3 and sfx/; they are private and not here). About 5 hours on 2 cores, nearly all of it the 3D render, which resumes if stopped.

| Folder | Role |
|---|---|
| src | real geometry and motion, checks, sources |
| story | chain, script, hooks, shots |
| audio | story, cues, tick synthesis, timeline (no audio is committed) |
| video | Blender scene, shots, render, text, encode |
| post | caption and sources |
