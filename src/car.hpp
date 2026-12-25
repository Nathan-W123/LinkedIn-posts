// Car parameters (read from a flat JSON file) and the tyre-force limits.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>

using KV = std::map<std::string, double>;

// Reads every  "key": number  pair of a flat JSON object. String values are skipped.
inline KV read_flat_json(const std::string& file) {
    std::ifstream f(file);
    if (!f) throw std::runtime_error("cannot open " + file);
    std::stringstream ss; ss << f.rdbuf();
    const std::string t = ss.str();
    KV kv;
    size_t i = 0;
    auto read_string = [&](size_t& p) {          // p at the opening quote; leaves p after the closing one
        std::string r;
        for (++p; p < t.size() && t[p] != '"'; ++p) { if (t[p] == '\\') ++p; r += t[p]; }
        ++p; return r;
    };
    while ((i = t.find('"', i)) != std::string::npos) {
        const std::string key = read_string(i);
        i = t.find(':', i);
        if (i == std::string::npos) break;
        for (++i; i < t.size() && isspace((unsigned char)t[i]);) ++i;
        if (t[i] == '"') { read_string(i); continue; }
        char* end; const double v = std::strtod(t.c_str() + i, &end);
        if (end == t.c_str() + i) throw std::runtime_error("bad number for " + key);
        kv[key] = v; i = end - t.c_str();
    }
    return kv;
}

// Net acceleration [m/s^2] and its partial derivatives wrt u = v^2 and |kappa|.
struct Acc { double a, au, ak; };

struct Car {
    double m, W, kl, kd, crr, Pw;                // mass, weight, downforce/u, drag/u, rolling coeff, wheel power
    double x0, x1, y0, y1;                       // mu = x0 + x1 * (load per tyre)
    double rw, ra, hl;                           // rear share of weight, of downforce; cg height / wheelbase
    double half_car, margin, g;
    static constexpr double FZ_LO = 500, FZ_HI = 12000;   // load range where mu is extrapolated; flat outside
    static constexpr double U_MAX = 115.0 * 115.0;        // no speed above this is ever considered

    explicit Car(const KV& kv) {
        auto p = [&](const char* k) { auto it = kv.find(k);
            if (it == kv.end()) throw std::runtime_error(std::string("car: missing ") + k);
            return it->second; };
        g = p("g"); m = p("mass_kg"); W = m * g;
        kl = .5 * p("rho_air") * p("ClA_m2"); kd = .5 * p("rho_air") * p("CdA_m2");
        crr = p("Crr"); Pw = p("power_unit_W") * p("driveline_efficiency");
        const double F1 = p("Fz1_N"), F2 = p("Fz2_N");
        x1 = (p("mu_x_at_Fz2") - p("mu_x_at_Fz1")) / (F2 - F1); x0 = p("mu_x_at_Fz1") - x1 * F1;
        y1 = (p("mu_y_at_Fz2") - p("mu_y_at_Fz1")) / (F2 - F1); y0 = p("mu_y_at_Fz1") - y1 * F1;
        rw = p("cg_to_front_axle_m") / p("wheelbase_m"); ra = p("cp_to_front_axle_m") / p("wheelbase_m");
        hl = p("cg_height_m") / p("wheelbase_m");
        half_car = .5 * p("car_width_m"); margin = p("wall_margin_m");
    }
    double load(double u) const { return W + kl * u; }
    double mux(double N) const { return x0 + x1 * std::clamp(.25 * N, FZ_LO, FZ_HI); }
    double muy(double N) const { return y0 + y1 * std::clamp(.25 * N, FZ_LO, FZ_HI); }
    double resist(double u) const { return kd * u + crr * load(u); }

    // Highest u with m u k <= mu_y(N) N, a quadratic in u because N and mu are linear. du = d(ulim)/dk.
    double ulim(double k, double& du) const {
        const double a = .25 * y1 * kl * kl, b = y0 * kl + .5 * y1 * W * kl - m * k, c = y0 * W + .25 * y1 * W * W;
        const double den = -b + std::sqrt(b * b - 4 * a * c), u = den > 0 ? 2 * c / den : 1e30;
        if (u >= U_MAX) { du = 0; return U_MAX; }
        du = m * u / (2 * a * u + b);
        return u;
    }

    // Tyre force left for driving/braking: s = sqrt(1 - (Fy / (mu_y N))^2), with derivatives.
    struct Grip { double N, mx, mxu, s, su, sk; };
    Grip grip(double u, double k) const {
        Grip q; q.N = load(u);
        const double fz = .25 * q.N; const bool in = fz > FZ_LO && fz < FZ_HI;
        q.mx = mux(q.N); q.mxu = in ? .25 * x1 * kl : 0;
        const double my = muy(q.N), myu = in ? .25 * y1 * kl : 0, cap = my * q.N, r = m * u * k / cap, s2 = 1 - r * r;
        if (s2 < 1e-11) { q.s = q.su = q.sk = 0; return q; }     // on the lateral limit: it stays there
        q.s = std::sqrt(s2);
        const double ru = m * k / cap - r * (myu * q.N + my * kl) / cap, rk = m * u / cap;
        q.su = -r * ru / q.s; q.sk = -r * rk / q.s;
        return q;
    }
    double drive_traction(double u, double k) const {
        const Grip q = grip(u, k); const double c = q.mx * q.s;
        return c * (W * rw + kl * u * ra) / (1 - c * hl);
    }
    // Strongest acceleration: rear-axle traction (load transfer h/L*Fx solved in closed form) or power.
    Acc drive(double u, double k) const {
        const Grip q = grip(u, k);
        const double c = q.mx * q.s, cu = q.mxu * q.s + q.mx * q.su, ck = q.mx * q.sk;
        const double N0 = W * rw + kl * u * ra, d = 1 / (1 - c * hl);
        double F = c * N0 * d, Fu = cu * N0 * d * d + c * kl * ra * d, Fk = ck * N0 * d * d;
        const double Fp = Pw / std::sqrt(std::max(u, 1e-6));
        if (Fp < F) { F = Fp; Fu = -.5 * Fp / u; Fk = 0; }
        return {(F - resist(u)) / m, (Fu - kd - crr * kl) / m, Fk / m};
    }
    // Strongest braking: all four tyres, ideal balance.
    Acc brake(double u, double k) const {
        const Grip q = grip(u, k);
        const double F = q.mx * q.N * q.s;
        const double Fu = q.mxu * q.N * q.s + q.mx * kl * q.s + q.mx * q.N * q.su, Fk = q.mx * q.N * q.sk;
        return {(-F - resist(u)) / m, (-Fu - kd - crr * kl) / m, -Fk / m};
    }
    // Whole-car ellipse usage at speed^2 u for a longitudinal acceleration ax (grade part already removed).
    double usage(double u, double k, double ax) const {
        const double N = load(u), fx = (m * ax + resist(u)) / (mux(N) * N), fy = m * u * k / (muy(N) * N);
        return std::sqrt(fx * fx + fy * fy);
    }
};
