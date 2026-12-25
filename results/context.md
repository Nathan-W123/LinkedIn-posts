# results/

Output of `python3 experiments/validate.py`. Do not edit by hand.

Files
- `validation.md`: table of check, reference, value, criterion, result.
- `validation.json`: every measured row at full precision.
- `shadow_edge.npz`: for each case `a{spin}_inc{degrees}`
  - `edge_*`: 720 traced edge points (alpha, beta), units of M, tol 1e-10
  - `curve_*`: the exact curve (closed outline), same units
  - `screen_*`: the same edge points as seen on screen, (sx, sy) * 50 M

Used by: figures and numbers in `video/` and `post/`.

Gotchas
- alpha, beta are the impact parameters of a distant camera. `screen_*` is the view from
  r = 50 M, which is 1 to 2% smaller. Compare `edge_*`, not `screen_*`, with `curve_*`.
- alpha < 0 is screen left, the side turning toward the camera.
