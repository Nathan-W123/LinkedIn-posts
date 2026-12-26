# video: the 3D picture

Three.js in headless Chromium (SwiftShader), 14 jittered passes per frame added up for anti-aliasing, soft shadows, depth of field and motion blur. A frame depends only on its number.

- `shots.js`: the film. One function per beat (camera, pose, light, dots). Times come from `audio/beats.json` (falls back to `audio/out/beats.json`; beat starts and spoken words through `say(beat, 'word')`), poses from `src/out/motion.json`. Edit this for anything about a shot. If a word used in `say` leaves the script, it stops with an error naming the word.
- `model.js`: geometry, materials, wood grain, detailed action (`Hero`), 88 simple actions (`Row`), soundboard, grand piano case.
- `engine.js`: lights, string blur, dots, camera, accumulation, tonemap, text. `util.js`: easing and interpolation.
- `render.js`: `npm i`, then `NODE_PATH=$(npm root -g) node render.js --from 0 --to 899 --scale 1 --passes 14`. Skips frames that exist (`--force` to redo), so run two ranges at once and restart freely. `--frames 1,2,3 --scale .5 --out out/stills` for stills.
- `assemble.sh`: `out/frames` + `audio/out/mix.mp3` -> `out/piano.mp4`.

Hits land on the frames in `audio/cue_times.json` (`at0('ring')` in shots.js). Cuts are rounded to whole frames so motion blur never mixes two shots. `contact.py` makes contact sheets; `assemble.sh out/anim out/animatic.mp4` makes a draft from a low-res folder (`--scale .5 --passes 5 --out out/anim`, about 8 minutes).

Choices worth knowing: beats 12-13 are one take of `repeat_nocheck`; in the whole piano only the played keys move, with 1.5 times their real travel so they can be seen; beats 6-7 use a straight pusher (`post`) instead of the jack, so the jack can be new in beat 8; beats 8-10 use `letoff_nolever`. In beats 2 and 7 the jam is pushed up to about 2 mm extra so the bent string can be seen. String vibration, soundboard bending and the light in the gaps are exaggerated. The near cheek of the repetition lever is cut away at its slot so the jack tip can be seen.

Opening (Dec 26, second re-cut): an ordinary hammer (`clawHammer` in model.js, posed by `tool` = face position, heading, swing angle, size, fade) hits a block (`anvil`), then one string, then the string over the soundboard; contact is on `knock`, `tap_string`, `tap_board`. The piano is not seen before the pull-back at the end. `S[18]` runs on a little past 60 s, which is only needed for a loop. An earlier opening that built the piano out of strings was dropped.

Depends on: src (motion.json), audio (beats.json, cue_times.json, mix.mp3). Nothing depends on this folder.

## Two cuts
`render.js --notext --out out/clean` renders the picture without words; `render.js --text ../audio/beats.json --out out/frames` (or `beats-jam.json`, `out/frames-jam`) lays headline and captions over it in seconds per frame or less.
