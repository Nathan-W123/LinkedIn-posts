# monaco-lap-optimizer
Finds the fastest line around Monaco from the road edges and the car's physics, then renders the search as a video.

| Folder | What |
|---|---|
| data/ | track, car parameters, sources and licenses |
| src/ | C++ lap simulation and line optimizer |
| experiments/ | run list and settings |
| tests/ | checks against known answers |
| results/ | saved iterations, final lap, summary, validation |
| video/ | scene, ray tracer, text |
| post/ | caption, first comment, number tracing |

Rebuild everything: `make all` (track, core, lap about 11 min, test under 1 min, video about 50 min on 2 cores).
Python needs: `pip install -r requirements.txt`. Video also needs ffmpeg, pdflatex, pdftoppm and the Inter font.

`make reel` renders the 60.4 s Instagram Reel (about 4 hours) after `make lap`.

Result: 77.1 s against the real 72.051 s pole. The car was frozen first and never tuned to it.
Limits: flat road, point-mass car, no tire temperature or battery limits, estimated road widths.
Decision records: .claude/goatedbackendloop/.
