// Centerline from track.csv, resampled on any evenly spaced mesh with periodic cubic splines.
#pragma once
#include <vector>
#include "car.hpp"
using Vec = std::vector<double>;

// Second derivatives of the periodic interpolating cubic spline through y on an even grid h.
inline Vec spline_m(const Vec& y, double h) {
    const int n = (int)y.size(); Vec m(n, 0.0), r(n);
    for (int i = 0; i < n; ++i) r[i] = 6 * (y[(i + 1) % n] - 2 * y[i] + y[(i + n - 1) % n]) / (h * h);
    for (int it = 0; it < 60; ++it)                            // Gauss-Seidel on (1,4,1): error shrinks > 3x a sweep
        for (int i = 0; i < n; ++i) m[i] = .25 * (r[i] - m[(i + 1) % n] - m[(i + n - 1) % n]);
    return m;
}

struct Track {
    int n0 = 0, n = 0; double L = 0, h = 0;                    // csv points, mesh points, centerline length, mesh step
    Vec s0, x0, y0, z0, nx0, ny0;                              // csv columns kept for output
    Vec k, dk, hw, dz;                                         // mesh: curvature, its slope, half width, dz/ds
};

// refine = mesh points per csv point (0.5, 1, 2, 4, ...). width_delta is added to the FULL road width.
inline Track load_track(const std::string& file, double refine, double width_delta) {
    std::ifstream f(file); if (!f) throw std::runtime_error("cannot open " + file);
    std::string line; std::getline(f, line);
    Track t; Vec k0, w0;
    while (std::getline(f, line)) {
        double c[8]; std::replace(line.begin(), line.end(), ',', ' '); std::stringstream ss(line);
        for (double& q : c) if (!(ss >> q)) throw std::runtime_error("bad row in " + file);
        t.s0.push_back(c[0]); t.x0.push_back(c[1]); t.y0.push_back(c[2]); t.z0.push_back(c[3]);
        t.nx0.push_back(c[4]); t.ny0.push_back(c[5]); k0.push_back(c[6]); w0.push_back(c[7] + .5 * width_delta);
    }
    t.n0 = (int)k0.size(); const double h0 = t.s0[1]; t.L = h0 * t.n0;
    t.n = int(std::lround(t.n0 * refine)); t.h = t.L / t.n;
    const Vec mk = spline_m(k0, h0), mz = spline_m(t.z0, h0);
    t.k.resize(t.n); t.dk = t.hw = t.dz = t.k;
    for (int i = 0; i < t.n; ++i) {
        const double q = i * (double)t.n0 / t.n; int j = int(q + 1e-9); const double b = std::max(0.0, q - j), a = 1 - b;
        const int e = (j + 1) % t.n0; const double h2 = h0 * h0 / 6;
        auto val = [&](const Vec& y, const Vec& m) { return a * y[j] + b * y[e] + h2 * ((a * a * a - a) * m[j] + (b * b * b - b) * m[e]); };
        auto der = [&](const Vec& y, const Vec& m) { return (y[e] - y[j]) / h0 + h0 / 6 * ((3 * b * b - 1) * m[e] - (3 * a * a - 1) * m[j]); };
        t.k[i] = val(k0, mk); t.dk[i] = der(k0, mk); t.dz[i] = der(t.z0, mz);
        t.hw[i] = a * w0[j] + b * w0[e];                       // linear: never wider than the data
    }
    return t;
}
