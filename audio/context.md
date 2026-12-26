# audio/

The soundtrack: narrator, music, 8 effects. Three effects are the engine's own sound, computed from the model.

- `story.json`: script, pauses and effect cues, read by the sound kit. The kit, music and effect files are private and not in this repo.
- `beats.json`: the kit's output. **The timeline for the whole video:**
- `engine_sound.py`: makes the coast-down, flame-out and spool-up sounds from `src/engine.json` into `gen/` (gitignored).
- `check_mix.py`: length, loudness, true peak, voice over music and effects. Exits 1 if a check fails.

Run from the repo root, with the kit in `$KIT`:

    python3 audio/engine_sound.py && python3 $KIT/reelkit.py audio/story.json $OUT && python3 audio/check_mix.py $OUT && cp $OUT/beats.json audio/

Needs numpy, scipy, soundfile, ffmpeg. `video/` takes every time from `beats.json` and `mix.mp3` from `$OUT`. Cue offsets follow picture events in `video/shots.py`; if those move, move the cues.
Never commit audio. Checked by computer only: nobody has listened to it.
