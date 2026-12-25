// Fastest speed profile along a fixed path (|kappa| at nodes, path length of each segment) + exact adjoint.
//
// Unknown u = v^2. Trapezoidal rule on every segment: u1 - u0 = ds (a0 + a1), second order.
// Node value = min(lateral limit, forward step at full drive, backward step at full braking).
// tau > 0 rounds the corners of those minima (never above the true minimum). Only the optimiser uses it, as a
// continuation tau -> 0, because the exact lap time has kinks; every reported number uses tau = 0.
#pragma once
#include <vector>
#include "car.hpp"
using Vec = std::vector<double>;

// Rounded minimum: equals min(a,b) once |a-b| >= d. wa, wb, wd = partial derivatives.
inline double smin(double a, double b, double d, double& wa, double& wb, double& wd) {
    const double e = std::fabs(a - b); wd = 0;
    if (e >= d) { wa = a < b; wb = !(a < b); return std::min(a, b); }
    const double q = .5 * (d - e) / d; wd = -.25 * (d * d - e * e) / (d * d);
    if (a < b) { wa = 1 - q; wb = q; } else { wa = q; wb = 1 - q; }
    return std::min(a, b) - q * q * d;
}

enum : char { CAP = 0, FWD = 1, BACK = 2 };      // which limit set the node speed

struct Profile {
    const Car& car;
    int n; bool periodic;
    Vec k, ds, ga;                               // |kappa|, segment length i->i+1, grade acceleration (-g sin theta)
    Vec lim, dlim, uf, u, v, ax;                 // lateral limit, its derivative, forward pass, final u, speed, accel
    std::vector<char> tf, ty;                    // limit type after the forward pass / final
    double T = 0, tau = 0;
    Vec xf, xb, wf, wl, wfd, wb, wu, wbd;        // raw steps and the weights of each minimum
    double max_clamp = 0;                        // largest change made to a switch-node acceleration (reporting)
    Vec gk, gds, gga;                            // dT/dk, dT/dds, dT/dga

    Profile(const Car& c, int n_, bool per) : car(c), n(n_), periodic(per), k(n), ds(n), ga(n, 0.0), lim(n), dlim(n),
        uf(n), u(n), v(n), ax(n), tf(n), ty(n),
        xf(n), xb(n), wf(n), wl(n), wfd(n), wb(n), wu(n), wbd(n), gk(n), gds(n), gga(n) {}
    int nx(int i) const { return i + 1 == n ? 0 : i + 1; }
    int pv(int i) const { return i ? i - 1 : n - 1; }

    // Solve x = c + dir * d * a(x). Above the lateral limit hi no drive/brake force is left and the equation is linear.
    template <class A> static void step(double c, double d, double dir, double hi, double guess, A acc, double& x) {
        auto f = [&](double z, double& fz) { const Acc q = acc(z); fz = z - c - dir * d * q.a; return 1 - dir * d * q.au; };
        double fh; const double dh = f(hi, fh);
        if (fh <= 0) { x = hi - fh / dh; return; }
        double lo = 0, up = hi; x = std::clamp(guess, 1e-3 * hi, hi * (1 - 1e-6));
        for (int it = 0; it < 80; ++it) {
            double fz; const double df = f(x, fz);
            (fz > 0 ? up : lo) = x;
            double y = df > 0 ? x - fz / df : -1;
            if (!(y > lo && y < up)) y = .5 * (lo + up);
            const double e = std::fabs(y - x); x = y;
            if (e < 1e-13 * hi) break;
        }
    }
    // v0, v1: start / end speed of an open path (ignored when periodic).
    double solve(double v0 = 0, double v1 = 0) {
        for (int i = 0; i < n; ++i) lim[i] = car.ulim(k[i], dlim[i]);
        if (!periodic) { lim[0] = std::min(lim[0], v0 * v0); lim[n - 1] = std::min(lim[n - 1], v1 * v1); }
        const int st = periodic ? int(std::min_element(lim.begin(), lim.end()) - lim.begin()) : 0;
        const int loops = periodic ? 400 : 1, span = periodic ? n : n - 1;
        uf[st] = lim[st]; tf[st] = CAP; wf[st] = 0; wl[st] = 1; wfd[st] = 0;
        for (int L = 0; L < loops; ++L) {                      // repeat laps until the flying lap closes
            const double old = uf[st];
            for (int j = 1, p = st; j <= span; ++j) {
                const int i = nx(p);
                const double a0 = car.drive(uf[p], k[p]).a + ga[p], d = ds[p];
                step(uf[p] + d * (a0 + ga[i]), d, +1, lim[i], uf[p] + 2 * d * a0,
                                    [&](double z) { return car.drive(z, k[i]); }, xf[i]);
                uf[i] = smin(xf[i], lim[i], tau * lim[i], wf[i], wl[i], wfd[i]); tf[i] = wf[i] > .5 ? FWD : CAP; p = i;
            }
            if (std::fabs(uf[st] - old) <= 1e-13 * old) break;
        }
        u = uf; ty = tf; std::fill(wb.begin(), wb.end(), 0.0); std::fill(wbd.begin(), wbd.end(), 0.0); std::fill(wu.begin(), wu.end(), 1.0);
        const int en = periodic ? st : n - 1;
        for (int L = 0; L < loops; ++L) {
            const double old = u[en];
            for (int j = 1, p = en; j <= span; ++j) {
                const int i = pv(p);
                const double b1 = car.brake(u[p], k[p]).a + ga[p], d = ds[i];
                step(u[p] - d * (b1 + ga[i]), d, -1, lim[i], u[p] - 2 * d * b1,
                                    [&](double z) { return car.brake(z, k[i]); }, xb[i]);
                u[i] = smin(xb[i], uf[i], tau * lim[i], wb[i], wu[i], wbd[i]); ty[i] = wb[i] > .5 ? char(BACK) : tf[i]; p = i;
            }
            if (std::fabs(u[en] - old) <= 1e-13 * old) break;
        }
        for (int i = 0; i < n; ++i) v[i] = std::sqrt(u[i]);
        T = 0;
        for (int i = 0; i < span; ++i) T += 2 * ds[i] / (v[i] + v[nx(i)]);
        return T;
    }

    // Reverse sweep of solve(): exact derivative of the discrete lap time (periodic paths only).
    void adjoint() {
        Vec lam(n, 0.0);
        std::fill(gk.begin(), gk.end(), 0.0); std::fill(gga.begin(), gga.end(), 0.0);
        for (int i = 0; i < n; ++i) {
            const int j = nx(i); const double q = v[i] + v[j], w = -2 * ds[i] / (q * q);
            gds[i] = 2 / q; lam[i] += w / (2 * v[i]); lam[j] += w / (2 * v[j]);
        }
        Vec out(n, 0.0);                                       // sensitivity handed over to the forward pass
        const double tiny = 1e-15;
        // Backward pass reversed: go round until nothing is carried on (a node on the lateral limit stops the chain).
        const int c = int(std::max_element(u.begin(), u.end()) - u.begin());
        for (int j = 0, i = c, quiet = 0; j < 400 * n && quiet < n; ++j, i = nx(i)) {
            const double l = lam[i]; lam[i] = 0;
            if (std::fabs(l) < tiny) { ++quiet; continue; }
            quiet = 0; out[i] += l * wu[i]; gk[i] += l * wbd[i] * tau * dlim[i];
            if (wb[i] == 0) continue;
            const int p = nx(i); const double d = ds[i];       // x_i = u_p - d (b_i + b_p)
            const Acc b0 = car.brake(xb[i], k[i]), b1 = car.brake(u[p], k[p]);
            const double q = l * wb[i] / (1 + d * b0.au);
            lam[p] += q * (1 - d * b1.au);
            gk[i] -= q * d * b0.ak; gk[p] -= q * d * b1.ak;
            gds[i] -= q * (b0.a + b1.a + ga[i] + ga[p]); gga[i] -= q * d; gga[p] -= q * d;
        }
        for (int j = 0, i = c, quiet = 0; j < 400 * n && quiet < n; ++j, i = pv(i)) {
            const double l = out[i]; out[i] = 0;
            if (std::fabs(l) < tiny) { ++quiet; continue; }
            quiet = 0; gk[i] += l * (wl[i] + wfd[i] * tau) * dlim[i];
            if (wf[i] == 0) continue;
            const int p = pv(i); const double d = ds[p];       // x_i = u_p + d (g_p + g_i)
            const Acc g0 = car.drive(uf[p], k[p]), g1 = car.drive(xf[i], k[i]);
            const double q = l * wf[i] / (1 - d * g1.au);
            out[p] += q * (1 + d * g0.au);
            gk[p] += q * d * g0.ak; gk[i] += q * d * g1.ak;
            gds[p] += q * (g0.a + g1.a + ga[p] + ga[i]); gga[p] += q * d; gga[i] += q * d;
        }
    }

    // Node accelerations consistent with the trapezoidal rule; at a drive<->brake switch the mean of both sides.
    void node_accel() {
        max_clamp = 0;
        for (int i = 0; i < n; ++i) {
            const int a = pv(i), b = nx(i);
            const double g = car.drive(u[i], k[i]).a + ga[i], br = car.brake(u[i], k[i]).a + ga[i];
            const double al = (u[i] - u[a]) / (2 * ds[a]), ar = (u[b] - u[i]) / (2 * ds[i]);
            if (ty[i] == CAP && lim[i] < Car::U_MAX) ax[i] = -car.resist(u[i]) / car.m + ga[i];   // all grip used sideways
            else if (ty[i] == FWD && ty[b] == FWD) ax[i] = g;
            else if (ty[i] == BACK && ty[a] == BACK) ax[i] = br;
            else { const double mean = .5 * (al + ar); ax[i] = std::clamp(mean, br, g);
                   max_clamp = std::max(max_clamp, std::fabs(ax[i] - mean)); }
        }
    }
    // Largest amount by which any segment beats its drive or brake limit [m/s^2]; should be round-off.
    double max_violation() const {
        double w = 0;
        for (int i = 0; i < (periodic ? n : n - 1); ++i) {
            const int j = nx(i); const double a = (u[j] - u[i]) / (2 * ds[i]), G = .5 * (ga[i] + ga[j]);
            w = std::max(w, a - G - .5 * (car.drive(u[i], k[i]).a + car.drive(u[j], k[j]).a));
            w = std::max(w, .5 * (car.brake(u[i], k[i]).a + car.brake(u[j], k[j]).a) + G - a);
        }
        return w;
    }
};
