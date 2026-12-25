# tests/ - checks against analytic or independent answers (`make test`, under 2 min)
- reference_car.py: second implementation of the car model in Python, written from the equations, not from src/.
- run_tests.py: circles, straights (scipy ODE), mesh convergence, limits on the final lap, gradient, known best lines.

In: build/lapopt, results/ of a finished `make lap`. Out: results/validation.json (value, limit, passed for each check);
exit code 1 if anything fails.

Gotchas
- Never loosen a limit to get a pass. Find the reason.
- "usage_recomputed_from_xyv" rebuilds curvature and acceleration from positions and speed at 2 m spacing, so it carries
  difference errors; the strict check is max_ellipse_usage_at_nodes.
- Known-line case 2 uses a car with 1 % longitudinal grip: speed is then constant and the widest arc is the exact answer.
