# src: sewing machine mechanism
Real-size (mm) geometry, linkages and both thread paths of a rotary-hook lockstitch machine, as pure functions of the main shaft angle.

- `machine.py`: `GEO` (all dimensions), `state(theta, scenario)`, `threads(theta, scenario)`. Needs numpy only; about 7 ms per `threads` call.
- `check.py`: `python3 src/check.py`, pass/fail table, about 30 s.
- `preview.py`: `python3 src/preview.py [scenario ...]` writes `preview_*.png`; no argument also draws `preview_machine.png`.
- `sources.md`: facts with links, and which numbers are only our choice.

Used by: the graphics (reads `GEO`, `state`, `threads`) and the sound (stitch rhythm from the event angles below).

Angles: hook meets needle 205, loop slides off the hook 300-314, take-up low 314 / high 55 (next turn), needle in cloth 84-276, feed 285-435. A stitch cycle runs 80-440.

Options: `pre` = stitches already in the seam; `nmax` = most stitches sewn in the shot (default 24; raise it for long runs, keep it fixed within a shot because it sets the array size); `feed_shift` = late feed in degrees.
Unmade stitches are zero-length blocks at the live end of the thread: skip zero-length segments when building tubes.
In `bad_timing` draw the needle along `state()["needle_curve"]`.
Changing a dimension: rerun `check.py`; thread supply, clearances and links depend on each other.
