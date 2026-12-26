# video/audio/ - soundtrack of the Reel
beats.json: the timeline (spoken lines, word captions, sound cues, headline, 60.44 s). Read by reel.py; make_reel_shots.py has the cut points typed in from it.
mix.mp3: finished voice, music and effects. Not in the repo. It comes from the private "Reels soundtracks" page, folder tacoma. Music is CC0; the voice is synthetic (Kokoro).
If beats.json changes: update CUT in make_reel_shots.py, EQ in reel.py, and re-render the shots that moved.
