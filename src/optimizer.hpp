// Projected L-BFGS for min f(c) with |c_i| <= bound_i. Calls on_accept(c, f) after every accepted step.
#pragma once
#include <deque>
#include <functional>
#include "track.hpp"

struct OptResult { double f; int iters; double pg; };          // value, accepted steps, projected-gradient max norm

inline double dot(const Vec& a, const Vec& b) { double s = 0; for (size_t i = 0; i < a.size(); ++i) s += a[i] * b[i]; return s; }

// Smoothing kernel 1 / (1 + (ell w)^4) on a periodic grid: rough inverse of a curvature-type Hessian. Used as the
// starting metric of L-BFGS, so thousands of fine knots move together instead of one by one.
inline Vec smoothing_kernel(int n, double ell) {
    const int R = std::min(n / 2, int(std::ceil(12 * ell)) + 1); Vec k(R + 1);
    for (int r = 0; r <= R; ++r) {
        double s = 0;
        for (int q = 0; q < n; ++q) {
            const double th = 2 * M_PI * q / n, w = 2 * std::sin(.5 * th); s += std::cos(th * r) / (1 + std::pow(ell * w, 4));
        }
        k[r] = s / n;
    }
    return k;
}

inline OptResult minimize(const std::function<double(const Vec&, Vec&)>& fun, Vec& c, const Vec& bound, int max_iter,
                          double ftol, double max_step, double ell, const std::function<void(const Vec&, double)>& on_accept) {
    const int n = (int)c.size(), mem = 30;
    Vec g, gn, d(n), x(n), al(mem); std::deque<Vec> S, Y;
    double f = fun(c, g); int it = 0, slow = 0; bool fresh = true;
    std::vector<char> fr(n);
    const Vec ker = smoothing_kernel(n, ell);
    auto metric = [&](const Vec& a) {
        Vec r(n, 0.0);
        for (int i = 0; i < n; ++i) if (fr[i]) {
            double q = ker[0] * a[i];
            for (int e = 1; e < (int)ker.size(); ++e) { const int l = i - e, h = i + e; q += ker[e] * (a[l < 0 ? l + n : l] + a[h >= n ? h - n : h]); }
            r[i] = q;
        }
        return r;
    };
    auto pgnorm = [&] { double q = 0; for (int i = 0; i < n; ++i) q = std::max(q, std::fabs(std::clamp(c[i] - g[i], -bound[i], bound[i]) - c[i])); return q; };
    while (it < max_iter) {
        for (int i = 0; i < n; ++i) fr[i] = !((c[i] >= bound[i] - 1e-12 && g[i] < 0) || (c[i] <= -bound[i] + 1e-12 && g[i] > 0));
        auto fdot = [&](const Vec& a, const Vec& b) { double s = 0; for (int i = 0; i < n; ++i) if (fr[i]) s += a[i] * b[i]; return s; };
        for (int i = 0; i < n; ++i) d[i] = fr[i] ? -g[i] : 0;  // two-loop recursion on the free variables
        for (int q = (int)S.size() - 1; q >= 0; --q) {
            const double sy = fdot(S[q], Y[q]); al[q] = sy > 0 ? fdot(S[q], d) / sy : 0;
            for (int i = 0; i < n; ++i) if (fr[i]) d[i] -= al[q] * Y[q][i];
        }
        d = metric(d);
        if (!S.empty()) {
            Vec yf = Y.back(); for (int i = 0; i < n; ++i) if (!fr[i]) yf[i] = 0;
            const double sy = fdot(S.back(), yf), yy = fdot(yf, metric(yf));
            if (sy > 0 && yy > 0) for (double& q : d) q *= sy / yy;
        }
        for (size_t q = 0; q < S.size(); ++q) {
            const double sy = fdot(S[q], Y[q]); if (sy <= 0) continue;
            const double be = fdot(Y[q], d) / sy;
            for (int i = 0; i < n; ++i) if (fr[i]) d[i] += (al[q] - be) * S[q][i];
        }
        double dm = 0; for (double q : d) dm = std::max(dm, std::fabs(q));
        if (dm == 0) break;
        double a = std::min(1.0, max_step / dm); if (fresh) a = std::min(a, .05 / dm);   // first step moves 5 cm
        bool ok = false; double fn = f;
        for (int ls = 0; ls < 25; ++ls, a *= .5) {             // backtrack along the projected ray
            double pred = 0;
            for (int i = 0; i < n; ++i) { x[i] = std::clamp(c[i] + a * d[i], -bound[i], bound[i]); pred += g[i] * (x[i] - c[i]); }
            if (pred >= 0) continue;
            fn = fun(x, gn);
            if (fn <= f + 1e-4 * pred) { ok = true; break; }
        }
        if (!ok) { if (fresh) break; S.clear(); Y.clear(); fresh = true; continue; }     // retry once as steepest descent
        Vec s(n), y(n); for (int i = 0; i < n; ++i) { s[i] = x[i] - c[i]; y[i] = gn[i] - g[i]; }
        if (dot(s, y) > 1e-10 * dot(y, y) * 1e-3) { S.push_back(s); Y.push_back(y); if ((int)S.size() > mem) { S.pop_front(); Y.pop_front(); } }
        const double gain = f - fn; c = x; g = gn; f = fn; ++it; fresh = false;
        on_accept(c, f);
        slow = gain < ftol * std::fabs(f) ? slow + 1 : 0;
        if (slow >= 10) break;                                 // ten tiny gains in a row
    }
    return {f, it, pgnorm()};
}
