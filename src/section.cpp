#include "section.hpp"
using cd = std::complex<double>;
Aero aero_coeffs(const Params& p, const Derivatives& d, double U, double wh, double wa) {
  Aero a{}; if (U <= 0) return a;
  const double r = p("rho"), B = p("B"), b = B / 2, uh = U / (wh * b), ua = U / (wa * b);
  a.Lhd = r * B * B * wh * d.H1.at(uh);           a.Lh = r * B * B * wh * wh * d.H4.at(uh);
  a.Mhd = r * B * B * B * wh * d.A1.at(uh);       a.Mh = r * B * B * B * wh * wh * d.A4.at(uh);
  a.Lad = r * B * B * B * wa * d.H2.at(ua);       a.La = r * B * B * B * wa * wa * d.H3.at(ua);
  a.Mad = r * std::pow(B, 4) * wa * d.A2.at(ua);  a.Ma = r * std::pow(B, 4) * wa * wa * d.A3.at(ua);
  return a;
}
// Roots of det[ M s^2 + C s + K ] with constant coefficients, by Durand-Kerner on the quartic.
static std::array<cd, 4> quartic(double m, double I, double ch, double ca, double kh, double ka, const Aero& q) {
  // (m s^2 + (ch-Lhd) s + (kh-Lh)) (I s^2 + (ca-Mad) s + (ka-Ma)) - (Lad s + La)(Mhd s + Mh) = 0
  double a1 = ch - q.Lhd, a0 = kh - q.Lh, b1 = ca - q.Mad, b0 = ka - q.Ma;
  double c4 = m * I, c3 = m * b1 + a1 * I, c2 = m * b0 + a1 * b1 + a0 * I - q.Lad * q.Mhd,
         c1 = a1 * b0 + a0 * b1 - q.Lad * q.Mh - q.La * q.Mhd, c0 = a0 * b0 - q.La * q.Mh;
  auto P = [&](cd s) { return ((((c4 * s) + c3) * s + c2) * s + c1) * s + c0; };
  std::array<cd, 4> z; double w = std::sqrt(std::abs(b0 / I));
  for (int i = 0; i < 4; i++) z[i] = w * std::pow(cd(0.4, 0.9), i + 1);
  for (int it = 0; it < 500; it++) {
    double e = 0;
    for (int i = 0; i < 4; i++) {
      cd den = c4; for (int j = 0; j < 4; j++) if (j != i) den *= z[i] - z[j];
      cd dz = P(z[i]) / den; z[i] -= dz; e += std::abs(dz);
    }
    if (e < 1e-13 * w) break;
  }
  return z;
}
Roots section_roots(const Params& p, const Derivatives& d, double U, double fh, double ft) {
  const double m = p("m"), I = p("I"), z = p("zeta"), w0[2] = {2 * PI * fh, 2 * PI * ft};
  ModeRoot out[2];
  for (int b = 0; b < 2; b++) {                    // 0 = heave branch, 1 = twist branch
    double w = w0[b]; cd s;
    for (int it = 0; it < 200; it++) {             // both motions share this branch's frequency
      auto r = quartic(m, I, 2 * z * w0[0] * m, 2 * z * w0[1] * I, m * w0[0] * w0[0], I * w0[1] * w0[1],
                       aero_coeffs(p, d, U, w, w));
      double best = 1e99;
      for (cd q : r) if (q.imag() > 0 && std::abs(q.imag() - w) < best) { best = std::abs(q.imag() - w); s = q; }
      double wn = 0.5 * w + 0.5 * std::abs(s);
      if (std::abs(wn - w) < 1e-12) break;
      w = wn;
    }
    out[b] = {s.imag(), -s.real() / std::abs(s)};
  }
  return {out[0], out[1]};
}
double twist_damping_1dof(const Params& p, const Derivatives& d, double U, double ft) {
  double w = 2 * PI * ft;
  return p("zeta") - (U > 0 ? p("rho") * std::pow(p("B"), 4) * d.A2.at(U / (w * p("B") / 2)) / (2 * p("I")) : 0);
}
double critical_speed(const Params& p, const Derivatives& d, double fh, double ft, bool coupled) {
  auto z = [&](double U) { return coupled ? section_roots(p, d, U, fh, ft).twist.zeta : twist_damping_1dof(p, d, U, ft); };
  for (double U = 2; U < 60; U += 0.1)
    if (z(U) > 0 && z(U + 0.1) <= 0) {
      double a = U, b = U + 0.1;
      for (int i = 0; i < 50; i++) { double c = (a + b) / 2; (z(c) > 0 ? a : b) = c; }
      return (a + b) / 2;
    }
  return -1;
}
double vertical_frequency(const Params& p, int n) {
  double k = n * PI / p("L"), H = p("m") * p("g") * p("L") * p("L") / (8 * p("sag"));   // cable tension from sag
  return std::sqrt((H * k * k + p("E_steel") * p("Iz") * std::pow(k, 4)) / p("m")) / (2 * PI);
}
