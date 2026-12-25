# Data contract between folders
`results/span_run.csv` (written by `build/tacoma span`): one row per 1/30 s of SIMULATED time (dt_out in header comment).
Columns: `t` [s], `h02..h10` [m] vertical modal amplitudes, `a02` [rad] torsion modal amplitude, then diagnostics (ignore).
Deck shape at span position x in [0, L], L = 853.44 m:
  h(x,t) = sum_j hj(t) * sin(j*pi*x/L)   (positive UP in this file)
  a(x,t) = a02(t) * sin(2*pi*x/L)        (radians, positive = windward (upstream) edge UP)
Wind blows along +y; windward edge is at y = -B/2. x along the span, z up.
a02 is the peak twist (at quarter points x = L/4, 3L/4); mid-span x = L/2 is a still point (node).
Nothing downstream may alter these amplitudes: true scale, no keyframes. Playback speed may change (it is declared in the caption).
