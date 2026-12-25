// Two-degree-of-freedom deck section: vertical h (down +) and twist alpha (windward edge up +).
#pragma once
#include "derivatives.hpp"
#include "params.hpp"
#include <array>
#include <complex>
struct Aero {                       // self-excited forces per metre: L = Lhd h' + Lad a' + La a + Lh h ; same for M
  double Lhd, Lad, La, Lh, Mhd, Mad, Ma, Mh;
};
// Force coefficients when heave oscillates at wh and twist at wa (rad/s) in wind U.
Aero aero_coeffs(const Params& p, const Derivatives& d, double U, double wh, double wa);
struct ModeRoot { double omega, zeta; };           // oscillation frequency and TOTAL damping ratio
struct Roots { ModeRoot heave, twist; };
// Eigenvalues of the coupled section, iterating each branch until K uses its own frequency.
Roots section_roots(const Params& p, const Derivatives& d, double U, double fh, double ft);
// Twist only: total damping ratio from zeta - rho B^4 A2/(2 I).
double twist_damping_1dof(const Params& p, const Derivatives& d, double U, double ft);
// Lowest wind speed where the total twist damping crosses from + to -.
double critical_speed(const Params& p, const Derivatives& d, double fh, double ft, bool coupled);
// Vertical frequency of the n-half-wave mode: cable tension + girder bending.
double vertical_frequency(const Params& p, int n);
