# Sound: what is where

- `story.json` script, pauses (fixed) and 8 `cues`. `cue_times.md`: exact video time and frame of every hit; `cue_times.json` is the same for the graphics to read at run time.
- `make_cues.py` rebuilds `cues/*.wav` (not in git) from the mechanism model, and rewrites the cues in `story.json` and `cue_times.md`. Change gains, frames and lengths there, not in `story.json`.
- Rebuild everything: `bash audio/build.sh` (needs `audio/kit`, numba, and the kit's packages). It runs the kit without cues, `make_cues.py`, the kit with cues, then copies `out/beats.json` to the committed `beats.json`. Words or pauses changed: run it again, all strike times move with the lines.

## Choices
- Music (`kit/music.mp3`): B minor / D major, 48.5 cents under concert pitch, eighth notes about 0.32 s apart. D and F# are in almost every chord.
- The single note is therefore D4 at 285.6 Hz, not the model's C4 at 261.6 Hz. The string was tightened and the blow simulated again, not pitch shifted.
- `tap_string` is the bare string. In the model it is 43 dB under the soundboard version (39 dB for C4). In the video it is only about 14 dB under it, or nobody would hear it. Do not quote the video's difference as the real one.
- `repeat_then_double` is one file with two blows, each the string at rest driven by the simulated hammer force of that blow: the wanted repeat (`repeat_nocheck`, 1.20 m/s) and the unwanted bounce hit (`letoff`, 0.51 m/s, 4.0 dB weaker in the model, 5.6 dB here because it lands on the word "twice"). The model's gap between a hit and its bounce is 0.14 s; the video shows 2.7 s because the picture is in slow motion.
- `ring_damped`: the blow lands on "catches" (line 14), 2 s after the unwanted hit, and rings until the damper on "drops" (line 16).
- `ring` and `ring_damped` have slow gain ramps that hold the ringing note up against voice and music. The real note fades faster. Where the felt damper lands and how the note dies comes from the model.
- Payoff: D3 F#3 B3 D4 F#4 B4 D5, same model, softer blow, string length scaled to pitch (same wire, tension and hammer), on the music's eighth notes. Each note's level is set by hand.
- No stock effects or meme sounds are used.
- `action.simulate` needs a length that is a whole number of 0.25 ms steps; other lengths write past an array and crash.

## Checks
Measured by computer and by spectrogram only. Nobody has listened to it.

## Locked lines
Lines 4 to 17 are already filmed. `lock.json` holds their start times (the kit keeps them) and `pin.py` puts their filmed ends and captions back after the speech check, so no finished frame has to change.

## Second cut (Jamaican voice)
Voice: ElevenLabs "Denzel", recorded by Nathan (private, in `takes/`, never committed). No other voice may be used. `python3 audio/jam.py` cuts the take into the 18 lines of `story-jam.json`, puts them on the main cut's timeline and writes `beats-jam.json` with captions timed from the voice. Line 17 is sped up 1.2 times and starts 0.42 s early so its words meet the parts lighting up. No Patois speaker has checked the script.
