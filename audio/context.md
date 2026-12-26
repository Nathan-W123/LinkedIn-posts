# audio: voice, music, effects

- `story.json`: the words, pauses and seven effect cues. Changing a word or pause moves the whole timeline.
- `beats.json`: the timeline the picture renders to (line times, captions, effects, 1860 frames). Written by the kit.
- `stitch_sound.py`: makes the machine's own sound. Event angles come from `../src/machine.py`; the rest is synthesized with numpy and scipy, no recordings.
- `rhythm.json`: main shaft angle and rpm for each frame of the last two lines (frames 1626 to 1860). The picture must use the same `theta`, or knocks and needle drift apart.

Rebuild, from the repo root:

    python3 audio/stitch_sound.py                      # rhythm.json, stitch.wav (reads beats.json)
    python3 KIT/reelkit.py audio/story.json OUT        # mix.mp3, voice.mp3, music.mp3, sfx.mp3, beats.json
    cp OUT/beats.json audio/

If the words change: run the kit, copy beats.json, then run both steps again.

No audio is in the repo (`*.wav` and `*.mp3` are ignored). The kit (narrator settings, music, effects) is private and must be supplied as `KIT`; without it only the stitch sound can be rebuilt.
The top speed heard and shown is about 5 stitches a second; the spoken 5,000 a minute is about 83, so the payoff is slowed about 17 times.
Checked by computer only. Nobody has listened to it.

story-jam.json: words of the second cut (Jamaican voice), same timeline. Its voice is recorded by Nathan; no sound exists until then.
beats-jam.json (after the recording): its captions, written by `python3 audio/jam_captions.py KIT_OUT_JAM/beats.json`.
beats-lock.json: the timeline the picture was rendered to; story.json locks to it, so words can change without moving anything.
