// Tree build and gravity. The layout (Morton sort, depth-first threaded nodes, quadrupoles)
// follows nbody/tree.py in Nathan's Galaxy-Collision-Sim; here a block of particles shares one
// walk so the force loops vectorize.
#include "tree.hpp"
#include <algorithm>
#include <cmath>
#include <numeric>

static constexpr uint32_t LEAF = 8, GROUP = 128;
static constexpr int MAXLEV = 21;

void Particles::reorder(const std::vector<uint32_t>& ord) {
    const size_t N = ord.size();
    std::vector<std::vector<double>*> ps;
    each_double([&](std::vector<double>& p) { ps.push_back(&p); });
#pragma omp parallel for schedule(dynamic)
    for (size_t k = 0; k < ps.size(); k++) {
        std::vector<double> t(N);
        for (size_t i = 0; i < N; i++) t[i] = (*ps[k])[ord[i]];
        ps[k]->swap(t);
    }
    auto perm = [&](auto& v) { auto t = v; for (size_t i = 0; i < N; i++) t[i] = v[ord[i]]; v.swap(t); };
    perm(mat); perm(body); perm(id);
}

static uint64_t spread(uint64_t x) {
    x &= 0x1FFFFF;
    x = (x | x << 32) & 0x1F00000000FFFFull;
    x = (x | x << 16) & 0x1F0000FF0000FFull;
    x = (x | x << 8) & 0x100F00F00F00F00Full;
    x = (x | x << 4) & 0x10C30C30C30C30C3ull;
    return (x | x << 2) & 0x1249249249249249ull;
}

void Tree::make(const std::vector<uint64_t>& key, uint32_t s, uint32_t e, int lev) {
    while (lev < MAXLEV && e - s > LEAF) {        // skip levels that do not split the range
        const int sh = 3 * (MAXLEV - lev - 1);
        if ((key[s] >> sh) != (key[e - 1] >> sh)) break;
        lev++;
    }
    const uint32_t me = nodes.size();
    nodes.push_back({});
    nodes[me].start = s; nodes[me].end = e;
    nodes[me].leaf = e - s <= LEAF || lev >= MAXLEV;
    if (!nodes[me].leaf) {
        const int sh = 3 * (MAXLEV - lev - 1);
        for (uint32_t j = s; j < e;) {
            const uint64_t pre = key[j] >> sh;
            const uint32_t k = std::partition_point(key.begin() + j, key.begin() + e,
                                   [&](uint64_t v) { return (v >> sh) <= pre; }) - key.begin();
            make(key, j, k, lev + 1);
            j = k;
        }
    }
    nodes[me].next = nodes.size();
}

void Tree::build(Particles& p) {
    const size_t N = p.n();
    double lo[3] = {1e30, 1e30, 1e30}, hi[3] = {-1e30, -1e30, -1e30};
    for (size_t i = 0; i < N; i++) {
        const double r[3] = {p.x[i], p.y[i], p.z[i]};
        for (int k = 0; k < 3; k++) { lo[k] = std::min(lo[k], r[k]); hi[k] = std::max(hi[k], r[k]); }
    }
    const double side = 1.0001 * std::max({hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]}) + 1e-12;
    const double inv = (1 << MAXLEV) / side;
    std::vector<std::pair<uint64_t, uint32_t>> kv(N);
#pragma omp parallel for
    for (size_t i = 0; i < N; i++)
        kv[i] = {spread((p.x[i] - lo[0]) * inv) | spread((p.y[i] - lo[1]) * inv) << 1 |
                 spread((p.z[i] - lo[2]) * inv) << 2, (uint32_t)i};
    std::sort(kv.begin(), kv.end());
    std::vector<uint32_t> ord(N);
    std::vector<uint64_t> key(N);
    for (size_t i = 0; i < N; i++) { key[i] = kv[i].first; ord[i] = kv[i].second; }
    p.reorder(ord);

    nodes.clear(); nodes.reserve(N / 2 + 64);
    make(key, 0, N, 0);

    // Leaves: moments from particles. Then sweep backwards: children always follow their parent.
#pragma omp parallel for schedule(dynamic, 256)
    for (size_t k = 0; k < nodes.size(); k++) {
        Node& nd = nodes[k];
        float l[3] = {1e30f, 1e30f, 1e30f}, g[3] = {-1e30f, -1e30f, -1e30f};
        double M = 0, c[3] = {0, 0, 0}, q[6] = {0};
        for (uint32_t i = nd.start; i < nd.end; i++) {   // O(N log N) in total, and exact for every node
            const float r[3] = {(float)p.x[i], (float)p.y[i], (float)p.z[i]};
            for (int d = 0; d < 3; d++) { l[d] = std::min(l[d], r[d]); g[d] = std::max(g[d], r[d]); }
            M += p.m[i]; c[0] += p.m[i] * p.x[i]; c[1] += p.m[i] * p.y[i]; c[2] += p.m[i] * p.z[i];
        }
        for (double& v : c) v /= M;
        for (uint32_t i = nd.start; i < nd.end; i++) {
            const double x = p.x[i] - c[0], y = p.y[i] - c[1], z = p.z[i] - c[2], r2 = x * x + y * y + z * z, m = p.m[i];
            q[0] += m * (3 * x * x - r2); q[1] += m * (3 * y * y - r2); q[2] += m * (3 * z * z - r2);
            q[3] += m * 3 * x * y; q[4] += m * 3 * x * z; q[5] += m * 3 * y * z;
        }
        nd.mass = M; nd.size = 0;
        for (int d = 0; d < 3; d++) { nd.com[d] = c[d]; nd.lo[d] = l[d]; nd.hi[d] = g[d]; nd.size = std::max(nd.size, g[d] - l[d]); }
        for (int d = 0; d < 6; d++) nd.q[d] = q[d];
    }
    groups.clear();
    for (uint32_t k = 0; k < nodes.size();) {
        double hm = 0;                      // blocks stay compact, or thin debris would gather half the planet
        if (nodes[k].end - nodes[k].start <= GROUP)
            for (uint32_t i = nodes[k].start; i < nodes[k].end; i++) hm = std::max(hm, p.h[i]);
        if (nodes[k].leaf || (hm > 0 && nodes[k].size <= 5 * hm)) {
            groups.push_back({nodes[k].start, nodes[k].end});
            k = nodes[k].next;
        } else k++;
    }
}

void Tree::update_hmax(const Particles& p) {
#pragma omp parallel for schedule(dynamic, 256)
    for (size_t k = 0; k < nodes.size(); k++) {
        double hm = 0;
        for (uint32_t i = nodes[k].start; i < nodes[k].end; i++) hm = std::max(hm, p.h[i]);
        nodes[k].hmax = 1.000001f * (float)hm;
    }
}

void Tree::gravity(Particles& p, double theta, double eps, double G) const {
    const float eps2 = eps * eps;
#pragma omp parallel
    {
        std::vector<float> L[11];     // node list: x y z m qxx qyy qzz qxy qxz qyz
        std::vector<float> D[4];      // direct list: x y z m
#pragma omp for schedule(dynamic, 16)
        for (size_t g = 0; g < groups.size(); g++) {
            const Group gr = groups[g];
            double lo[3] = {1e30, 1e30, 1e30}, hi[3] = {-1e30, -1e30, -1e30};
            for (uint32_t i = gr.start; i < gr.end; i++) {
                const double r[3] = {p.x[i], p.y[i], p.z[i]};
                for (int d = 0; d < 3; d++) { lo[d] = std::min(lo[d], r[d]); hi[d] = std::max(hi[d], r[d]); }
            }
            const double o[3] = {0.5 * (lo[0] + hi[0]), 0.5 * (lo[1] + hi[1]), 0.5 * (lo[2] + hi[2])};
            for (auto& v : L) v.clear();
            for (auto& v : D) v.clear();
            for (uint32_t k = 0; k < nodes.size();) {
                const Node& nd = nodes[k];
                double d2 = 0;                    // squared distance from the block's box to the node's centre of mass
                bool touch = true;
                for (int d = 0; d < 3; d++) {
                    const double e = std::max({lo[d] - nd.com[d], nd.com[d] - hi[d], 0.0});
                    d2 += e * e;
                    touch = touch && lo[d] <= nd.hi[d] && hi[d] >= nd.lo[d];
                }
                if (!touch && nd.size * nd.size < theta * theta * d2) {
                    for (int d = 0; d < 3; d++) L[d].push_back(nd.com[d] - o[d]);
                    L[3].push_back(nd.mass);
                    for (int d = 0; d < 6; d++) L[4 + d].push_back(nd.q[d]);
                    k = nd.next;
                } else if (nd.leaf) {
                    for (uint32_t j = nd.start; j < nd.end; j++) {
                        D[0].push_back(p.x[j] - o[0]); D[1].push_back(p.y[j] - o[1]);
                        D[2].push_back(p.z[j] - o[2]); D[3].push_back(p.m[j]);
                    }
                    k = nd.next;
                } else k++;
            }
            const int nl = L[0].size(), nd = D[0].size();
            const float *lx = L[0].data(), *ly = L[1].data(), *lz = L[2].data(), *lm = L[3].data();
            const float *q0 = L[4].data(), *q1 = L[5].data(), *q2 = L[6].data(), *q3 = L[7].data(), *q4 = L[8].data(), *q5 = L[9].data();
            const float *dx_ = D[0].data(), *dy_ = D[1].data(), *dz_ = D[2].data(), *dm = D[3].data();
            for (uint32_t i = gr.start; i < gr.end; i++) {
                const float X = p.x[i] - o[0], Y = p.y[i] - o[1], Z = p.z[i] - o[2];
                float ax = 0, ay = 0, az = 0, ph = 0;
#pragma omp simd reduction(+ : ax, ay, az, ph)
                for (int j = 0; j < nl; j++) {
                    const float dx = lx[j] - X, dy = ly[j] - Y, dz = lz[j] - Z;
                    const float iv = 1.0f / std::sqrt(dx * dx + dy * dy + dz * dz + eps2), i2 = iv * iv, i3 = iv * i2;
                    const float qx = q0[j] * dx + q3[j] * dy + q4[j] * dz;
                    const float qy = q3[j] * dx + q1[j] * dy + q5[j] * dz;
                    const float qz = q4[j] * dx + q5[j] * dy + q2[j] * dz;
                    const float rq = dx * qx + dy * qy + dz * qz, i5 = i3 * i2, c = lm[j] * i3 + 2.5f * rq * i5 * i2;
                    ax += c * dx - i5 * qx; ay += c * dy - i5 * qy; az += c * dz - i5 * qz;
                    ph -= lm[j] * iv + 0.5f * rq * i5;
                }
                float bx = 0, by = 0, bz = 0, bp = 0;
#pragma omp simd reduction(+ : bx, by, bz, bp)
                for (int j = 0; j < nd; j++) {
                    const float dx = dx_[j] - X, dy = dy_[j] - Y, dz = dz_[j] - Z;
                    const float iv = 1.0f / std::sqrt(dx * dx + dy * dy + dz * dz + eps2), mi = dm[j] * iv, m3 = mi * iv * iv;
                    bx += m3 * dx; by += m3 * dy; bz += m3 * dz; bp -= mi;
                }
                p.ax[i] += G * (double(ax) + bx); p.ay[i] += G * (double(ay) + by); p.az[i] += G * (double(az) + bz);
                p.pot[i] = G * (double(ph) + bp + p.m[i] / eps);   // remove the self term
            }
        }
    }
}
