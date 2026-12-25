#include "planet.hpp"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <random>
#include <stdexcept>
#include "eos.hpp"
#include "kernel.hpp"
#include "units.hpp"

// Specific heats used only to turn the starting temperature into internal energy, J/kg/K -> MJ/kg/K.
// Iron: Reinhardt & Stadel 2017 Table A1. Rock: 1000, a round value for hot silicates (Dulong-Petit
// limit for forsterite, 3R per mole of atoms, is 1240; low-temperature values are near 840).
static constexpr double CV[2] = {449e-6, 1000e-6};

struct Adiabat {                        // P and u against density at constant entropy
    std::vector<double> rho, P, u;
    Adiabat(uint8_t mat, double T) {
        double uu = CV[mat] * T, lo = 0.5 * TILL[mat].rho0, hi = 1.2 * TILL[mat].rho0;
        for (int i = 0; i < 80; i++) {  // density at which pressure vanishes
            const double mid = 0.5 * (lo + hi);
            (eos(mat, mid, uu).P > 0 ? hi : lo) = mid;
        }
        double r = hi; const double dr = TILL[mat].rho0 * 2e-4;
        while (r < 6 * TILL[mat].rho0) {
            rho.push_back(r); P.push_back(eos(mat, r, uu).P); u.push_back(uu);
            const double k1 = eos(mat, r, uu).P / (r * r), rm = r + dr / 2;
            uu += dr * eos(mat, rm, uu + k1 * dr / 2).P / (rm * rm);     // du = P/rho^2 drho
            r += dr;
        }
    }
    void at(double p, double& r, double& uu) const {
        if (p <= P[0]) { r = rho[0]; uu = u[0]; return; }
        const size_t k = std::min<size_t>(std::upper_bound(P.begin(), P.end(), p) - P.begin(), P.size() - 1);
        const double f = (p - P[k - 1]) / (P[k] - P[k - 1]);
        r = rho[k - 1] + f * (rho[k] - rho[k - 1]); uu = u[k - 1] + f * (u[k] - u[k - 1]);
    }
};

Profile solve_profile(double M, double fc, double T) {
    const Adiabat ad[2] = {Adiabat(IRON, T), Adiabat(ROCK, T)};
    const double Mc = fc * M;
    const int N = 4000;
    Profile pr;
    auto shoot = [&](double Pc, bool keep) {     // integrate outward in mass; returns surface pressure
        double r, u; ad[0].at(Pc, r, u);
        double m = M * 1e-9, R = std::cbrt(3 * m / (4 * M_PI * r)), P = Pc;
        if (keep) pr = {};
        for (int k = 1; k <= N; k++) {
            const double m1 = M * std::max(1e-9, std::pow(double(k) / N, 3)), dm = m1 - m;
            auto f = [&](double mm, double RR, double PP, double& dR, double& dP) {
                double rr, uu; ad[mm < Mc ? 0 : 1].at(PP, rr, uu);
                dR = 1 / (4 * M_PI * RR * RR * rr); dP = -units::G * mm / (4 * M_PI * std::pow(RR, 4));
            };
            double a, b, c, d;
            f(m, R, P, a, b); f(m + dm / 2, R + a * dm / 2, P + b * dm / 2, c, d);
            R += c * dm; P += d * dm; m = m1;
            if (P < 0 && !keep) return P;
            if (keep) {
                double rr, uu; ad[m <= Mc ? 0 : 1].at(P, rr, uu);
                pr.m.push_back(m); pr.r.push_back(R); pr.rho.push_back(rr); pr.P.push_back(std::max(P, 0.0)); pr.u.push_back(uu);
                if (m <= Mc) pr.Rcore = R;
            }
        }
        return P;
    };
    double lo = 1e-3, hi = 3.0;
    if (shoot(hi, false) < 0) throw std::runtime_error("planet too massive for the pressure bracket");
    for (int i = 0; i < 70; i++) { const double mid = std::sqrt(lo * hi); (shoot(mid, false) > 0 ? hi : lo) = mid; }
    shoot(hi, true);
    pr.R = pr.r.back(); pr.Mcore = Mc;
    return pr;
}

void write_profile(const std::string& path, const Profile& pr) {
    FILE* f = fopen(path.c_str(), "w");
    if (!f) throw std::runtime_error("cannot open " + path);
    fprintf(f, "r_km,m_earth,rho_kgm3,P_GPa,u_MJkg\n");
    for (size_t i = 19; i < pr.r.size(); i += 20)
        fprintf(f, "%.2f,%.6f,%.1f,%.3f,%.4f\n", pr.r[i] * 1e3, pr.m[i] / units::M_EARTH, pr.rho[i] * 1e6, pr.P[i] * 1e3, pr.u[i]);
    fclose(f);
}

Particles place_particles(const Profile& pr, double mp, uint8_t body, unsigned seed) {
    std::mt19937_64 rng(seed);
    std::normal_distribution<double> gauss;
    auto lookup = [&](double m, const std::vector<double>& v) {
        const size_t k = std::clamp<size_t>(std::lower_bound(pr.m.begin(), pr.m.end(), m) - pr.m.begin(), 1, pr.m.size() - 1);
        return v[k - 1] + std::clamp((m - pr.m[k - 1]) / (pr.m[k] - pr.m[k - 1]), 0.0, 1.0) * (v[k] - v[k - 1]);
    };
    const long ncore = std::lround(pr.Mcore / mp), ntot = std::lround(pr.m.back() / mp);
    Particles p; p.resize(ntot);
    long i = 0;
    auto layer = [&](long end, uint8_t mat) {
        // March outward with shells about one particle spacing thick; the last shell takes the remainder.
        while (i < end) {
            const double m0 = i * mp, r0 = i ? lookup(m0, pr.r) : 0, d = std::cbrt(mp / lookup(m0 + 0.5 * mp, pr.rho));
            const double r1 = r0 + d;
            long n = std::max(1L, std::lround(4 * M_PI / 3 * (r1 * r1 * r1 - r0 * r0 * r0) * lookup(m0 + mp, pr.rho) / mp));
            if (i + n > end || end - i - n < n / 2) n = end - i;
            const double mm = (i + 0.5 * n) * mp, r = n == 1 && i == 0 ? 0 : lookup(mm, pr.r);
            double q[4], s = 0;                                   // random rotation of a Fibonacci sphere
            for (double& v : q) { v = gauss(rng); s += v * v; }
            for (double& v : q) v /= std::sqrt(s);
            const double w = q[0], a = q[1], b = q[2], c = q[3];
            for (long k = 0; k < n; k++, i++) {
                const double z = 1 - (2 * k + 1.0) / n, ph = k * M_PI * (3 - std::sqrt(5.0)), t = std::sqrt(1 - z * z);
                const double X = t * std::cos(ph), Y = t * std::sin(ph);
                p.x[i] = r * ((1 - 2 * (b * b + c * c)) * X + 2 * (a * b - c * w) * Y + 2 * (a * c + b * w) * z);
                p.y[i] = r * (2 * (a * b + c * w) * X + (1 - 2 * (a * a + c * c)) * Y + 2 * (b * c - a * w) * z);
                p.z[i] = r * (2 * (a * c - b * w) * X + 2 * (b * c + a * w) * Y + (1 - 2 * (a * a + b * b)) * z);
                p.u[i] = lookup(mm, pr.u); p.m[i] = mp;
                p.h[i] = ETA_H * std::cbrt(mp / lookup(mm, pr.rho));
                p.mat[i] = mat; p.body[i] = body; p.id[i] = i;
            }
        }
    };
    layer(ncore, IRON); layer(ntot, ROCK);
    return p;
}
