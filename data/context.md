# data/ - inputs
- params.cfg: every bridge constant with its source key. Read by src/params.hpp, video/scene.py.
- a2_starossek2021.csv: twist-damping coefficient (main case).
- tc_derivatives.csv: all eight derivatives of the Tacoma H-section as printed.
- SOURCES.md: full references and where they disagree.

Nothing is fitted. To try another value, override it: `build/tacoma critical zeta=0.0115`.
Gotcha: signs and scaling of the tables are converted in src/derivatives.cpp, not here.
