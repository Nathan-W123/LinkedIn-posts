# src/ - physics core (C++17, no libraries)
| File | Job |
|---|---|
| params.hpp | reads data/params.cfg |
| derivatives.* | measured flutter derivatives, linear interpolation in U/(omega b), clamped at the ends |
| section.* | two-motion deck section: force coefficients, eigenvalues, critical wind speed, vertical-mode frequencies |
| span.* | section model on 240 strips, projected on vertical modes 2-10 and one torsion mode, RK4 |
| vortex.* | damped oscillator pushed at the shedding frequency, ignoring the motion |
| flow2d.cpp | separate 2D air flow, picture only (see video/context_flow.md) |
| main.cpp | command line: modes, sweep, critical, span, vortex; any params.cfg key can be overridden |

Build: `make` in the root -> `build/tacoma`. Tests: tests/test_core.py. Output format: INTERFACE.md.

Force per metre, down and windward-edge-up positive (rho U^2 with K = B omega/U expands to this):
  L = rho B^2 (w H1 h' + w^2 H4 h) + rho B^3 (w H2 a' + w^2 H3 a)
  M = rho B^3 (w A1 h' + w^2 A4 h) + rho B^4 (w A2 a' + w^2 A3 a)
On-screen equations are these. Twist-only damping: zeta - rho B^4 A2/(2 I).

Gotchas
- Derivatives depend on frequency. Each motion uses the value at the frequency it moves at; the vertical mode shaped like the twist uses the twist's.
- c'' in starossek2021 = (16/pi) A2 here; the paper prints 8/pi because it writes forces with 1/2 rho U^2. The printed H columns of amca2010 are lift-up; we flip them. Checked against Theodorsen's flat plate in validate.py.
- Below U/(omega b) = 1.06 the twist derivative is held at its last measured value.
- Linear forces, measured at 8 deg. Nothing stops the growth; runs are cut at 45 deg.
