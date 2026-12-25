// Builds a two-layer planet (iron core, rock mantle) in hydrostatic balance.
#pragma once
#include <string>
#include "particles.hpp"

struct Profile {                        // from the centre outward, spaced evenly in enclosed mass^(1/3)
    std::vector<double> m, r, rho, P, u;
    double R, Mcore, Rcore;
};
// Each layer lies on an adiabat that passes through temperature Tsurf at zero pressure.
Profile solve_profile(double M, double core_fraction, double Tsurf);
void write_profile(const std::string& path, const Profile& pr);
// Equal-mass particles on spherical shells that follow the profile.
Particles place_particles(const Profile& pr, double mpart, uint8_t body, unsigned seed);
