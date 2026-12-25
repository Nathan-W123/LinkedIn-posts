# apollo13-return
Apollo 13's trip round the Moon and home, rerun 256 times with small errors in the burn that sped it up.

| Folder | What |
|---|---|
| src/ | C++ core: gravity, DOP853 integrator, events, Monte Carlo; Python wrapper |
| data/ | Mission states, burns, ephemeris, frames, textures, SOURCES.md |
| experiments/ | Baseline, checks, analysis |
| tests/ | Integrator tests and mission checks |
| results/ | Small outputs |
| video/ | Renderer, scene, text, MP4 |
| post/ | Caption, first comment, number tracing |

**Rebuild:** `pip install -r requirements.txt && ./run_all.sh` (add `video` for the MP4; needs ffmpeg, pdflatex, poppler, Inter fonts).

Flow: data -> src core -> experiments -> results -> video and post.

What is fitted: one 0.12 m/s trim of the speed-up burn, to hit the -6.5 deg entry target. Everything else is documented input or prediction.
Known limits: point-mass gravity (Earth's oblateness would shift the entry angle by about 0.09 deg), instant burns, no atmosphere, so "safe" means
inside the entry corridor at 400,000 ft, and "too shallow" is assumed to skip. Burn errors are Gaussian and larger than NASA's real ones.
