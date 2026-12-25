// Tillotson (1962) equation of state for rock (olivine) and iron, plus an ideal gas for the
// blast-wave test. Form and parameter values: Table A1 and eqs A1-A2 of Reinhardt & Stadel 2017
// (arXiv:1701.08296); olivine from Marinova et al. 2011, iron from Benz et al. 1987.
#pragma once
#include <algorithm>
#include <cmath>
#include "units.hpp"

enum Material : unsigned char { IRON = 0, ROCK = 1, GAS = 2 };

struct Tillotson {
    double rho0, a, b, A, B, u0, u_iv, u_cv, alpha, beta;
};
// u0, u_iv (start of vaporization) and u_cv (complete vaporization) are in MJ/kg.
constexpr Tillotson TILL[2] = {
    {7860 * units::kgm3, 0.5, 1.5, 128 * units::GPa, 105 * units::GPa, 9.5, 1.42, 8.45, 5, 5},
    {3500 * units::kgm3, 0.5, 1.4, 131 * units::GPa, 49 * units::GPa, 550, 4.5, 15.0, 5, 5},
};
constexpr double GAMMA_GAS = 5.0 / 3.0;
constexpr double C2_MIN = 0.25;   // (0.5 km/s)^2 sound-speed floor where the cold expanded branch is unstable

struct EosResult { double P, c2; };

// Condensed / cold-expanded branch, with derivatives.
inline void till_cold(const Tillotson& t, double rho, double u, double& P, double& Pr, double& Pu) {
    const double eta = rho / t.rho0, mu = eta - 1, w = u / (t.u0 * eta * eta) + 1;
    P = (t.a + t.b / w) * rho * u + t.A * mu + t.B * mu * mu;
    const double dw_drho = -2 * (w - 1) / rho, dw_du = 1 / (t.u0 * eta * eta);
    Pr = (t.a + t.b / w) * u - t.b * rho * u / (w * w) * dw_drho + (t.A + 2 * t.B * mu) / t.rho0;
    Pu = (t.a + t.b / w) * rho - t.b * rho * u / (w * w) * dw_du;
}
// Hot expanded (vapor) branch, with derivatives.
inline void till_hot(const Tillotson& t, double rho, double u, double& P, double& Pr, double& Pu) {
    const double eta = rho / t.rho0, mu = eta - 1, w = u / (t.u0 * eta * eta) + 1;
    const double z = 1 / eta - 1, dz = -t.rho0 / (rho * rho);
    const double e1 = std::exp(-t.alpha * z), e2 = std::exp(-t.beta * z * z);
    const double dw_drho = -2 * (w - 1) / rho, dw_du = 1 / (t.u0 * eta * eta);
    const double br = t.b * rho * u / w + t.A * mu * e1;
    const double br_r = t.b * u / w - t.b * rho * u / (w * w) * dw_drho + t.A * e1 * (1 / t.rho0 - mu * t.alpha * dz);
    const double br_u = t.b * rho / w - t.b * rho * u / (w * w) * dw_du;
    P = t.a * rho * u + br * e2;
    Pr = t.a * u + br_r * e2 - br * e2 * 2 * t.beta * z * dz;
    Pu = t.a * rho + br_u * e2;
}

inline EosResult eos(unsigned char mat, double rho, double u) {
    if (mat == GAS) {
        const double P = (GAMMA_GAS - 1) * rho * u;
        return {P, GAMMA_GAS * P / rho};
    }
    const Tillotson& t = TILL[mat];
    double P, Pr, Pu;
    if (rho >= t.rho0 || u <= t.u_iv) {
        till_cold(t, rho, u, P, Pr, Pu);
        // Stretched cold matter would pull itself together (negative pressure) and clump
        // unphysically in SPH, so it is set to zero, as in Reinhardt & Stadel 2017.
        if (rho < t.rho0 && P < 0) return {0.0, C2_MIN};
    } else if (u >= t.u_cv) {
        till_hot(t, rho, u, P, Pr, Pu);
    } else {
        double Pc, Prc, Puc, Ph, Prh, Puh;
        till_cold(t, rho, u, Pc, Prc, Puc);
        till_hot(t, rho, u, Ph, Prh, Puh);
        // The cold branch tends to B - A = -80 GPa in thin gas. Mixing that in kills the pressure of
        // partly vaporized rock and makes the sound speed explode, so the zero floor applies here too.
        if (Pc < 0) Pc = Prc = Puc = 0;
        const double f = (u - t.u_iv) / (t.u_cv - t.u_iv);
        P = f * Ph + (1 - f) * Pc;
        Pr = f * Prh + (1 - f) * Prc;
        Pu = f * Puh + (1 - f) * Puc + (Ph - Pc) / (t.u_cv - t.u_iv);
    }
    return {P, std::max(Pr + P / (rho * rho) * Pu, C2_MIN)};   // c^2 = dP/drho at constant entropy
}
