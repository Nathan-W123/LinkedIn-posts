// Smoothed particle hydrodynamics: density, pressure forces, shock heating.
#pragma once
#include "particles.hpp"
#include "tree.hpp"

struct SphParams {
    double alpha = 1.5, beta = 3.0;   // artificial viscosity (Canup 2004: alpha 1.5, beta = 2 alpha)
    bool balsara = true;              // switch viscosity off in pure shear (Balsara 1995)
    double hmax = 3.0;                // cap on smoothing length for lone debris
};
// Solves h = ETA_H (m/rho)^(1/3) for every particle, then sets rho, P, c and the Balsara factor.
void sph_density(Particles& p, Tree& t, const SphParams& s);
// Adds pressure and viscous accelerations, and sets du/dt and the signal speed.
void sph_forces(Particles& p, const Tree& t, const SphParams& s);
