// C interface used from Python (ctypes): single rays, ray lists, and full-frame
// ray maps that are supersampled only where the picture has an edge.
#include "geodesic.hpp"
#include <vector>
#include <cstdint>
#include <cstring>
#include <omp.h>
using namespace kerr;

struct Sample {                 // 13 x 4 bytes, mirrored by raymap.py
  int32_t pix, status;
  float weight, lam, gcam;      // gcam = observed energy / conserved energy
  float sx, sy, sz;             // sky direction
  float r[2], phi[2];           // first two disk-plane crossings with r <= r_keep
  int32_t nhit;
};

static Sample pack(const Ray& R, int pix, float wt, double r_lo, double r_keep) {
  Sample s; std::memset(&s, 0, sizeof s);
  s.pix = pix; s.status = R.status; s.weight = wt;
  s.lam = R.k.lam; s.gcam = 1 / R.k.ecam;
  s.sx = R.sky[0]; s.sy = R.sky[1]; s.sz = R.sky[2];
  for (int i = 0; i < R.nhit && s.nhit < 2; i++)
    if (R.r_hit[i] <= r_keep && R.r_hit[i] >= r_lo) {
      s.r[s.nhit] = R.r_hit[i]; s.phi[s.nhit] = R.phi_hit[i]; s.nhit++;
    }
  return s;
}

// true when two neighbouring pixels should not be blended from one ray each
static bool differs(const Sample& p, const Sample& q, double sky_cos, int layers) {
  if (p.status != q.status || p.nhit != q.nhit) return true;
  if (p.nhit && std::fabs(p.r[0] - q.r[0]) > 0.12f * std::min(p.r[0], q.r[0])) return true;
  // layers = 3: gas seen up close, where the finest streaks need more than one ray per pixel
  if (layers == 3 && p.nhit && std::fabs(p.r[0] - q.r[0]) > 0.008f * std::min(p.r[0], q.r[0])) return true;
  // see-through sheet: its second lensed image needs the same care
  if (layers == 2 && p.nhit > 1 && std::fabs(p.r[1] - q.r[1]) > 0.02f * std::min(p.r[1], q.r[1])) return true;
  if (!p.nhit && p.status == ESCAPED && p.sx * q.sx + p.sy * q.sy + p.sz * q.sz < sky_cos) return true;
  return false;
}

extern "C" {
// out: status, nhit, r1, phi1, r2, phi2, sx, sy, sz, lam, eta, dE, dlam, deta, steps, gcam (16 per ray)
void trace_rays(int n, double a, double rcam, double theta, const double* sx, const double* sy,
                double tol, double* out) {
  Camera c{a, rcam, theta};
#pragma omp parallel for schedule(dynamic, 256)
  for (int i = 0; i < n; i++) {
    Ray R = trace(c, sx[i], sy[i], tol, true);
    double* o = out + 16 * i;
    o[0] = R.status; o[1] = R.nhit;
    for (int j = 0; j < 2; j++) { o[2 + 2 * j] = j < R.nhit ? R.r_hit[j] : 0; o[3 + 2 * j] = j < R.nhit ? R.phi_hit[j] : 0; }
    for (int j = 0; j < 3; j++) o[6 + j] = R.sky[j];
    o[9] = R.k.lam; o[10] = R.k.eta; o[11] = R.d_energy; o[12] = R.d_lam; o[13] = R.d_eta;
    o[14] = R.steps; o[15] = 1 / R.k.ecam;
  }
}

// Screen: pixel (i,j) looks along sx = x/rcam, sy = y/rcam with x,y in units of M,
// rolled by `roll`, hole centre at pixel (cx,cy).  Returns the number of samples written
// (negative = capacity needed).
int64_t trace_map(double a, double rcam, double theta, int W, int H, double cx, double cy,
                  double m_per_px, double roll, double r_lo, double r_keep, double tol, int ss,
                  double sky_px, int layers, Sample* out, int64_t cap) {
  Camera c{a, rcam, theta};
  const double cr = std::cos(roll), sr = std::sin(roll), s = m_per_px / rcam;
  // trace n rays given by pixel positions
  auto rays = [&](int n, const double* px, const double* py, Ray* R) {
    std::vector<double> u(n), v(n);
    for (int i = 0; i < n; i++) {
      double x = (px[i] - cx) * s, y = -(py[i] - cy) * s;
      u[i] = x * cr + y * sr; v[i] = -x * sr + y * cr;
    }
    trace_batch(c, n, u.data(), v.data(), tol, R);
  };
  std::vector<Sample> base((size_t)W * H);
#pragma omp parallel
  {
    std::vector<double> px(W), py(W);
    std::vector<Ray> R(W);
#pragma omp for schedule(dynamic, 8)
    for (int j = 0; j < H; j++) {
      for (int i = 0; i < W; i++) { px[i] = i + 0.5; py[i] = j + 0.5; }
      rays(W, px.data(), py.data(), R.data());
      for (int i = 0; i < W; i++) base[(size_t)j * W + i] = pack(R[i], j * W + i, 1.f, r_lo, r_keep);
    }
  }
  std::vector<uint8_t> edge((size_t)W * H, 0);
  const double sky_cos = std::cos(sky_px * s);
  if (ss > 1)
    for (int j = 0; j < H; j++)
      for (int i = 0; i < W; i++) {
        size_t p = (size_t)j * W + i;
        if (i + 1 < W && differs(base[p], base[p + 1], sky_cos, layers)) edge[p] = edge[p + 1] = 1;
        if (j + 1 < H && differs(base[p], base[p + W], sky_cos, layers)) edge[p] = edge[p + W] = 1;
      }
  std::vector<int64_t> list;
  int64_t n = 0;
  for (size_t p = 0; p < edge.size(); p++) if (edge[p]) list.push_back(p);
  int64_t need = (int64_t)(edge.size() - list.size()) + (int64_t)list.size() * ss * ss;
  if (need > cap) return -need;
  for (size_t p = 0; p < edge.size(); p++) if (!edge[p]) out[n++] = base[p];
  const int q2 = ss * ss, chunk = 32;
  const int64_t blocks = ((int64_t)list.size() + chunk - 1) / chunk;
#pragma omp parallel
  {
    std::vector<double> px(chunk * q2), py(chunk * q2);
    std::vector<Ray> R(chunk * q2);
#pragma omp for schedule(dynamic, 8)
    for (int64_t b = 0; b < blocks; b++) {
      int64_t q0 = b * chunk;
      int m = (int)std::min<int64_t>(chunk, (int64_t)list.size() - q0);
      for (int q = 0; q < m; q++)
        for (int v = 0; v < ss; v++) for (int u = 0; u < ss; u++) {
          px[q * q2 + v * ss + u] = list[q0 + q] % W + (u + 0.5) / ss;
          py[q * q2 + v * ss + u] = list[q0 + q] / W + (v + 0.5) / ss;
        }
      rays(m * q2, px.data(), py.data(), R.data());
      for (int e = 0; e < m * q2; e++)
        out[n + q0 * q2 + e] = pack(R[e], (int)list[q0 + e / q2], 1.f / q2, r_lo, r_keep);
    }
  }
  return need;
}
// Largest difference between the batch and the one-at-a-time tracer over n rays:
// out = {status/hit-count mismatches, crossing radius (relative), sky direction}
void compare_batch(int n, double a, double rcam, double theta, const double* sx, const double* sy,
                   double tol, double* out) {
  Camera c{a, rcam, theta};
  std::vector<Ray> B(n);
  trace_batch(c, n, sx, sy, tol, B.data());
  out[0] = out[1] = out[2] = 0;
  for (int i = 0; i < n; i++) {
    Ray R = trace(c, sx[i], sy[i], tol, false);
    if (R.status != B[i].status || R.nhit != B[i].nhit) { out[0]++; continue; }
    for (int j = 0; j < R.nhit; j++) out[1] = std::max(out[1], std::fabs(R.r_hit[j] / B[i].r_hit[j] - 1));
    for (int j = 0; j < 3; j++) out[2] = std::max(out[2], std::fabs(R.sky[j] - B[i].sky[j]));
  }
}
int sample_size() { return sizeof(Sample); }
}
