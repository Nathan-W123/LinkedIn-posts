# audio: the soundtrack's recipe
**What it does.** Holds the script with timing and sound cues, and the finished timeline.
**Key files.** `make_story.py` writes `story.json`; `make_engine_sounds.py` computes the engine sounds from `src/`; `beats.json` is the timeline (lines, captions, effects, 1800 frames) that every picture follows.
`story-jam.json` is the script of a second cut in a Jamaican voice, on the same timeline; its `beats-jam.json` is added once the voice is recorded. `merge_beats.py` keeps the word times of unchanged lines after a locked rerun.
**Run.** `python3 audio/make_story.py`, `python3 audio/make_engine_sounds.py OUT/own`, then the shared sound kit (`reelkit.py story.json out/`). For the second cut: `jamkit.py story-jam.json take.mp3 out/ out-jam/`. The kits, the music and all audio stay out of this repo.
**Depends on it.** `video/` renders exactly to `beats.json`. `story.json` is locked to `beats.json`: a changed line must fit its old space, so the picture never moves.
