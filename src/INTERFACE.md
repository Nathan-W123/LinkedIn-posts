# Interface: mechanism -> picture and sound

Side view of ONE key of a grand piano action, in mm. x runs from the player (0 = front edge of the key) to the back (+x). y is up. The parts are extruded in z (depth) by the graphics.

`src/action.py` simulates; `python3 src/build.py` writes `src/out/motion.json` (committed, keep under 3 MB):

```
{"parts": {"key": {"outline": [[x,y],...] , "pivot":[x,y], "thick": 22, "z":0, "holes":[...] , "features":{"felt_pads":[...]}} , ...},
 "contacts": {...named points...},
 "scenarios": {
   "<name>": {"dt": 0.0005, "events": {"press":t,"letoff":t,"strike":t,"check":t,"release":t,...},
              "channels": {"key_angle":[...], "whippen_angle":[...], "jack_angle":[...], "rep_angle":[...], "hammer_angle":[...], "damper_y":[...], "string_amp":[...]}}}}
```

Outlines are given in the REST pose in world coordinates. A part is posed by rotating about its pivot by its channel angle (radians, + = counter-clockwise seen with x right, y up). Jack and repetition lever ride on the whippen: rotate by their OWN angle relative to the whippen about their pivot, then by the whippen angle about the whippen pivot. Damper is a pure lift in y.

Parts: key, capstan, whippen, jack, letoff_button (fixed), repetition_lever, drop_screw (fixed), hammer (shank + knuckle + wooden head + felt, separate outlines sharing one angle), hammer_rest, back_check (fixed to key), damper (head + wire, lifted by the back end of the key), string (fixed line at y=string height), balance rail pin and fixed rails.

Scenarios (all from the same model, only parts removed or added):
- `stuck`: no escapement (let-off button removed, so the jack keeps pushing): hammer pins against the string. string_amp dies at once.
- `letoff`: with let-off button, no back check: hammer flies free, hits, falls, BOUNCES up and hits the string a second time (or clearly bounces; the double hit is only used if the model really gives it with sensible parameters).
- `caught`: with back check: hammer caught at the tail and held while the key is down.
- `no_repeat`: with check but no repetition lever (single escapement): key released only part way (about 40 %) and pressed again; jack is not back under the knuckle, hammer does not play.
- `repeat`: with repetition lever: same key motion, hammer plays again; then several fast repeats.
- `no_damper` / `full`: one slow, complete, clean stroke with everything, including full release and damper landing; string_amp decays when it lands. This is the payoff stroke.

## Added by the mechanism engineer (extends the above; nothing removed)
- `motion.json` is sampled every 0.25 ms (`dt` = 0.00025), all scenarios. `scenarios.<name>` also has `duration`, `removed` (part names NOT to draw), `strikes` (time, hammer speed, contact time, free flight) and `free_flight` ([start, end] before each blow, read from contact forces: nothing but the pivot touches the hammer).
- Extra channels: `string_y` (mm the string is pushed at the strike point; bend the drawn string by this or the felt seems to sink into it), `hammer_gap` (felt tip to string line), `key_dip`, `finger_depth` (commanded; the finger may be above the key). `string_amp` is mm and shows real beating; smooth it if you want an envelope.
- `parts.<name>`: `body` says which channel moves it (`key`, `whippen`, `jack`, `repetition_lever`, `hammer`, `damper`, `fixed`). The fields `z`, `thick`, `slot`, `note` are hints. Hammer = `hammer_shank`, `hammer_knuckle`, `hammer_head`, `hammer_felt`; back check = `back_check`, `back_check_leather`, `back_check_wire` (all ride on `key`). Extra small parts: `jack_stop`, `repetition_button`, rails, felts, screws.
- `z_overlaps`: pairs that sit in different depth planes (forks and slots) and may overlap in side view.
- `springs`: end points (rest pose, with the body each rides on) for drawing the two springs.
- `contacts` are rest-pose points; move them with the body they belong to.
- Extra scenarios: `letoff_nolever` (no check, no repetition lever: the hammer bounces only about 10 mm, NO second hit) and `caught_nolever` (check, no repetition lever).
- Story order lever -> check: `no_repeat_nocheck` (no lever, no check, key motion of `no_repeat`), `repeat_nocheck` (lever, no check, key let up earlier so the second blow comes from the finger), `no_repeat_nocheck_early` (no lever, no check, exactly the key motion of `repeat_nocheck`, for a like-for-like comparison).
- Event `jack_back`: the jack tip is under the knuckle again after the key is let up.
- Order of construction: jack/lever rotate about their own pivot by their relative angle first, then with the whippen about the whippen pivot (`geometry.pose` is the reference code).
- Sounds in `out/`: `string_board`, `string_alone` (true relative level, about 39 dB down), `string_alone_boosted` (for making its tone audible), `choked`, `double`, `damped`. The blow is 5 ms into each file. Numbers in `sound_info.json`.
