# video/audio/ - soundtrack of the Reel
- beats.json: total length, spoken lines with start and end, word captions, sound cue times. reel.py and reel_text.py read it.
- mix.mp3: voice, music and effects on that timeline. Do not stretch it or add effects.
Both come from the private artifact "Reels soundtracks", folder monaco, version 1798233454-6210. The voice is synthetic
(Kokoro) and the music is CC0. If either file changes, render again: cuts follow beats.json.
