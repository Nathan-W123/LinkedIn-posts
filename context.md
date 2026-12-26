# Piano Reel

A 60 s vertical video: how a piano is invented, one problem at a time. One command rebuilds it: `./build.sh` (about 1 hour on 2 cores; needs Python with numpy/scipy/matplotlib, Node, Playwright with Chromium, ffmpeg).

| Folder | What | Depends on |
|---|---|---|
| src/ | Physical model of one grand piano key action; writes src/out/motion.json | nothing |
| story/ | Problem-and-fix chain, script, hooks | src facts |
| audio/ | Script lines, computed piano notes, timing (beats.json, cue_times.json) | story, src |
| video/ | three.js renderer, cameras, assembly | src/out/motion.json, audio timing |
| post/ | Caption, sources, review page | all |

Left out: narration, music, sound kit, rendered frames and videos.
