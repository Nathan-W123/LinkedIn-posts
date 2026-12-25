#include "geodesic.hpp"
namespace kerr {

static inline void rhs(const double* y, double* f, const Consts& k) {
  const double a = k.a, a2 = a * a, w = y[0];
  const double A = a2 - k.eta - k.lam * k.lam, B = (a - k.lam) * (a - k.lam) + k.eta;
  f[0] = y[1];
  f[1] = w * (A + w * (3 * B - 2 * a2 * k.eta * w));
  const double nz = y[4], v2 = y[5] * y[5] + y[6] * y[6] + y[7] * y[7];
  const double c = -(v2 + a2 * nz * nz);
  f[2] = y[5]; f[3] = y[6]; f[4] = y[7];
  f[5] = c * y[2]; f[6] = c * y[3]; f[7] = c * nz + a2 * nz;
  // minus sign: we integrate against the photon's direction of travel
  const double D = std::max(1 - 2 * w + a2 * w * w, 1e-9);
  f[8] = -a * w * (2 - a * k.lam * w) / D;
}

void launch(const Camera& c, double sx, double sy, double y[N], Consts& k) {
  const double a = c.a, r = c.r, st = std::sin(c.theta), ct = std::cos(c.theta);
  const double S = r * r + a * a * ct * ct, D = r * r - 2 * r + a * a;
  const double A = (r * r + a * a) * (r * r + a * a) - a * a * D * st * st;
  const double alpha = std::sqrt(S * D / A), omega = 2 * a * r / A, varpi = std::sqrt(A / S) * st;
  // viewing direction d in the zero-angular-momentum frame; the photon travels along -d
  const double q = 1 / std::sqrt(1 + sx * sx + sy * sy);
  const double pr = q, pth = sy * q, pph = -sx * q;
  k.a = a;
  k.ecam = alpha + omega * varpi * pph;
  k.lam = varpi * pph / k.ecam;
  const double Pth = std::sqrt(S) * pth / k.ecam;       // p_theta / E
  const double Rr = std::sqrt(S * D) * pr / k.ecam;     // dr/dtau
  k.eta = Pth * Pth + ct * ct * (k.lam * k.lam / (st * st) - a * a);
  y[0] = 1 / r;
  y[1] = +Rr / (r * r);                                 // -(dw/dtau), backward
  y[2] = st; y[3] = 0; y[4] = ct;
  y[5] = -Pth * ct; y[6] = -k.lam / st; y[7] = Pth * st;
  y[8] = 0;
}

// Dormand-Prince 5(4)
static const double C[7][6] = {
  {0}, {1. / 5}, {3. / 40, 9. / 40}, {44. / 45, -56. / 15, 32. / 9},
  {19372. / 6561, -25360. / 2187, 64448. / 6561, -212. / 729},
  {9017. / 3168, -355. / 33, 46732. / 5247, 49. / 176, -5103. / 18656},
  {35. / 384, 0, 500. / 1113, 125. / 192, -2187. / 6784, 11. / 84}};
static const double Er[7] = {71. / 57600, 0, -71. / 16695, 71. / 1920, -17253. / 339200, 22. / 525, -1. / 40};

static void step(const double* y, const double* f0, double h, const Consts& k,
                 double* yn, double* fn, double* err) {
  double K[7][N], t[N];
  for (int i = 0; i < N; i++) K[0][i] = f0[i];
  for (int s = 1; s < 7; s++) {
    for (int i = 0; i < N; i++) {
      double q = 0;
      for (int j = 0; j < s; j++) q += C[s][j] * K[j][i];
      t[i] = y[i] + h * q;
    }
    rhs(t, K[s], k);
  }
  for (int i = 0; i < N; i++) {
    yn[i] = t[i]; fn[i] = K[6][i];
    double e = 0;
    for (int s = 0; s < 7; s++) e += Er[s] * K[s][i];
    err[i] = h * e;
  }
}

// Find where component `idx` equals `target` inside a step (secant on re-taken steps).
static double locate(const double* y, const double* f, double h, const Consts& k,
                     int idx, double target, double* yo) {
  double fn[N], er[N], lo = 0, hi = h;
  double glo = y[idx] - target;
  step(y, f, h, k, yo, fn, er);
  double x = h * glo / (glo - (yo[idx] - target));
  for (int it = 0; it < 30; it++) {
    step(y, f, x, k, yo, fn, er);
    double g = yo[idx] - target;
    if (std::fabs(g) < 1e-13) break;
    if ((g > 0) == (glo > 0)) lo = x; else hi = x;
    double xn = x - g / fn[idx];
    if (!(xn > lo && xn < hi)) xn = 0.5 * (lo + hi);
    if (std::fabs(xn - x) < 1e-15 * h) break;
    x = xn;
  }
  return x;
}

Ray trace(const Camera& c, double sx, double sy, double tol, bool monitor) {
  Ray R;
  double y[N], f[N], yn[N], fn[N], er[N];
  launch(c, sx, sy, y, R.k);
  const Consts& k = R.k;
  rhs(y, f, k);
  const double wh = 1 / r_horizon(c.a);
  const double Lsc = 1 + std::sqrt(std::fabs(k.eta) + k.lam * k.lam);
  double h = 0.05 / Lsc;
  for (int it = 0; it < 20000; it++) {
    step(y, f, h, k, yn, fn, er);
    double e = std::max(std::fabs(er[0]), std::fabs(er[1]) / Lsc);
    for (int i = 2; i < 5; i++) e = std::max(e, std::fabs(er[i]));
    for (int i = 5; i < 8; i++) e = std::max(e, std::fabs(er[i]) / Lsc);
    if (yn[0] < 0.999 * wh) e = std::max(e, std::fabs(er[8]));
    e /= tol;
    double fac = e > 0 ? 0.9 * std::pow(e, -0.2) : 5.0;
    if (e > 1) { h *= std::max(0.2, fac); continue; }
    R.steps++;
    double hstep = h;
    int end = -1;
    double yend[N];
    if (yn[0] >= wh) { end = CAPTURED; hstep = locate(y, f, h, k, 0, wh, yend); }
    else if (yn[0] <= 0) { end = ESCAPED; hstep = locate(y, f, h, k, 0, 0.0, yend); }
    const double* y1 = end >= 0 ? yend : yn;
    if ((y[4] > 0) != (y1[4] > 0) && R.nhit < MAXHIT) {
      double yc[N];
      locate(y, f, hstep, k, 4, 0.0, yc);
      R.r_hit[R.nhit] = 1 / yc[0];
      R.phi_hit[R.nhit] = std::atan2(yc[3], yc[2]) + yc[8];
      R.nhit++;
    }
    if (monitor) {
      // Rebuild each constant from the state and compare with its launch value.
      double lam = -(y1[2] * y1[6] - y1[3] * y1[5]);
      double v2 = y1[5] * y1[5] + y1[6] * y1[6] + y1[7] * y1[7];
      double eta = v2 - lam * lam - c.a * c.a * y1[4] * y1[4];
      double s = Lsc * Lsc;
      R.d_lam = std::max(R.d_lam, std::fabs(lam - k.lam) / Lsc);
      R.d_eta = std::max(R.d_eta, std::fabs(eta - k.eta) / s);
      // null condition read as an energy: (w'^2 - W + 1) should stay E^2 = 1,
      // measured relative to the size of the terms that must cancel
      double w = y1[0];
      double big = 1 + s * w * w + 2 * s * w * w * w;
      R.d_energy = std::max(R.d_energy, 0.5 * std::fabs(y1[1] * y1[1] - Wpoly(w, k)) / big);
    }
    if (end >= 0) {
      R.status = end;
      if (end == ESCAPED) {
        double cp = std::cos(yend[8]), sp = std::sin(yend[8]);
        R.sky[0] = yend[2] * cp - yend[3] * sp;
        R.sky[1] = yend[2] * sp + yend[3] * cp;
        R.sky[2] = yend[4];
      }
      return R;
    }
    for (int i = 0; i < N; i++) { y[i] = yn[i]; f[i] = fn[i]; }
    h *= std::min(5.0, std::max(0.2, fac));
  }
  return R;
}

// ---- eight rays at a time -------------------------------------------------------------
// Each lane keeps its own step size. A lane that reaches the horizon, infinity or the disk
// plane is handled by the scalar code above, then refilled with the next ray.
constexpr int LN = 8;
typedef double V __attribute__((vector_size(8 * LN), aligned(64)));
struct VConsts { V a, a2, A, B, a2eta, alam; };

static inline void vrhs(const V* y, V* f, const VConsts& k) {
  const V w = y[0], nz = y[4];
  f[0] = y[1];
  f[1] = w * (k.A + w * (3.0 * k.B - 2.0 * k.a2eta * w));
  const V c = -(y[5] * y[5] + y[6] * y[6] + y[7] * y[7] + k.a2 * nz * nz);
  f[2] = y[5]; f[3] = y[6]; f[4] = y[7];
  f[5] = c * y[2]; f[6] = c * y[3]; f[7] = c * nz + k.a2 * nz;
  V D = 1.0 - 2.0 * w + k.a2 * w * w;
  D = D > 1e-9 ? D : V{} + 1e-9;
  f[8] = -k.a * w * (2.0 - k.alam * w) / D;
}

void trace_batch(const Camera& c, int n, const double* sx, const double* sy, double tol, Ray* out) {
  V y[N], K[7][N], t[N];
  VConsts k{};
  alignas(64) double h[LN], Lsc[LN], en[LN], fac[LN];
  int id[LN], next = 0, live = 0;
  const double wh = 1 / r_horizon(c.a);
  for (int i = 0; i < N; i++) y[i] = V{};
  for (auto& q : K) for (auto& v : q) v = V{};
  auto fill = [&](int l) {
    if (next >= n) { id[l] = -1; h[l] = 0; for (int i = 0; i < N; i++) { y[i][l] = 0; K[0][i][l] = 0; } return; }
    double ys[N], fs[N];
    Ray& R = out[next]; R = Ray();
    launch(c, sx[next], sy[next], ys, R.k);
    rhs(ys, fs, R.k);
    const double a = c.a, lam = R.k.lam, eta = R.k.eta;
    k.a[l] = a; k.a2[l] = a * a; k.A[l] = a * a - eta - lam * lam;
    k.B[l] = (a - lam) * (a - lam) + eta; k.a2eta[l] = a * a * eta; k.alam[l] = a * lam;
    for (int i = 0; i < N; i++) { y[i][l] = ys[i]; K[0][i][l] = fs[i]; }
    Lsc[l] = 1 + std::sqrt(std::fabs(eta) + lam * lam);
    h[l] = 0.05 / Lsc[l];
    id[l] = next++; live++;
  };
  for (int l = 0; l < LN; l++) fill(l);
  while (live) {
    V H; for (int l = 0; l < LN; l++) H[l] = h[l];
    for (int s = 1; s < 7; s++) {
      for (int i = 0; i < N; i++) {
        V q = C[s][0] * K[0][i];
        for (int j = 1; j < s; j++) if (C[s][j] != 0) q += C[s][j] * K[j][i];
        t[i] = y[i] + H * q;
      }
      vrhs(t, K[s], k);
    }
    V er[N];
    for (int i = 0; i < N; i++) {
      V e = Er[0] * K[0][i];
      for (int s = 2; s < 7; s++) e += Er[s] * K[s][i];
      e *= H;
      er[i] = e < 0.0 ? -e : e;
    }
    for (int l = 0; l < LN; l++) {
      double e = std::max(er[0][l], std::max(er[2][l], std::max(er[3][l], er[4][l])));
      double g = std::max(er[1][l], std::max(er[5][l], std::max(er[6][l], er[7][l])));
      e = std::max(e, g / Lsc[l]);
      if (t[0][l] < 0.999 * wh) e = std::max(e, er[8][l]);
      en[l] = e / tol + 1e-30;
    }
#pragma omp simd
    for (int l = 0; l < LN; l++) fac[l] = 0.9 * std::pow(en[l], -0.2);
    for (int l = 0; l < LN; l++) {
      if (id[l] < 0) continue;
      if (en[l] > 1) { h[l] *= std::max(0.2, fac[l]); continue; }
      Ray& R = out[id[l]];
      const double w1 = t[0][l];
      const bool flip = (y[4][l] > 0) != (t[4][l] > 0);
      R.steps++;
      if (w1 >= wh || w1 <= 0 || flip) {
        double ys[N], fs[N], yend[N], hs = h[l];
        for (int i = 0; i < N; i++) { ys[i] = y[i][l]; fs[i] = K[0][i][l]; }
        int end = w1 >= wh ? CAPTURED : w1 <= 0 ? ESCAPED : -1;
        double nz1 = t[4][l];
        if (end >= 0) { hs = locate(ys, fs, hs, R.k, 0, end == CAPTURED ? wh : 0.0, yend); nz1 = yend[4]; }
        if ((ys[4] > 0) != (nz1 > 0) && R.nhit < MAXHIT) {
          double yc[N];
          locate(ys, fs, hs, R.k, 4, 0.0, yc);
          R.r_hit[R.nhit] = 1 / yc[0];
          R.phi_hit[R.nhit++] = std::atan2(yc[3], yc[2]) + yc[8];
        }
        if (end >= 0) {
          R.status = end;
          if (end == ESCAPED) {
            double cp = std::cos(yend[8]), sp = std::sin(yend[8]);
            R.sky[0] = yend[2] * cp - yend[3] * sp; R.sky[1] = yend[2] * sp + yend[3] * cp; R.sky[2] = yend[4];
          }
          live--; fill(l); continue;
        }
      }
      if (R.steps > 20000) { live--; fill(l); continue; }
      for (int i = 0; i < N; i++) { y[i][l] = t[i][l]; K[0][i][l] = K[6][i][l]; }
      h[l] *= std::min(5.0, std::max(0.2, fac[l]));
    }
  }
}
}  // namespace kerr
