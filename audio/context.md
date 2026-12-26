# audio: voice, music and effects

**Does:** turns the frozen script plus 8 effects into the Reel's sound (63.1 s, 1893 frames). Ticks come from the watch model's own event times.

| File | Role |
|---|---|
| `story.json` | script (frozen) and `cues`, the only part to edit |
| `make_ticks.py` | builds `tick_slow`, `tick_run`, `tick_five`, `fork_catch`, `dial_land` `.wav` |
| `beats.json` | output of the kit: line, caption and effect times the graphics follow |
| `check_audio.py` | loudness, clipping, voice over music and effects, timing against `beats.json` |

**Run:** `python3 make_ticks.py`; then, from the kit's folder, `python3 reelkit.py <this folder>/story.json <out>` (about 90 s, prints the word check); then `python3 check_audio.py <out>`. Copy `<out>/beats.json` here only once that passes.

**Depends on it:** the scenes (`beats.json`); the final video needs `<out>/mix.mp3`. **Needs:** `../src/motion.py`, the shared `reelkit.py` (not in this repo), ffmpeg.

**Good to know**
- Audio is never committed (`.gitignore`); rebuild it.
- Nobody has listened to it. All checks are by computer.
- From 52.587 to 57.4 s all ticks share one clock: `motion` time = video time - 52.493. Locks at 52.6, 52.8 ... 54.2, then 56.6 ... 57.4.
- The slow tick is 200 times slower than real: fork hit 32.624 s, impulse 32.751, lock 32.940.

`beats-lock.json` holds the timeline the picture was rendered to. `story.json` points to it with "lock", so words can change without moving a line or a frame. The second cut (`story-jam.json`) needs Nathan's own voice recording; no substitute voice is used.
