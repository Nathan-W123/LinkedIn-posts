// Null geodesics of the Kerr metric (G = c = M = 1), traced backward from a camera.
//
// Separated equations in Mino time tau, photon energy scaled to 1, lam = L_z/E,
// eta = Carter constant / E^2.  With w = 1/r and n = unit vector of the angular
// position, both parts become smooth second-order systems:
//
//   w'^2 = W(w) = 1 + (a^2-eta-lam^2) w^2 + 2((a-lam)^2+eta) w^3 - a^2 eta w^4
//   w''  = W'(w)/2                           (this is R(r)/r^4, R below)
//   n''  = -(|n'|^2 + a^2 n_z^2) n + a^2 n_z z_hat
//
// R(r) = (r^2+a^2-a lam)^2 - Delta((lam-a)^2+eta).  Nothing is singular at the
// horizon, at the poles, or at infinity (w = 0), and turning points need no
// sign switching.  The only quantity with a horizon singularity is the radial
// part of the azimuth, carried separately as psi:  phi = atan2(n_y,n_x) + psi.
#pragma once
#include <cmath>
#include <algorithm>

namespace kerr {
constexpr int N = 9;              // w w' | n(3) n'(3) | psi
constexpr int MAXHIT = 3;         // equatorial crossings kept per ray

struct Camera { double a, r, theta; };
struct Consts { double a, lam, eta, ecam; };   // ecam = E for unit locally measured energy

enum Status { CAPTURED = 0, ESCAPED = 1, UNRESOLVED = 2 };

struct Ray {
  int status = UNRESOLVED, nhit = 0, steps = 0;
  double r_hit[MAXHIT], phi_hit[MAXHIT];
  double sky[3] = {0, 0, 0};      // asymptotic direction (unit vector) if escaped
  Consts k{};
  // worst drift along the ray, relative to the starting constants
  double d_energy = 0, d_lam = 0, d_eta = 0;
};

inline double r_horizon(double a) { return 1.0 + std::sqrt(std::max(0.0, 1.0 - a * a)); }

inline double Wpoly(double w, const Consts& k) {
  double A = k.a * k.a - k.eta - k.lam * k.lam, B = (k.a - k.lam) * (k.a - k.lam) + k.eta;
  return 1 + w * w * (A + w * (2 * B - w * k.a * k.a * k.eta));
}

// sx, sy: tangent-plane screen coordinates (right, up); view centre looks at the hole.
void launch(const Camera& c, double sx, double sy, double y[N], Consts& k);
Ray trace(const Camera& c, double sx, double sy, double tol, bool monitor);
// Same method, eight rays side by side (no drift monitor). Used for full pictures.
void trace_batch(const Camera& c, int n, const double* sx, const double* sy, double tol, Ray* out);
}  // namespace kerr
