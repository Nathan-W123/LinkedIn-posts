#include "span.hpp"
#include <cstdio>
static constexpr int N1 = 2, N2 = 10, NV = N2 - N1 + 1, NM = NV + 1;   // vertical modes 2..10, then torsion mode 2
using Vec = std::array<double, 2 * NM + 2>;                            // q, q', then work done by wind and by damping
SpanResult run_span(const Params& p, const Derivatives& d, const SpanConfig& c, const std::string& csv) {
  const double L = p("L"), m = p("m"), I = p("I"), dx = L / c.strips, z = c.structural_damping ? p("zeta") : 0;
  double w[NM], mu[NM];                                                // natural frequency, modal mass
  for (int j = 0; j < NV; j++) { w[j] = 2 * PI * vertical_frequency(p, j + N1); mu[j] = m * L / 2; }
  w[NV] = 2 * PI * p("f_t"); mu[NV] = I * L / 2;
  // Each motion uses the derivative measured at the frequency it actually oscillates at.
  Aero A[NM];
  Roots r2 = section_roots(p, d, c.U, w[0] / (2 * PI), p("f_t"));
  double wa = c.U > 0 ? r2.twist.omega : w[NV];
  // Vertical mode 2 has the same shape as the twist, is heavily damped by the wind and follows it, so it moves at the
  // twist frequency. The other vertical modes ring at their own.
  for (int j = 0; j < NV; j++) A[j] = aero_coeffs(p, d, c.U, j == 0 ? wa : w[j], wa);
  std::vector<std::array<double, NM>> phi(c.strips);                   // mode shapes at strip centres
  for (int i = 0; i < c.strips; i++) {
    double x = (i + 0.5) * dx;
    for (int j = 0; j < NV; j++) phi[i][j] = std::sin((j + N1) * PI * x / L);
    phi[i][NV] = std::sin(2 * PI * x / L);                             // twist: still point at mid-span
  }
  auto rhs = [&](const Vec& y) {
    Vec f{}; double Q[NM] = {0};
    if (c.U > 0) for (int i = 0; i < c.strips; i++) {                  // strip theory: local wind force on each strip
      double a = y[NV] * phi[i][NV], ad = y[NM + NV] * phi[i][NV];
      double Lf = A[0].Lad * ad + A[0].La * a, Mf = A[0].Mad * ad + A[0].Ma * a;
      for (int j = 0; j < NV; j++) {
        double h = y[j] * phi[i][j], hd = y[NM + j] * phi[i][j];
        Lf += A[j].Lhd * hd + A[j].Lh * h; Mf += A[j].Mhd * hd + A[j].Mh * h;
      }
      for (int j = 0; j < NV; j++) Q[j] += Lf * phi[i][j] * dx;
      Q[NV] += Mf * phi[i][NV] * dx;
    }
    for (int j = 0; j < NM; j++) {
      double v = y[NM + j];
      f[j] = v;
      f[NM + j] = Q[j] / mu[j] - 2 * z * w[j] * v - w[j] * w[j] * y[j];
      f[2 * NM] += Q[j] * v;
      f[2 * NM + 1] += 2 * z * w[j] * mu[j] * v * v;
    }
    return f;
  };
  auto energy = [&](const Vec& y) {
    double e = 0;
    for (int j = 0; j < NM; j++) e += 0.5 * mu[j] * (y[NM + j] * y[NM + j] + w[j] * w[j] * y[j] * y[j]);
    return e;
  };
  Vec y{}; y[NV] = c.twist0_deg * PI / 180;
  if (c.wave_n >= N1 && c.wave_n <= N2) y[c.wave_n - N1] = -c.wave0;
  FILE* fp = csv.empty() ? nullptr : fopen(csv.c_str(), "w");
  if (!csv.empty() && !fp) throw std::runtime_error("cannot write " + csv);
  if (fp) {
    fprintf(fp, "# U=%.4f m/s dt_out=%.8f s; h up +, a02 rad windward edge up +; see INTERFACE.md\nt", c.U, c.dt_out);
    for (int j = 0; j < NV; j++) fprintf(fp, ",h%02d", j + N1);
    fprintf(fp, ",a02,E,W_wind,W_damp\n");
  }
  double E0 = energy(y), t = 0, peak = 0, err = 0; long step = 0, every = std::lround(c.dt_out / c.dt);
  for (;; step++) {
    t = step * c.dt; double E = energy(y);
    peak = std::max(peak, std::abs(y[NV]) * 180 / PI);
    err = std::max(err, std::abs(E - E0 - y[2 * NM] + y[2 * NM + 1]) / std::max(E, E0));
    if (fp && step % every == 0) {
      fprintf(fp, "%.6f", t);
      for (int j = 0; j < NV; j++) fprintf(fp, ",%.7g", -y[j]);        // file uses up +
      fprintf(fp, ",%.8g,%.8g,%.8g,%.8g\n", y[NV], E, y[2 * NM], y[2 * NM + 1]);
    }
    if (t >= c.t_end || peak > c.stop_deg) break;
    auto add = [](const Vec& a, const Vec& b, double s) { Vec r; for (size_t i = 0; i < r.size(); i++) r[i] = a[i] + s * b[i]; return r; };
    Vec k1 = rhs(y), k2 = rhs(add(y, k1, c.dt / 2)), k3 = rhs(add(y, k2, c.dt / 2)), k4 = rhs(add(y, k3, c.dt));
    for (size_t i = 0; i < y.size(); i++) y[i] += c.dt / 6 * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]);
  }
  if (fp) fclose(fp);
  return {t, peak, err};
}
