# src: the piano action model
What it does: simulates one grand piano key (key, whippen, jack, repetition lever, hammer, damper, C4 string) as rigid parts with felt/leather contacts. No keyframes: only the finger path is prescribed.

- `geometry.py` outlines, pivots, regulation numbers (`BTN_Y` let-off button, `DROP_Y` drop screw, `CHECK` back check). `pose()` places any part.
- `action.py` the dynamics (numba). Contacts are circle against outline, force ~ squash^1.5 with damping and friction.
- `build.py` scenarios, events, export. Run `python3 src/build.py` (about 35 s): simulate, `out/motion.json`, checks, sounds, previews.
- `check.py` PASS/FAIL table. `preview.py` contact sheets. `string_note.py` the wav files.
- `INTERFACE.md` the contract; `sources.md` where numbers and claims come from.

Story order is let-off, then repetition lever, then back check; the `*_nocheck` scenarios serve the lever step.

Depends on this: `video/` (motion.json), `audio/` (wavs, events). Needs numpy, scipy, numba, matplotlib.
Regulation is sensitive: 0.1 mm on the button, screw or check changes the result. Re-run `check.py` after any geometry edit.
