# Car engine Reel
**What it does.** A one-minute vertical video that builds a running four-cylinder engine one problem at a time. All motion comes from a computed model.
**Folders.** `src/` mechanism and checks, `story/` chain and script, `audio/` soundtrack recipe and timeline, `video/` 3D scene, words and assembly, `post/` caption and sources.
**Rebuild everything.** `sh rebuild.sh OUT [MIX.mp3]` (Python 3.13, ffmpeg; about 4 hours on 2 cores, frames already made are skipped).
**Not here.** Music, voice, effects and the finished video. Without a mix the result is silent.
**Order of dependence.** `audio/beats.json` sets every time in `video/`; `src/engine.py` sets every shape and motion.
