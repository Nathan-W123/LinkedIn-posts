# video/ - the 22 s post video (1080x1350, 30 fps)
| File | Job |
|---|---|
| shots.json | cameras and simulated time of each 3D shot |
| scene.py, env_maps.py, render.py | Blender scene driven by results/span_run.csv -> frames/ (context_3d.md) |
| flow_render.py | 2D flow frames -> flow_frames/ (context_flow.md) |
| text.json | all on-screen text and the edit: which clip plays when |
| add_text.py | cuts clips, cross-fades, burns in text -> tacoma_flutter.mp4; `--stills DIR` for one frame per clip |
| layers/ | transparent text layers |

## The Reel (60.4 s, 1080x1920, story with voice)
| File | Job |
|---|---|
| make_reel_shots.py -> reel_shots.json | cut points, cameras, which run and which simulated time each clip shows |
| render.py --config reel_shots.json | 3D frames -> reel_frames/ |
| flow_render.py --reel | tall airflow frames -> reel_flow/ (twisting), reel_still/ (deck held still) |
| reel.py | cross-section views, captions, equations, headline, sound -> tacoma_reel.mp4 and tacoma_reel_4x5.mp4; `--stills DIR` for one frame per clip |
| audio/ | timeline and soundtrack |

Run: `bash experiments/render_reel.sh`, then `python3 video/reel.py`.

## The short cut
Run: `bash experiments/render_all.sh`, then `python3 video/add_text.py`. Needs `pip install -r requirements.txt` and ffmpeg.
Depends on: results/span_run.csv. Edit text without re-rendering: change text.json, rerun add_text.py.
Gotchas: motion is true to scale at 4x speed. Sea, sky, land and lamp posts are scenery. Font is Inter, with a DejaVu fallback.
