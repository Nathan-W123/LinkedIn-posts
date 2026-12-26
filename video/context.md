# video: the 3D picture

Three.js in headless Chromium (SwiftShader), 14 jittered passes per frame added up for anti-aliasing, soft shadows, depth of field and motion blur. A frame depends only on its number.

- `shots.js`: the film. One function per beat (camera, pose, light, dots). Times come from `audio/out/beats.json` (beat starts and spoken words through `say(beat, 'word')`), poses from `src/out/motion.json`. Edit this for anything about a shot. If a word used in `say` leaves the script, it stops with an error naming the word.
- `model.js`: geometry, materials, wood grain, detailed action (`Hero`), 88 simple actions (`Row`), soundboard, grand piano case.
- `engine.js`: lights, string blur, dots, camera, accumulation, tonemap, text. `util.js`: easing and interpolation.
- `render.js`: `npm i`, then `NODE_PATH=$(npm root -g) node render.js --from 0 --to 899 --scale 1 --passes 14`. Skips frames that exist (`--force` to redo), so run two ranges at once and restart freely. `--frames 1,2,3 --scale .5 --out out/stills` for stills.
- `assemble.sh`: `out/frames` + `audio/out/mix.mp3` -> `out/piano.mp4`.

Choices worth knowing: beats 6-7 use a straight pusher (`post`) instead of the jack, so the jack can be new in beat 8; beats 8-10 use `letoff_nolever`. In beats 2 and 7 the jam is pushed up to about 2 mm extra so the bent string can be seen. String vibration, soundboard bending and the light in the gaps are exaggerated. The near cheek of the repetition lever goes glassy while the jack slips back.

Depends on: src (motion.json), audio (beats.json, mix.mp3). Nothing depends on this folder.
