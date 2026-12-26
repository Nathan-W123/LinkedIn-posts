# Sound: what is where

- `story.json` script, pauses (fixed) and 8 `cues`. `cue_times.md`: exact video time and frame of every hit, for the graphics.
- `make_cues.py` rebuilds `cues/*.wav` (not in git) from the mechanism model, and rewrites the cues in `story.json` and `cue_times.md`. Change gains, frames and lengths there, not in `story.json`.
- Rebuild from a fresh checkout: `python3 audio/make_cues.py`, then `HF_HUB_OFFLINE=1 python3 audio/kit/reelkit.py audio/story.json audio/out`. After script changes run the kit, then make_cues, then the kit again.

## Choices
- Music (`kit/music.mp3`): B minor / D major, 48.5 cents under concert pitch, eighth notes about 0.32 s apart. D and F# are in almost every chord.
- The single note is therefore D4 at 285.6 Hz, not the model's C4 at 261.6 Hz. The string was tightened and the blow simulated again, not pitch shifted, so hammer times are the model's (second hit 0.136 s after the first).
- `tap_string` is the bare string. In the model it is 43 dB under the soundboard version (39 dB for C4). In the video it is only about 14 dB under it, or nobody would hear it. Do not quote the video's difference as the real one.
- `double`: the model hits a third time at 0.314 s. The words say twice, so the hammer force after the second blow is removed and the string rings on.
- `hook`, `ring` and `ring_damped` have slow gain ramps that hold the ringing note up against voice and music. The real note fades faster. Where the felt damper lands and how the note dies comes from the model.
- Payoff: D3 F#3 B3 D4 F#4 B4 D5, same model, softer blow, string length scaled to pitch (same wire, tension and hammer), on the music's eighth notes. Each note's level is set by hand.
- No stock effects or meme sounds are used.
- `action.simulate` needs a length that is a whole number of 0.25 ms steps; other lengths write past an array and crash.

## Checks
Measured by computer and by spectrogram only. Nobody has listened to it.
