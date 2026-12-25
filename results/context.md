# results/ - small outputs, safe to regenerate
- validation.json, damping_vs_wind.png, span_run.csv: from experiments/validate.py. span_run.csv drives the video (format in INTERFACE.md).
- flow_twist.csv, flow_static.csv, flow_check.json: from experiments/run_flow.sh. Picture only; they do not feed the bridge model.
- story_*.csv: runs shown only in the Reel, from experiments/story_runs.py.
Used by: video/, post/numbers.md.
