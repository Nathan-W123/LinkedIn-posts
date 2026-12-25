# video/ - the 22 s post video (1080x1350, 30 fps)
| File | Job |
|---|---|
| shots.json | cameras and simulated time of each 3D shot |
| scene.py, env_maps.py, render.py | Blender scene driven by results/span_run.csv -> frames/ (context_3d.md) |
| flow_render.py | 2D flow frames -> flow_frames/ (context_flow.md) |
| text.json | all on-screen text and the edit: which clip plays when |
| add_text.py | cuts clips, cross-fades, burns in text -> tacoma_flutter.mp4; `--stills DIR` for one frame per clip |
| layers/ | transparent text layers |

Run: `bash experiments/render_all.sh`, then `python3 video/add_text.py`. Needs `pip install -r requirements.txt` and ffmpeg.
Depends on: results/span_run.csv. Edit text without re-rendering: change text.json, rerun add_text.py.
Gotchas: motion is true to scale at 4x speed. Sea, sky, land and lamp posts are scenery. Font is Inter, with a DejaVu fallback.
