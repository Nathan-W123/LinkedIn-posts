#include "sph.hpp"
#include <algorithm>
#include <cmath>
#ifdef __AVX512F__
#include <immintrin.h>
#endif
#include "eos.hpp"
#include "kernel.hpp"

namespace {
struct Box { double lo[3], hi[3]; };
Box block_box(const Particles& p, Group g) {
    Box b{{1e30, 1e30, 1e30}, {-1e30, -1e30, -1e30}};
    for (uint32_t i = g.start; i < g.end; i++) {
        const double r[3] = {p.x[i], p.y[i], p.z[i]};
        for (int d = 0; d < 3; d++) { b.lo[d] = std::min(b.lo[d], r[d]); b.hi[d] = std::max(b.hi[d], r[d]); }
    }
    return b;
}
// All particles that could lie within reach of the block, or (if use_hmax) whose own reach touches it.
void gather(const Tree& t, const Box& b, double reach, bool use_hmax, std::vector<uint32_t>& out) {
    out.clear();
    for (uint32_t k = 0; k < t.nodes.size();) {
        const Node& nd = t.nodes[k];
        const double R = use_hmax ? std::max(reach, 2.0 * nd.hmax) : reach;
        double d2 = 0;
        for (int d = 0; d < 3; d++) {
            const double e = std::max({b.lo[d] - nd.hi[d], nd.lo[d] - b.hi[d], 0.0});
            d2 += e * e;
        }
        if (d2 > R * R * 1.00001) k = nd.next;
        else if (nd.leaf) { for (uint32_t j = nd.start; j < nd.end; j++) out.push_back(j); k = nd.next; }
        else k++;
    }
}
// Indices of the candidates closer than R, or closer than their own reach R2j (if given).
int within(int n, const float* x, const float* y, const float* z, float X, float Y, float Z, float R, const float* R2j, int* out) {
    const float R2 = R * R;
    int c = 0, k = 0;
#ifdef __AVX512F__
    const __m512 vx = _mm512_set1_ps(X), vy = _mm512_set1_ps(Y), vz = _mm512_set1_ps(Z), vr = _mm512_set1_ps(R2);
    __m512i id = _mm512_setr_epi32(0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15);
    for (; k + 16 <= n; k += 16, id = _mm512_add_epi32(id, _mm512_set1_epi32(16))) {
        const __m512 dx = _mm512_sub_ps(vx, _mm512_loadu_ps(x + k)), dy = _mm512_sub_ps(vy, _mm512_loadu_ps(y + k)), dz = _mm512_sub_ps(vz, _mm512_loadu_ps(z + k));
        const __m512 r2 = _mm512_fmadd_ps(dx, dx, _mm512_fmadd_ps(dy, dy, _mm512_mul_ps(dz, dz)));
        const __m512 lim = R2j ? _mm512_max_ps(vr, _mm512_loadu_ps(R2j + k)) : vr;
        const __mmask16 in = _mm512_cmp_ps_mask(r2, lim, _CMP_LT_OQ);
        _mm512_storeu_si512(out + c, _mm512_maskz_compress_epi32(in, id));
        c += __builtin_popcount(in);
    }
#endif
    for (; k < n; k++) {
        const float dx = X - x[k], dy = Y - y[k], dz = Z - z[k];
        out[c] = k;
        c += dx * dx + dy * dy + dz * dz < (R2j ? std::max(R2, R2j[k]) : R2);
    }
    return c;
}
}

void sph_density(Particles& p, Tree& t, const SphParams& s) {
#pragma omp parallel
    {
        std::vector<uint32_t> nb;
        std::vector<float> x, y, z, m, vx, vy, vz, rr, mm;
        std::vector<int> id;
#pragma omp for schedule(dynamic, 16)
        for (size_t g = 0; g < t.groups.size(); g++) {
            const Group gr = t.groups[g];
            const Box b = block_box(p, gr);
            const double o[3] = {0.5 * (b.lo[0] + b.hi[0]), 0.5 * (b.lo[1] + b.hi[1]), 0.5 * (b.lo[2] + b.hi[2])};
            double reach = 0;
            for (uint32_t i = gr.start; i < gr.end; i++) reach = std::max(reach, 2.1 * p.h[i]);
            int n = 0;
            auto load = [&] {
                gather(t, b, reach, false, nb);
                n = nb.size();
                for (auto* v : {&x, &y, &z, &m, &vx, &vy, &vz}) v->resize(n);
                for (int k = 0; k < n; k++) {
                    const uint32_t j = nb[k];
                    x[k] = p.x[j] - o[0]; y[k] = p.y[j] - o[1]; z[k] = p.z[j] - o[2]; m[k] = p.m[j];
                    vx[k] = p.vx[j]; vy[k] = p.vy[j]; vz[k] = p.vz[j];
                }
                id.resize(n + 16); rr.resize(n + 16); mm.resize(n + 16);
            };
            load();
            for (uint32_t i = gr.start; i < gr.end; i++) {
                const float X = p.x[i] - o[0], Y = p.y[i] - o[1], Z = p.z[i] - o[2];
                double h = std::min(p.h[i], s.hmax), rho = 0, om = 1, have = 0;
                int c = 0;                                   // neighbours of this particle, out to distance `have`
                for (int it = 0; it < 60; it++) {
                    if (2 * h > reach) { reach = 2.2 * h; load(); have = 0; }
                    if (2 * h > have) {
                        have = std::min(2.12 * h, reach);
                        c = within(n, x.data(), y.data(), z.data(), X, Y, Z, have, nullptr, id.data());
                        for (int k = 0; k < c; k++) {
                            const int j = id[k];
                            const float dx = X - x[j], dy = Y - y[j], dz = Z - z[j];
                            rr[k] = std::sqrt(dx * dx + dy * dy + dz * dz); mm[k] = m[j];
                        }
                    }
                    const float ih = 1 / h;
                    float sw = 0, sd = 0;
                    const float *rp = rr.data(), *mp = mm.data();
#pragma omp simd reduction(+ : sw, sd)
                    for (int k = 0; k < c; k++) {
                        const float q = rp[k] * ih;
                        const float w = w_shape(q);
                        sw += mp[k] * w;
                        sd += mp[k] * (3.0f * w + q * q * dw_over_q(q));    // -h dW/dh
                    }
                    const double ih3 = 1 / (h * h * h);
                    rho = sw * ih3;
                    om = 1 - sd * ih3 / (3 * rho);                           // grad-h factor
                    const double target = p.m[i] * std::pow(ETA_H / h, 3);
                    if (h >= s.hmax && target >= rho) { om = 1; break; }     // reached the cap
                    if (std::fabs(rho / target - 1) < 2e-4) break;
                    double hn = h * (1 + (target - rho) / (3 * target * std::max(om, 0.2)));
                    hn = std::clamp(hn, 0.8 * h, 1.25 * h);
                    h = std::min(hn, s.hmax);
                }
                p.h[i] = h; p.rho[i] = rho; p.omega[i] = om;
                const EosResult e = eos(p.mat[i], rho, p.u[i]);
                p.P[i] = e.P; p.c[i] = std::sqrt(e.c2);

                // divergence and curl of velocity for the Balsara switch
                const float ih = 1 / h, U = p.vx[i], V = p.vy[i], Wv = p.vz[i];
                float dv = 0, cx = 0, cy = 0, cz = 0;
                const float *xp = x.data(), *yp = y.data(), *zp = z.data(), *mp = m.data();
                const float *up = vx.data(), *vp = vy.data(), *wp = vz.data();
                const int* ip = id.data();
#pragma omp simd reduction(+ : dv, cx, cy, cz)
                for (int l = 0; l < c; l++) {
                    const int k = ip[l];
                    const float dx = X - xp[k], dy = Y - yp[k], dz = Z - zp[k];
                    const float q = std::sqrt(dx * dx + dy * dy + dz * dz) * ih;
                    const float f = mp[k] * dw_over_q(q);
                    const float du = U - up[k], dV = V - vp[k], dw = Wv - wp[k];
                    dv += f * (du * dx + dV * dy + dw * dz);
                    cx += f * (dV * dz - dw * dy); cy += f * (dw * dx - du * dz); cz += f * (du * dy - dV * dx);
                }
                const double sc = 1 / (rho * om * std::pow(h, 5));
                const double div = std::fabs(dv * sc), curl = std::sqrt(double(cx) * cx + double(cy) * cy + double(cz) * cz) * sc;
                p.div[i] = -dv * sc;
                p.bals[i] = s.balsara ? div / (div + curl + 1e-4 * p.c[i] / h) : 1.0;
            }
        }
    }
    t.update_hmax(p);
}

void sph_forces(Particles& p, const Tree& t, const SphParams& s) {
#pragma omp parallel
    {
        std::vector<uint32_t> nb;
        std::vector<float> A[14];
        std::vector<int> id;
#pragma omp for schedule(dynamic, 16)
        for (size_t g = 0; g < t.groups.size(); g++) {
            const Group gr = t.groups[g];
            const Box b = block_box(p, gr);
            const double o[3] = {0.5 * (b.lo[0] + b.hi[0]), 0.5 * (b.lo[1] + b.hi[1]), 0.5 * (b.lo[2] + b.hi[2])};
            double reach = 0;
            for (uint32_t i = gr.start; i < gr.end; i++) reach = std::max(reach, 2 * p.h[i]);
            gather(t, b, reach, true, nb);
            const int n = nb.size();
            for (auto& v : A) v.resize(n);
            for (int k = 0; k < n; k++) {
                const uint32_t j = nb[k];
                const double ih = 1 / p.h[j];
                A[0][k] = p.x[j] - o[0]; A[1][k] = p.y[j] - o[1]; A[2][k] = p.z[j] - o[2]; A[3][k] = p.m[j];
                A[4][k] = p.vx[j]; A[5][k] = p.vy[j]; A[6][k] = p.vz[j];
                A[7][k] = ih; A[8][k] = p.P[j] / (p.omega[j] * p.rho[j] * p.rho[j]);
                A[9][k] = p.rho[j]; A[10][k] = p.c[j]; A[11][k] = p.bals[j]; A[12][k] = p.h[j]; A[13][k] = 4 * p.h[j] * p.h[j];
            }
            const float *x = A[0].data(), *y = A[1].data(), *z = A[2].data(), *m = A[3].data(), *vx = A[4].data(), *vy = A[5].data(),
                        *vz = A[6].data(), *ihj = A[7].data(), *prj = A[8].data(), *rj = A[9].data(), *cj = A[10].data(), *bj = A[11].data(), *hj = A[12].data();
            id.resize(n + 16);
            const float al = s.alpha, be = s.beta;
            for (uint32_t i = gr.start; i < gr.end; i++) {
                const float X = p.x[i] - o[0], Y = p.y[i] - o[1], Z = p.z[i] - o[2], U = p.vx[i], V = p.vy[i], W = p.vz[i];
                const float hi = p.h[i], ihi = 1 / p.h[i], pri = p.P[i] / (p.omega[i] * p.rho[i] * p.rho[i]);
                const float ri = p.rho[i], ci = p.c[i], bi = p.bals[i], ihi5 = ihi * ihi * ihi * ihi * ihi;
                float ax = 0, ay = 0, az = 0, du = 0, mumax = 0;
                const int c = within(n, x, y, z, X, Y, Z, 2 * hi, A[13].data(), id.data());
                const int* ip = id.data();
#pragma omp simd reduction(+ : ax, ay, az, du) reduction(max : mumax)
                for (int l = 0; l < c; l++) {
                    const int k = ip[l];
                    const float dx = X - x[k], dy = Y - y[k], dz = Z - z[k];
                    const float r2 = dx * dx + dy * dy + dz * dz, r = std::sqrt(r2);
                    const float ij = ihj[k];
                    const float fi = dw_over_q(r * ihi) * ihi5;                         // (dW/dr)/r with h_i
                    const float fj = dw_over_q(r * ij) * ij * ij * ij * ij * ij;        // ... with h_j
                    const float du_ = U - vx[k], dv_ = V - vy[k], dw_ = W - vz[k];
                    const float vr = du_ * dx + dv_ * dy + dw_ * dz;
                    // Artificial viscosity (Monaghan 1992): acts only where matter converges.
                    const float hb = 0.5f * (hi + hj[k]), rb = 0.5f * (ri + rj[k]);
                    const float fb = 0.5f * (fi + fj);
                    const float mu = (vr < 0.0f && fb < 0.0f) ? -hb * vr / (r2 + 0.01f * hb * hb) : 0.0f;   // >= 0
                    const float pi_ = 0.5f * (bi + bj[k]) * mu * (al * 0.5f * (ci + cj[k]) + be * mu) / rb;
                    const float f = m[k] * (pri * fi + prj[k] * fj + pi_ * fb);
                    ax -= f * dx; ay -= f * dy; az -= f * dz;
                    du += m[k] * vr * (pri * fi + 0.5f * pi_ * fb);
                    mumax = std::max(mumax, mu);
                }
                p.ax[i] += ax; p.ay[i] += ay; p.az[i] += az; p.du[i] = du;
                p.sig[i] = ci + 0.6 * (al * ci + be * mumax);                          // Monaghan 1992 time-step speed
            }
        }
    }
}
