# audio/

The soundtrack: narrator, music, 8 effects. Three effects are the engine's own sound, computed from the model.

- `story.json`: script, pauses and effect cues, read by the sound kit. The kit, music and effect files are private and not in this repo.
- `beats.json`: the kit's output: line times and word captions, 64.967 s, 1949 frames. `video/words.py` lays these over the picture.
- `lock.json`: the timing the frames were rendered to. `story.json` names it under `lock`, so words can change while every line keeps its start time. `video/shots.py` reads it.
- `engine_sound.py`: makes the coast-down, flame-out and spool-up sounds from `src/engine.json` into `gen/` (gitignored).
- `check_mix.py`: length, loudness, true peak, voice over music and effects. Exits 1 if a check fails.

Run from the repo root, with the kit in `$KIT`:

    python3 audio/engine_sound.py && python3 $KIT/reelkit.py audio/story.json $OUT && python3 audio/check_mix.py $OUT && cp $OUT/beats.json audio/

Needs numpy, scipy, soundfile, ffmpeg. Cue offsets follow picture events in `video/shots.py`; if those move, move the cues.
Never commit audio. Checked by computer only: nobody has listened to it.

## Second cut (Jamaican voice)

- `story-jam.json`: headline and one line for each main line. Meanings are in `story/jam.md`. No Patois speaker has checked it.
- `jam.py`: puts Nathan's recording (ElevenLabs voice Denzel, not in this repo) on the main cut's timeline with the kit's `jamkit.py`, and times the captions to the pauses in his voice. Its notes say what differs from the kit.
- `beats-jam.json`: the result, used by `video/words.py`.

With the main cut's kit output in `$OUT`:

    KIT=$KIT python3 audio/jam.py take.mp3 $OUT $JAM && python3 audio/check_mix.py $JAM $JAM/ref $KIT && cp $JAM/beats.json audio/beats-jam.json
