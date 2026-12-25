# moon-forming-impact
Simulates the giant impact that is thought to have made the Moon, measures what stays in orbit, and renders a video.

**Rebuild everything:** `./rebuild.sh` (about 5 hours on 2 cores). Quick version: `./rebuild.sh 20000 16` (about 15 minutes).

| Folder | What | Needs |
|---|---|---|
| src/ | physics core in C++, snapshot reader in Python | |
| experiments/ | run and measure an impact | src/ |
| tests/ | checks against exact answers | src/, one run folder |
| data/ | source of every constant | |
| results/ | small outputs of the posted run | experiments/, tests/ |
| video/ | frames, on-screen text, MP4 | src/moonio.py, a run |
| post/ | captions, first comment, number sources | results/ |
| runs/ | large outputs, made by the scripts, never committed | |
| .claude/goatedbackendloop/ | plan, decisions and lessons | |

Order: `make`, `experiments/run_impact.sh`, `tests/run_all.sh`, `experiments/analyze.py`, `video/render.py`, `video/add_text.py`. For the Reel: `video/reel.py`, `video/reel_text.py`.

Gotchas
- Restartable: every long step continues where it stopped.
- The video needs a run of at least 16 simulated hours.
