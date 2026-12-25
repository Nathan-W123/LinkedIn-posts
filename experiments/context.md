# experiments/ - scripts that produce results
- validate.py: all checks and every number in the post -> results/validation.json, results/damping_vs_wind.png, results/span_run.csv (seconds).
- run_flow.sh [all|sim|static|check|render]: 2D flow picture and its checks (about 30 min).
- render_all.sh: flow picture, then all 3D shots (about 2.5 h on 2 cores, restartable).
- story_runs.py: waves-only, no-wind and textbook-resonance runs for the Reel -> results/story_*.csv (seconds).
- render_reel.sh: every frame of the Reel (about 5 h, restartable).
- make_review.sh: one text file with all source, for reviewers.

Run from the repo root after `make`. Order matters: span_run.csv first, since the flow and the video read it.
Gotcha: if span_run.csv changes, recheck t0 in video/shots.json and the window in run_flow.sh.
