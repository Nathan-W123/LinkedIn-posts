#include "vortex.hpp"
#include <cstdio>
VortexResult run_vortex(const Params& p, double U, double cm, double t_end, const std::string& csv) {
  const double I = p("I"), w = 2 * PI * p("f_t"), z = p("zeta"), fs = p("St") * U / p("D"), ws = 2 * PI * fs;
  const double M0 = 0.5 * p("rho") * U * U * p("B") * p("B") * cm, dt = 1.0 / 240;
  double a = 0, v = 0, t = 0, amp = 0, first = -1, last = -1; int crossings = 0;
  FILE* fp = csv.empty() ? nullptr : fopen(csv.c_str(), "w");
  if (fp) fprintf(fp, "# pure vortex push, U=%.3f m/s, f_shed=%.4f Hz, cm=%.3f\nt,a\n", U, fs, cm);
  auto acc = [&](double t, double a, double v) { return M0 / I * std::sin(ws * t) - 2 * z * w * v - w * w * a; };
  long n = std::lround(t_end / dt);
  for (long i = 0; i < n; i++, t = i * dt) {
    if (fp && i % 8 == 0) fprintf(fp, "%.5f,%.8g\n", t, a);
    double k1 = v, l1 = acc(t, a, v), k2 = v + dt / 2 * l1, l2 = acc(t + dt / 2, a + dt / 2 * k1, k2),
           k3 = v + dt / 2 * l2, l3 = acc(t + dt / 2, a + dt / 2 * k2, k3), k4 = v + dt * l3, l4 = acc(t + dt, a + dt * k3, k4);
    double an = a + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4);
    v += dt / 6 * (l1 + 2 * l2 + 2 * l3 + l4);
    if (t > 0.8 * t_end) {                                      // settled part only
      amp = std::max(amp, std::abs(an));
      if (a < 0 && an >= 0) { double tc = t + dt * a / (a - an); if (first < 0) first = tc; last = tc; crossings++; }
    }
    a = an;
  }
  if (fp) fclose(fp);
  // Steady-state amplitude is linear in cm, so the push needed for 35 degrees follows from the exact gain.
  double gain = 1 / std::hypot(w * w - ws * ws, 2 * z * w * ws) * 0.5 * p("rho") * U * U * p("B") * p("B") / I;
  return {fs, amp * 180 / PI, crossings > 1 ? (crossings - 1) / (last - first) : 0, 35 * PI / 180 / gain};
}
