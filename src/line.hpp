// Racing line: lateral offset n(s) as a periodic uniform cubic B-spline, its true path curvature, and gradients.
// The optimiser's variables are the control points: |control point| <= bound keeps the whole curve inside the road.
#pragma once
#include <array>
#include "track.hpp"

struct Basis {                                                 // 4 weights for value, slope, second derivative per node
    int K; double H; std::vector<int> j; std::vector<std::array<double, 12>> w;
    Basis(const Track& t, int K_) : K(K_), H(t.L / K_), j(t.n), w(t.n) {
        for (int i = 0; i < t.n; ++i) {
            const double q = i * (double)K / t.n; int c = int(q + 1e-9); const double b = std::max(0.0, q - c), a = 1 - b;
            j[i] = c;
            w[i] = {a * a * a / 6, (3 * b * b * b - 6 * b * b + 4) / 6, (3 * a * a * a - 6 * a * a + 4) / 6, b * b * b / 6,
                    -a * a / 2 / H, (3 * b * b - 4 * b) / 2 / H, (-3 * a * a + 4 * a) / 2 / H, b * b / 2 / H,
                    a / H / H, (3 * b - 2) / H / H, (3 * a - 2) / H / H, b / H / H};
        }
    }
    int id(int i, int q) const { return (j[i] + q - 1 + K) % K; }   // control point q of node i sits at knot j-1+q
};

struct Line {
    const Track& t; Basis B; Vec bound;                        // |control point| limit
    Vec off, dn, ddn, p, kap;                                  // offset, slopes, |dP/ds|, signed path curvature

    Line(const Track& t_, int K, double clearance) : t(t_), B(t_, K), bound(K), off(t_.n), dn(t_.n), ddn(t_.n), p(t_.n), kap(t_.n) {
        for (int c = 0; c < K; ++c) bound[c] = t.hw[int(std::lround(c * (double)t.n / K)) % t.n] - clearance;
        // Shrink until the spline of the limits stays inside the road at every node; then any |c| <= bound does too.
        for (int pass = 0; pass < 50; ++pass) {
            bool ok = true;
            for (int i = 0; i < t.n; ++i) {
                double q = 0; for (int e = 0; e < 4; ++e) q += B.w[i][e] * bound[B.id(i, e)];
                const double over = q - (t.hw[i] - clearance);
                if (over > 1e-12) { ok = false; for (int e = 0; e < 4; ++e) bound[B.id(i, e)] -= over; }
            }
            if (ok) break;
        }
        for (double b : bound) if (b < 0) throw std::runtime_error("road narrower than the car");
    }
    void project(Vec& c) const { for (int i = 0; i < B.K; ++i) c[i] = std::clamp(c[i], -bound[i], bound[i]); }

    // P = C + n N  =>  P' = A T + n' N,  P'' = X T + Y N  (Frenet), kappa = (A Y - n' X)/|P'|^3. Exact, no small-n step.
    void set(const Vec& c) {
        for (int i = 0; i < t.n; ++i) {
            double a = 0, b = 0, d = 0; const auto& w = B.w[i];
            for (int e = 0; e < 4; ++e) { const double q = c[B.id(i, e)]; a += w[e] * q; b += w[4 + e] * q; d += w[8 + e] * q; }
            off[i] = a; dn[i] = b; ddn[i] = d;
            const double A = 1 - a * t.k[i], X = -2 * b * t.k[i] - a * t.dk[i], Y = A * t.k[i] + d;
            p[i] = std::sqrt(A * A + b * b); kap[i] = (A * Y - b * X) / (p[i] * p[i] * p[i]);
        }
    }
    // Chain rule: (dJ/dkappa, dJ/dp) at nodes -> dJ/d(control points).
    Vec pull(const Vec& jk, const Vec& jp) const {
        Vec g(B.K, 0.0);
        for (int i = 0; i < t.n; ++i) {
            const double k = t.k[i], a = off[i], b = dn[i], A = 1 - a * k, X = -2 * b * k - a * t.dk[i], Y = A * k + ddn[i];
            const double p2 = p[i] * p[i], ip3 = 1 / (p2 * p[i]), q = jp[i] - 3 * kap[i] / p[i] * jk[i];   // total weight on p
            const double ga = q * (-A * k / p[i]) + jk[i] * ip3 * (-k * Y - A * k * k + b * t.dk[i]);
            const double gb = q * (b / p[i]) + jk[i] * ip3 * (-X + 2 * b * k);
            const double gd = jk[i] * ip3 * A; const auto& w = B.w[i];
            for (int e = 0; e < 4; ++e) g[B.id(i, e)] += ga * w[e] + gb * w[4 + e] + gd * w[8 + e];
        }
        return g;
    }
};

// Halve the knot spacing without changing the curve (cubic B-spline subdivision).
inline Vec refine_knots(const Vec& c) {
    const int K = (int)c.size(); Vec r(2 * K);
    for (int i = 0; i < K; ++i) {
        const double a = c[(i + K - 1) % K], b = c[(i + 1) % K];
        r[2 * i] = (a + 6 * c[i] + b) / 8; r[2 * i + 1] = (c[i] + b) / 2;
    }
    return r;
}
