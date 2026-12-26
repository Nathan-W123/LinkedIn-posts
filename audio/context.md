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

## Second cut (Jamaican voice)

Same picture, timeline, music and cues; only the voice and captions change. No Patois speaker has checked it, and nobody has listened.

- `story-jam.json`: headline and one line for each main line. Meanings are in `story/jam.md`.
- `beats-jam.json`: the timeline to caption this cut from. **Its caption times are corrected** to the voice (word times from a speech checker, up to 0.38 s moved), so do not overwrite it with jamkit's own `beats.json`.

After the main cut's sound is in `$OUT`, make a copy whose spool-up is 4 dB lower while line 17 is spoken (this voice is softer there), then mix and check:

    mkdir -p $REF && cp $OUT/beats.json $OUT/voice.mp3 $REF/
    ffmpeg -y -i $OUT/sfx.mp3 -af "volume='1-0.37*min(1,max(0,min((t-56.9)/0.3,(61.3-t)/0.5)))':eval=frame" -b:a 192k $REF/sfx.mp3
    python3 $KIT/jamkit.py audio/story-jam.json $REF $JAM && python3 audio/check_mix.py $JAM $REF $KIT
