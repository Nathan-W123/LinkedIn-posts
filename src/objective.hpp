// What the optimiser minimises: lap time (main), path length, or integrated squared curvature (comparison lines).
// Lap time gets a small smoothness term, smooth * integral (dkappa/ds)^2 ds: a point mass could flip its curvature
// instantly, a car has to turn its steering wheel. Reported lap times never include this term.
#pragma once
#include "line.hpp"
#include "profile.hpp"

enum class Goal { Time, Length, Curvature };

struct Objective {
    const Car& car; const Track& t; Line line; Profile prof; Goal goal; bool grade; double smooth; int evals = 0;
    Objective(const Car& c, const Track& t_, int K, Goal g, bool grade_, double smooth_)
        : car(c), t(t_), line(t_, K, c.half_car + c.margin), prof(c, t_.n, true), goal(g), grade(grade_), smooth(smooth_) {}

    void set_path(const Vec& c) {
        line.set(c);
        for (int i = 0; i < t.n; ++i) {
            prof.k[i] = std::fabs(line.kap[i]);
            prof.ds[i] = .5 * t.h * (line.p[i] + line.p[i + 1 == t.n ? 0 : i + 1]);      // path length of the segment
            if (grade) prof.ga[i] = -car.g * t.dz[i] / std::hypot(line.p[i], t.dz[i]);   // -g sin(theta)
        }
    }
    double lap_time(const Vec& c) { set_path(c); return prof.solve(); }

    double operator()(const Vec& c, Vec& g) {
        ++evals; set_path(c);
        const int n = t.n; Vec jk(n, 0.0), jp(n, 0.0); double J = 0;
        if (goal == Goal::Time) {
            J = prof.solve(); prof.adjoint();
            for (int i = 0; i < n; ++i) {
                jk[i] = line.kap[i] < 0 ? -prof.gk[i] : prof.gk[i];
                jp[i] = .5 * t.h * (prof.gds[i] + prof.gds[prof.pv(i)]);
                if (grade) { const double q = std::hypot(line.p[i], t.dz[i]); jp[i] += prof.gga[i] * car.g * t.dz[i] * line.p[i] / (q * q * q); }
            }
            if (smooth > 0) for (int i = 0; i < n; ++i) {
                const int e = prof.nx(i); const double ds = prof.ds[i], r = (line.kap[e] - line.kap[i]) / ds;
                J += smooth * r * r * ds;
                jk[e] += 2 * smooth * r; jk[i] -= 2 * smooth * r;
                jp[i] -= .5 * t.h * smooth * r * r; jp[e] -= .5 * t.h * smooth * r * r;
            }
        } else if (goal == Goal::Length) {
            for (int i = 0; i < n; ++i) { J += t.h * line.p[i]; jp[i] = t.h; }
        } else {
            for (int i = 0; i < n; ++i) { const double k = line.kap[i]; J += t.h * k * k * line.p[i]; jk[i] = 2 * t.h * k * line.p[i]; jp[i] = t.h * k * k; }
        }
        g = line.pull(jk, jp);
        return J;
    }
};
