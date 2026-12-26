// Ray tracer for the Monaco video. Draws logged optimizer output (results/iterations.bin) on the real circuit.
// usage: render scene.bin iterations.bin frames.bin width height first last spp > raw RGB24 frames
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <numeric>
#include <thread>
#include <vector>
using std::max; using std::min; using std::vector;

struct V { float x, y, z; };
static inline V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline V operator*(V a, float s) { return {a.x * s, a.y * s, a.z * s}; }
static inline V operator*(V a, V b) { return {a.x * b.x, a.y * b.y, a.z * b.z}; }
static inline float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static inline float len(V a) { return std::sqrt(dot(a, a)); }
static inline V norm(V a) { float l = len(a); return l > 0 ? a * (1 / l) : a; }
static inline V mix(V a, V b, float t) { return a + (b - a) * t; }
static inline float clamp(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float ss(float a, float b, float x) { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
static inline uint32_t hsh(int a, int b, int c) { uint32_t h = a * 374761393u + b * 668265263u + c * 2147483647u; h = (h ^ (h >> 13)) * 1274126177u; return h ^ (h >> 16); }
static inline float rnd(int a, int b, int c) { return (hsh(a, b, c) & 0xffffff) / 16777216.f; }
static float noise(float x, float y) {
    int i = (int)std::floor(x), j = (int)std::floor(y); float u = x - i, v = y - j; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v);
    return (rnd(i, j, 5) * (1 - u) + rnd(i + 1, j, 5) * u) * (1 - v) + (rnd(i, j + 1, 5) * (1 - u) + rnd(i + 1, j + 1, 5) * u) * v;
}

// ---------------------------------------------------------------- mesh + BVH
struct Hit { float t = 1e30f, u = 0, v = 0; int tri = -1, part = -1; };
struct Node { float lo[3], hi[3]; int left, count; };
struct Mesh {
    vector<V> v, n; vector<float> uv, aux; vector<int> f, m; vector<Node> nodes; vector<float> tv;   // tv: v0,e1,e2
    void read(FILE *fp) {
        int h[2]; if (fread(h, 4, 2, fp) != 2) exit(1);
        v.resize(h[0]); n.resize(h[0]); uv.resize(2 * h[0]); f.resize(3 * h[1]); m.resize(h[1]); aux.resize(h[1]);
        size_t r = fread(v.data(), 12, h[0], fp) + fread(uv.data(), 8, h[0], fp) + fread(n.data(), 12, h[0], fp) + fread(f.data(), 12, h[1], fp) + fread(m.data(), 4, h[1], fp) + fread(aux.data(), 4, h[1], fp);
        if (r != 3u * h[0] + 3u * h[1]) { fprintf(stderr, "short scene file\n"); exit(1); }
        build();
    }
    void build() {
        int nt = m.size(); vector<int> id(nt); std::iota(id.begin(), id.end(), 0); vector<V> c(nt), lo(nt), hi(nt);
        for (int i = 0; i < nt; i++) {
            V a = v[f[3 * i]], b = v[f[3 * i + 1]], d = v[f[3 * i + 2]];
            lo[i] = {min(a.x, min(b.x, d.x)), min(a.y, min(b.y, d.y)), min(a.z, min(b.z, d.z))};
            hi[i] = {max(a.x, max(b.x, d.x)), max(a.y, max(b.y, d.y)), max(a.z, max(b.z, d.z))}; c[i] = (lo[i] + hi[i]) * .5f;
        }
        nodes.reserve(2 * nt); nodes.push_back({}); split(0, 0, nt, id, c, lo, hi);
        vector<int> nf(3 * nt), nm(nt); vector<float> na(nt); tv.resize(9 * nt);
        for (int i = 0; i < nt; i++) {
            int j = id[i]; nm[i] = m[j]; na[i] = aux[j]; for (int k = 0; k < 3; k++) nf[3 * i + k] = f[3 * j + k];
            V a = v[nf[3 * i]], b = v[nf[3 * i + 1]] - a, d = v[nf[3 * i + 2]] - a; float q[9] = {a.x, a.y, a.z, b.x, b.y, b.z, d.x, d.y, d.z}; memcpy(&tv[9 * i], q, 36);
        }
        f = nf; m = nm; aux = na;
    }
    static float area(V a, V b) { V d = b - a; return d.x * d.y + d.y * d.z + d.z * d.x; }
    void split(int ni, int a, int b, vector<int> &id, vector<V> &c, vector<V> &lo, vector<V> &hi) {
        V l = {1e30f, 1e30f, 1e30f}, h = l * -1, cl = l, ch = h;
        auto grow = [](V &l, V &h, V p, V q) { l = {min(l.x, p.x), min(l.y, p.y), min(l.z, p.z)}; h = {max(h.x, q.x), max(h.y, q.y), max(h.z, q.z)}; };
        for (int i = a; i < b; i++) { grow(l, h, lo[id[i]], hi[id[i]]); grow(cl, ch, c[id[i]], c[id[i]]); }
        Node nd; memcpy(nd.lo, &l, 12); memcpy(nd.hi, &h, 12); nd.left = a; nd.count = b - a;
        if (b - a > 3) {
            float best = area(l, h) * (b - a); int bx = -1, bs = 0; const int B = 16;
            for (int ax = 0; ax < 3; ax++) {
                float c0 = (&cl.x)[ax], c1 = (&ch.x)[ax]; if (c1 - c0 < 1e-6f) continue;
                V bl[B], bh[B]; int bc[B] = {}; for (int k = 0; k < B; k++) bl[k] = {1e30f, 1e30f, 1e30f}, bh[k] = bl[k] * -1;
                for (int i = a; i < b; i++) { int k = min(B - 1, (int)(((&c[id[i]].x)[ax] - c0) / (c1 - c0) * B)); bc[k]++; grow(bl[k], bh[k], lo[id[i]], hi[id[i]]); }
                float ra[B]; V rl = {1e30f, 1e30f, 1e30f}, rh = rl * -1; int rc = 0;
                for (int k = B - 1; k > 0; k--) { grow(rl, rh, bl[k], bh[k]); rc += bc[k]; ra[k] = rc ? area(rl, rh) * rc : 0; }
                V ll = {1e30f, 1e30f, 1e30f}, lh = ll * -1; int lc = 0;
                for (int k = 0; k < B - 1; k++) { grow(ll, lh, bl[k], bh[k]); lc += bc[k]; if (!lc || lc == b - a) continue; float s = area(ll, lh) * lc + ra[k + 1]; if (s < best) best = s, bx = ax, bs = k; }
            }
            if (bx >= 0) {
                float c0 = (&cl.x)[bx], c1 = (&ch.x)[bx];
                int mid = std::partition(id.begin() + a, id.begin() + b, [&](int i) { return min(15, (int)(((&c[i].x)[bx] - c0) / (c1 - c0) * 16)) <= bs; }) - id.begin();
                if (mid > a && mid < b) {
                    int L = nodes.size(); nodes.push_back({}); nodes.push_back({}); nd.left = L; nd.count = 0; nodes[ni] = nd;
                    split(L, a, mid, id, c, lo, hi); split(L + 1, mid, b, id, c, lo, hi); return;
                }
            }
        }
        nodes[ni] = nd;
    }
    static inline float slab(const Node &n, V o, V id, float tm) {
        float a = (n.lo[0] - o.x) * id.x, b = (n.hi[0] - o.x) * id.x, t0 = min(a, b), t1 = max(a, b);
        a = (n.lo[1] - o.y) * id.y; b = (n.hi[1] - o.y) * id.y; t0 = max(t0, min(a, b)); t1 = min(t1, max(a, b));
        a = (n.lo[2] - o.z) * id.z; b = (n.hi[2] - o.z) * id.z; t0 = max(t0, min(a, b)); t1 = min(t1, max(a, b));
        return t1 >= max(t0, 0.f) && t0 < tm ? t0 : 1e30f;
    }
    bool trace(V o, V d, Hit &h, bool any, int part) const {
        V id = {1 / d.x, 1 / d.y, 1 / d.z}; int st[64], sp = 0; bool got = false; if (slab(nodes[0], o, id, h.t) > 1e29f) return false; st[sp++] = 0;
        while (sp) {
            const Node &n = nodes[st[--sp]];
            if (n.count) {
                for (int i = n.left; i < n.left + n.count; i++) {
                    const float *q = &tv[9 * i]; V a = {q[0], q[1], q[2]}, e1 = {q[3], q[4], q[5]}, e2 = {q[6], q[7], q[8]};
                    V p = cross(d, e2); float det = dot(e1, p); if (std::fabs(det) < 1e-12f) continue; float inv = 1 / det; V s = o - a;
                    float u = dot(s, p) * inv; if (u < 0 || u > 1) continue; V r = cross(s, e1); float w = dot(d, r) * inv; if (w < 0 || u + w > 1) continue;
                    float t = dot(e2, r) * inv; if (t > 1e-4f && t < h.t) { h.t = t; h.u = u; h.v = w; h.tri = i; h.part = part; got = true; if (any) return true; }
                }
            } else {
                float a = slab(nodes[n.left], o, id, h.t), b = slab(nodes[n.left + 1], o, id, h.t); int x = n.left, y = n.left + 1; if (a > b) std::swap(a, b), std::swap(x, y);
                if (b < 1e29f) st[sp++] = y; if (a < 1e29f) st[sp++] = x;
            }
        }
        return got;
    }
};

// ---------------------------------------------------------------- per-frame input, written by shots.py
struct Frame {
    float cam[3], tgt[3], fov, pcam[3], ptgt[3], pfov, shutter;          // camera now and one frame ago
    float carOn, car[3], yaw, pitch, spin, steer;                         // car pose from the logged lap
    float iter, width, minpx, glow, alpha;                                // which optimizer iteration to draw
    float ghost[8][2];                                                    // earlier iterations: index, opacity
    float ellOn, rx, ry, fx, fy;                                          // friction limit and tire force, in metres drawn
    float dim, shade, pulse;                                              // shade < 0 darkens the bottom instead
    float r0, rlen, lamps, refRing;                                       // line drawn from r0 for rlen metres, street lamps, faint standstill grip ring
    float refx, refy;                                                     // scenery dimming, darker top for the text
};

static Mesh world; struct Part { Mesh m; V off; int kind; }; static vector<Part> parts;
static int X0, Y0, NX, NY, NT, NI, UP; static vector<uint8_t> land, park; static vector<float> coast, garden; static vector<float> gs, gl; static float LEN;
struct TP { float x, y, z, nx, ny, hw; }; static vector<TP> tr; static vector<float> it;
static Frame F; static vector<float> ln, lv, gn[8];                        // interpolated line for this frame
static const V SUN = norm({-.80f, -.42f, .36f});

static V speedColor(float v) {                                             // slow red, through amber, to fast cyan
    static const V c[5] = {{1.f, .02f, .09f}, {1.f, .15f, .02f}, {1.f, .50f, .04f}, {.66f, .78f, .62f}, {.04f, .62f, 1.f}};
    float t = clamp((v - 12) / (80 - 12), 0, 1) * 4; int i = min(3, (int)t); return mix(c[i], c[i + 1], t - i);
}
static V sky(V d) {
    float h = max(d.z, 0.f), az = .5f + .5f * dot(norm({d.x, d.y, 0}), norm({SUN.x, SUN.y, 0}));
    V hor = mix({.30f, .22f, .34f}, {1.0f, .46f, .20f}, az * az), mid = mix({.10f, .13f, .30f}, {.34f, .24f, .38f}, az * az), top = {.018f, .038f, .11f};
    V c = mix(hor, mid, ss(0, .22f, h)); c = mix(c, top, ss(.10f, .75f, h));
    float b = noise(d.x / (h + .12f) * 1.3f, d.y / (h + .12f) * 1.3f) * .6f + noise(d.x / (h + .12f) * 3.1f, d.y / (h + .12f) * 3.1f) * .4f;
    return c + mix({.05f, .04f, .07f}, {.45f, .18f, .10f}, az) * (ss(.50f, .85f, b) * ss(.02f, .10f, h) * (1 - ss(.35f, .6f, h)) * .7f);
}
static float soft(const vector<float> &m, V p) {                              // bilinear lookup of a blurred 0..1 mask
    float x = p.x - X0 - .5f, y = p.y - Y0 - .5f; int i = (int)std::floor(x), j = (int)std::floor(y); if (i < 0 || j < 0 || i >= NX - 1 || j >= NY - 1) return 0; x -= i; y -= j; const float *c = &m[(size_t)j * NX + i];
    return (c[0] * (1 - x) + c[1] * x) * (1 - y) + (c[NX] * (1 - x) + c[NX + 1] * x) * y;
}
static float shore(V p) {                                                   // smooth land mask: above .5 is land
    float x = p.x - X0 - .5f, y = p.y - Y0 - .5f; int i = (int)std::floor(x), j = (int)std::floor(y); if (i < 0 || j < 0 || i >= NX - 1 || j >= NY - 1) return p.z > 1 ? 1 : 0; x -= i; y -= j; const float *c = &coast[(size_t)j * NX + i];
    return (c[0] * (1 - x) + c[1] * x) * (1 - y) + (c[NX] * (1 - x) + c[NX + 1] * x) * y;
}
struct Near { bool ok; float s, lat, z; int i; float f; };
static Near nearTrack(V p) {                                               // exact projection seeded by the raster
    int a = (int)std::floor(p.x) - X0, b = (int)std::floor(p.y) - Y0; if (a < 0 || b < 0 || a >= NX || b >= NY) return {false};
    float s = gs[(size_t)b * NX + a]; if (s < 0) return {false};
    int i0 = (int)(s / LEN * NT); float best = 1e30f; Near r{true, 0, 0, 0, 0, 0};
    for (int k = -9; k <= 9; k++) {
        int i = (i0 + k + NT) % NT, j = (i + 1) % NT; float dx = tr[j].x - tr[i].x, dy = tr[j].y - tr[i].y, L2 = dx * dx + dy * dy;
        float f = clamp(((p.x - tr[i].x) * dx + (p.y - tr[i].y) * dy) / L2, 0, 1), qx = p.x - tr[i].x - f * dx, qy = p.y - tr[i].y - f * dy, d = qx * qx + qy * qy;
        if (d < best) { best = d; float l = std::sqrt(d) * (qx * tr[i].nx + qy * tr[i].ny > 0 ? 1 : -1); r = {true, (i + f) * LEN / NT, l, tr[i].z + f * (tr[j].z - tr[i].z), i, f}; }
    }
    return r;
}
static inline float shown(float s) { if (F.rlen > LEN) return 1; float q = std::fmod(s - F.r0 + 2 * LEN, LEN); return ss(-1, 7, F.rlen - q); }
static inline float tip(float s) { if (F.rlen > LEN || F.rlen < 0) return 0; float q = F.rlen - std::fmod(s - F.r0 + 2 * LEN, LEN); return q > 0 ? std::exp(-q / 28) : 0; }
static inline float at(const vector<float> &a, const Near &n) { return a[n.i] * (1 - n.f) + a[(n.i + 1) % NT] * n.f; }
static V lineEmit(const Near &n, float px) {                               // glowing line painted on the ground, antialiased
    float vis = shown(n.s); if (vis <= 0) return {0, 0, 0};
    V c = {0, 0, 0}; float w = max(F.width * .5f, F.minpx * px * .5f); if (F.pulse >= 0) { float q = std::fmod(F.pulse - n.s + LEN, LEN); if (q < 260) w *= 1 + 1.1f * std::exp(-q / 70) * ss(0, 14, q); } float e = max(px * .7f, .02f);
    for (int g = 0; g < 8; g++) if (F.ghost[g][1] > 0) {
        float d = std::fabs(n.lat - at(gn[g], n)), wg = max(g == 0 ? .09f : .05f, px * .55f); c = c + V{.34f, .50f, .95f} * (F.ghost[g][1] * (1 - ss(wg - e * .5f, wg + e, d)));
    }
    float d = std::fabs(n.lat - at(ln, n)); V col = speedColor(at(lv, n));
    float tp = tip(n.s); w *= 1 + .8f * tp; col = mix(col, {1.8f, 1.7f, 1.5f}, .8f * tp); float core = 1 - ss(w - e, w + e, d), hot = 1 - ss(0, w * .75f, d), r = w * 2.6f + .35f;
    if (F.pulse >= 0) { float q = std::fmod(F.pulse - n.s + LEN, LEN), a = q < 260 ? std::exp(-q / 90) : 0; col = mix(col, {1.7f, 1.6f, 1.5f}, .85f * a); core *= 1 + .6f * a; }   // light running along the lap
    return c + (col * (core * 3.2f + F.glow * .30f / (1 + (d / r) * (d / r) * 2)) + V{1, 1, 1} * (hot * hot * core * .7f)) * (F.alpha * vis);
}
static V lineLight(V p, V n) {                                             // light the line throws on nearby surfaces
    Near q = nearTrack(p); if (!q.ok) return {0, 0, 0};
    float dl = at(ln, q) - q.lat, dz = q.z + .05f - p.z, d2 = dl * dl + dz * dz; if (d2 > 900) return {0, 0, 0};
    V L = {tr[q.i].nx * dl, tr[q.i].ny * dl, dz}; float c = dot(n, norm(L)) * .6f + .4f;
    return speedColor(at(lv, q)) * (F.glow * F.alpha * shown(q.s) * 1.5f * max(c, 0.f) / (1.2f + d2));
}
static V lampLight(V p, V n) {                                             // warm street lamps every 32 m, alternating sides (decorative)
    if (F.lamps <= 0) return {0, 0, 0}; Near q = nearTrack(p); if (!q.ok || std::fabs(q.lat) > 28) return {0, 0, 0}; int k0 = (int)std::floor(q.s / 32), n1 = (int)(LEN / 32); float e = 0;
    for (int k = k0 - 1; k <= k0 + 2; k++) {
        int kk = (k + n1) % n1; float ds = kk * 32 - q.s; if (ds > LEN / 2) ds -= LEN; if (ds < -LEN / 2) ds += LEN; int i = (int)(kk * 32 / LEN * NT) % NT; float side = kk & 1 ? 1 : -1, dl = side * (tr[i].hw - .5f) - q.lat, dz = tr[i].z + 7.2f - p.z; if (dz < .2f) continue;
        V t = {tr[q.i].ny, -tr[q.i].nx, 0}, L = {t.x * ds + tr[q.i].nx * dl, t.y * ds + tr[q.i].ny * dl, dz}; float d2 = dot(L, L), c = max(0.f, dot(n, L) / std::sqrt(d2)), down = dz / std::sqrt(d2); e += c * down * down / d2;
    }
    return V{1.f, .62f, .30f} * (e * 34 * F.lamps);
}
struct Xf { float c, s, cp, sp; V o; } cx;
static inline V toCar(V p) { V q = p - cx.o; float x = q.x * cx.c + q.y * cx.s, y = -q.x * cx.s + q.y * cx.c; return {x * cx.cp + q.z * cx.sp, y, -x * cx.sp + q.z * cx.cp}; }
static inline V dirCar(V q) { float x = q.x * cx.c + q.y * cx.s, y = -q.x * cx.s + q.y * cx.c; return {x * cx.cp + q.z * cx.sp, y, -x * cx.sp + q.z * cx.cp}; }
static inline V fromCar(V p) { float x = p.x * cx.cp - p.z * cx.sp, z = p.x * cx.sp + p.z * cx.cp; return {x * cx.c - p.y * cx.s, x * cx.s + p.y * cx.c, z}; }
static inline V rotPart(V p, int k, bool inv) {                            // wheel: spin about y, then steer about z
    float a = F.spin, b = parts[k].kind == 2 ? F.steer : 0, ca = std::cos(a), sa = std::sin(a), cb = std::cos(b), sb = std::sin(b);
    if (inv) { float x = p.x * cb + p.y * sb, y = -p.x * sb + p.y * cb; return {x * ca - p.z * sa, y, x * sa + p.z * ca}; }
    float x = p.x * ca + p.z * sa, z = -p.x * sa + p.z * ca; return {x * cb - p.y * sb, x * sb + p.y * cb, z};
}
static bool trace(V o, V d, Hit &h, bool any) {
    bool g = false;
    if (F.carOn > 0) {
        V lo = toCar(o), ld = dirCar(d); float b = dot(lo, ld), c = dot(lo, lo) - 12.f;
        if (b * b - c > 0 && (b < 0 || c < 0)) for (size_t k = 0; k < parts.size(); k++) {
            if (parts[k].kind == 0) g |= parts[k].m.trace(lo, ld, h, any, k);
            else g |= parts[k].m.trace(rotPart(lo - parts[k].off, k, true), rotPart(ld, k, true), h, any, k);
            if (g && any) return true;
        }
    }
    return world.trace(o, d, h, any, -1) || g;
}

struct Surf { V c; float depth; bool car; };
static Surf shade(V o, V d, float cone, int depth) {
    Hit h; if (!trace(o, d, h, false)) return {sky(d), 1e9f, false};
    for (int k = 0; k < 8 && h.part < 0; k++) {                            // look through: ground sheet past the coastline, lamps next to the camera
        V p = o + d * h.t; int m = world.m[h.tri]; if (m == 8 || m == 9) { if (depth > 0 || rnd((int)(d.x * 4e6f), (int)(d.y * 4e6f), (int)(d.z * 4e6f)) < ss(13, 28, h.t)) break; } else if (m != 0 || p.z < .1f || shore(p) > .5f) break; Hit g; float t0 = h.t + .01f; if (!trace(o + d * t0, d, g, false)) return {sky(d), 1e9f, false}; g.t += t0; h = g;
    }
    V p = o + d * h.t; const Mesh &M = h.part < 0 ? world : parts[h.part].m; int a = M.f[3 * h.tri], b = M.f[3 * h.tri + 1], c = M.f[3 * h.tri + 2], mat = M.m[h.tri];
    const float *q = &M.tv[9 * h.tri]; V gn_ = norm(cross({q[3], q[4], q[5]}, {q[6], q[7], q[8]})), n = M.n[a] * (1 - h.u - h.v) + M.n[b] * h.u + M.n[c] * h.v; n = dot(n, n) > .01f ? norm(n) : gn_;
    if (h.part >= 0) { if (parts[h.part].kind) n = rotPart(n, h.part, false); n = fromCar(n); }
    if (dot(n, d) > 0) n = n * -1;
    float u = M.uv[2 * a] * (1 - h.u - h.v) + M.uv[2 * b] * h.u + M.uv[2 * c] * h.v, w = M.uv[2 * a + 1] * (1 - h.u - h.v) + M.uv[2 * b + 1] * h.u + M.uv[2 * c + 1] * h.v, ax = M.aux[h.tri];
    float cosv = max(.03f, std::fabs(dot(n, d))), px = cone * h.t, pg = px / std::sqrt(cosv); V alb = {.3f, .3f, .3f}, em = {0, 0, 0}; float refl = 0, ao = 1; bool lit = true, line = false; V sun = {1.35f, .60f, .34f};
    if (mat <= 1) {                                                        // ground, water, road
        int ia = (int)std::floor(p.x) - X0, ib = (int)std::floor(p.y) - Y0; bool in = ia >= 0 && ib >= 0 && ia < NX && ib < NY; size_t k = in ? (size_t)ib * NX + ia : 0;
        bool sea = mat == 0 && p.z < .1f, pool = mat == 0 && in && park[k] == 2;
        if (sea && shore({p.x, p.y, 0}) > .5f) { float f = 1 - std::exp(-h.t / 9500); return {mix(V{.045f, .045f, .055f} * F.dim, sky(norm({d.x, d.y, .01f})), f), h.t, false}; }   // quay wall
        if (sea || pool) {
            float fd = 1 / (1 + px * 1.6f), e = .6f; auto H = [&](float x, float y) { return noise(x * .55f, y * .85f) * .5f + noise(x * 1.7f + 9, y * 1.4f) * .22f; };
            V wn = norm({-(H(p.x + e, p.y) - H(p.x, p.y)) * .22f * fd, -(H(p.x, p.y + e) - H(p.x, p.y)) * .22f * fd, 1}); float cs = max(.02f, -dot(wn, d)), fr = .03f + .97f * std::pow(1 - cs, 5.f);
            V body = pool ? V{.02f, .20f, .25f} : V{.010f, .040f, .070f}, r = d + wn * (2 * cs); r.z = max(r.z, .02f); r = norm(r);
            V rc = depth < 1 ? shade(p + V{0, 0, .02f}, r, cone * 2 + .002f, depth + 1).c : sky(r); V col = body * (.75f * (1 - fr)) + rc * fr;
            float f = 1 - std::exp(-h.t / 9500); return {mix(col * F.dim, sky(norm({d.x, d.y, .01f})), f), h.t, false};
        }
        Near nt = nearTrack(p);
        if (mat == 1) {
            float g = noise(p.x * 9, p.y * 9) * .5f + noise(p.x * 31, p.y * 31) * .5f, det = 1 / (1 + px * 25), hw = tr[nt.i].hw, al = std::fabs(nt.lat);
            alb = V{.070f, .072f, .080f} * (1 + (g - .5f) * .55f * det) * (.88f + .24f * noise(p.x * .35f, p.y * .35f));
            float edge = 1 - ss(.07f, .07f + max(px, .02f), std::fabs(al - hw + .32f)); alb = mix(alb, {.62f, .62f, .62f}, edge * min(1.f, .14f / max(px, .02f)) * .8f);
            int i1 = (nt.i + 24) % NT, i2 = (nt.i - 24 + NT) % NT; float turn = (tr[i2].nx * tr[i1].ny - tr[i2].ny * tr[i1].nx) / (48 * LEN / NT);   // curvature from the normals
            if (std::fabs(turn) > .028f && nt.lat * turn > 0 && al > hw - .85f) { float t = nt.s * .7f; bool r = (int)std::floor(t) & 1; V kerb = r ? V{.62f, .05f, .05f} : V{.72f, .72f, .72f}; alb = px > .5f ? V{.55f, .3f, .3f} : kerb; }
            refl = .02f;
        } else {
            float gm = soft(garden, p), gw = max(.04f, pg * .12f), gd = 1 / (1 + px * 6); V tc = mix(V{.115f, .110f, .115f}, V{.035f, .085f, .040f} * (1 + gd * (noise(p.x * 5, p.y * 5) - .5f) * .7f), ss(.5f - gw, .5f + gw, gm)); float sl = 1 - ss(.55f, .8f, n.z); if (!in || p.z > 60) tc = mix({.05f, .075f, .055f}, {.16f, .15f, .14f}, noise(p.x * .02f, p.y * .02f)); float st = noise(p.z * 1.1f + noise(p.x * .15f, p.y * .15f) * 3, (p.x + p.y) * .06f), vg = ss(.42f, .62f, noise(p.x * .13f + p.z * .1f, p.y * .13f + 7)); alb = mix(tc * (.8f + .4f * noise(p.x * .2f, p.y * .2f)), mix(V{.20f, .165f, .14f} * (.55f + .75f * st), V{.04f, .085f, .045f}, vg), sl);
            if (!in || p.x < -480 || p.y > 720) {                          // distant hillside lights
                int hx = (int)std::floor(p.x / 26), hy = (int)std::floor(p.y / 26); if (rnd(hx, hy, 3) < .30f) { float ex = (hx + .2f + .6f * rnd(hx, hy, 8)) * 26 - p.x, ey = (hy + .2f + .6f * rnd(hx, hy, 9)) * 26 - p.y, r = max(1.6f, px * .9f); em = V{1.5f, .85f, .38f} * (std::exp(-(ex * ex + ey * ey) / (r * r)) * min(1.f, 2.f / r) * 1.3f); }
            }
        }
        if (nt.ok) { em = em + lineEmit(nt, pg); line = true; }
        if (F.carOn > 0) { V l = toCar(p); float ex = max(std::fabs(l.x - .3f) - 2.3f, 0.f), ey = max(std::fabs(l.y) - .62f, 0.f), e = std::sqrt(ex * ex + ey * ey); ao = .16f + .84f * ss(0, 1.1f, e); em = em * (1 - .78f * (1 - ss(0, .8f, ey)) * ss(-3.0f, -1.9f, l.x) * (1 - ss(2.6f, 3.3f, l.x))); }
    } else if (mat == 2) { float r = .5f + .5f * std::cos(w * 6.283f / .32f); alb = V{.42f, .43f, .46f} * (px < .1f ? .55f + .45f * r : .75f); if (w > .82f) alb = ((int)std::floor(u / 4) & 1) ? V{.6f, .07f, .06f} : V{.65f, .65f, .65f}; ao = .55f + .45f * ss(0, .6f, w); refl = .05f; }
    else if (mat == 3) {                                                   // building wall with procedural windows
        int id = (int)(ax * 9973); float hr = rnd(id, 1, 1); static const V pal[6] = {{.62f, .52f, .40f}, {.60f, .42f, .32f}, {.66f, .60f, .52f}, {.55f, .50f, .47f}, {.63f, .50f, .33f}, {.50f, .49f, .50f}}; alb = pal[id % 6] * (.75f + .35f * hr);
        float fh = 3.2f, bw = 2.6f + 1.4f * rnd(id, 2, 1), fu = u / bw, fw = w / fh; int iu = (int)std::floor(fu), iw = (int)std::floor(fw); fu -= iu; fw -= iw;
        float e = max(.02f, pg / 3), win = ss(.24f - e, .24f + e, fu) * (1 - ss(.76f - e, .76f + e, fu)) * ss(.12f - e, .12f + e, fw) * (1 - ss(.80f - e, .80f + e, fw)) * (pg < .2f ? ss(.012f, .022f, std::fabs(fu - .5f)) : 1.f), far = ss(.6f, 2.4f, pg);
        float r = rnd(iu + id, iw, id), on = r < .34f ? 1.f : 0.f; V wc = mix({1.9f, 1.05f, .42f}, {1.7f, 1.35f, .85f}, rnd(iu, iw, id + 7)) * (.35f + .75f * rnd(iu, iw, id + 3));
        win = win * (1 - far) + .33f * far; on = on * (1 - far) + .30f * far; V wa = mix(wc, V{1.8f, 1.1f, .55f} * .72f, far); alb = mix(alb, {.05f, .06f, .08f}, win); em = wa * (win * on * .62f);
        if (id & 1) { float bal = (1 - ss(.30f - e, .30f + e, fw)) * (1 - far); bool rail = pg > .06f || std::fmod(u * 7, 1.f) < .5f || fw < .05f; if (rail) { alb = mix(alb, {.42f, .41f, .42f}, bal * (pg > .06f ? .55f : .9f)); em = em * (1 - bal * (pg > .06f ? .5f : .9f)); } }
        alb = alb * (1 - .45f * (1 - ss(.0f, .05f + e, 1 - fw)) * (1 - far)) * (.86f + .22f * noise(u * .4f + id, w * .25f));
        ao = .6f + .4f * ss(0, 14, w - 4);
    } else if (mat == 4) { float hr = rnd((int)(ax * 9973), 4, 1); alb = hr < .45f ? V{.34f, .15f, .09f} : V{.24f, .23f, .23f}; alb = alb * (.8f + .3f * noise(p.x * .8f, p.y * .8f)); }
    else if (mat == 5) { alb = {.80f, .80f, .82f}; refl = .05f; }
    else if (mat == 6) { alb = {.05f, .05f, .06f}; float r = rnd((int)std::floor(u * .5f), (int)(ax * 999), 2); em = V{1.7f, 1.05f, .5f} * (r < .6f ? .75f : .1f); refl = .1f; }
    else if (mat == 8) { alb = {.10f, .10f, .11f}; } else if (mat == 9) { alb = {.5f, .5f, .5f}; em = V{4.2f, 2.5f, 1.15f} * F.lamps; }
    else if (mat == 7) { alb = V{.035f, .080f, .040f} * (.5f + .6f * ax + .6f * noise(p.x * 2.3f + p.z, p.y * 2.3f + p.z)); }
    else if (mat == 10) { alb = {.80f, .80f, .80f}; refl = .06f; V l = toCar(p); if (h.part == 0 && std::fabs(l.y) < .075f + .03f * ss(0, 2, l.x) * 0 && l.z > .3f && l.x > -2 && n.z > .12f) alb = {.95f, .27f, .02f}; } else if (mat == 11) { alb = {.95f, .27f, .02f}; refl = .06f; }
    else if (mat == 12) { alb = {.028f, .028f, .032f}; refl = .05f; } else if (mat == 13) { alb = {.030f, .030f, .031f}; refl = .012f; }
    else if (mat == 14) { alb = {.30f, .30f, .32f}; refl = .18f; } else if (mat == 15) { em = {5, .08f, .05f}; } else if (mat == 16) { alb = {.02f, .02f, .03f}; refl = .35f; } else if (mat == 17) { alb = {.010f, .010f, .011f}; }
    float nl = dot(n, SUN), sh = 0; V po = p + n * (.004f + h.t * 2e-5f);
    if (lit && nl > 0) { Hit s; s.t = 4000; sh = trace(po, SUN, s, true) ? 0 : 1; }
    V amb = mix({.085f, .075f, .095f}, {.20f, .25f, .43f}, .5f + .5f * n.z) + V{.30f, .16f, .12f} * (.22f * max(0.f, dot(n, norm({SUN.x, SUN.y, 0})))) ;
    V col = alb * (amb * ao + sun * (max(nl, 0.f) * sh * (.4f + .6f * ao)));
    if (!line) col = col + alb * lineLight(p, n);
    if (h.part >= 0 || mat <= 3) col = col + alb * lampLight(p, n);
    if (refl > 0 && depth < 1) {
        float cs = max(0.f, -dot(n, d)), fr = refl + (1 - refl) * std::pow(1 - cs, 5.f) * (mat >= 10 ? .75f : mat == 1 ? .12f : .25f); V r = d + n * (2 * cs);
        if (mat >= 10 || (mat == 1 && fr > .03f && false)) { V rc = r.z > -.02f && mat != 14 ? shade(po, norm(r), cone * 3 + .004f, depth + 1).c : V{.04f, .04f, .05f}; col = col * (1 - fr) + rc * fr; V hv = norm(SUN - d); float sp = std::pow(max(0.f, dot(n, hv)), 260.f) * sh; col = col + sun * (sp * (mat == 13 ? .1f : 1.6f)); }
        else col = col * (1 - fr) + sky(norm({r.x, r.y, max(r.z, .02f)})) * fr;
    }
    bool car = h.part >= 0; col = (car ? col : col * F.dim) + em; float f = 1 - std::exp(-h.t / 9500);
    return {mix(col, sky(norm({d.x, d.y, .01f})), f), h.t, car};
}

struct Cam { V o, f, r, u; float k; };
static Cam makeCam(const float *o, const float *t, float fov, int H) { Cam c; c.o = {o[0], o[1], o[2]}; c.f = norm(V{t[0], t[1], t[2]} - c.o); c.r = norm(cross(c.f, {0, 0, 1})); c.u = cross(c.r, c.f); c.k = std::tan(fov * .5f * 3.14159265f / 180) / (H * .5f); return c; }
static V friction(V o, V d, float maxT, float cone) {                      // friction limit ring and tire force arrow on the ground
    if (F.ellOn <= 0 || d.z >= 0) return {0, 0, 0}; float t = (F.car[2] + .12f - o.z) / d.z; if (t > maxT) return {0, 0, 0}; V l = toCar(o + d * t); float px = cone * t;
    float r = std::sqrt(l.x * l.x / (F.rx * F.rx) + l.y * l.y / (F.ry * F.ry)), g = std::sqrt(l.x * l.x / std::pow(F.rx, 4.f) + l.y * l.y / std::pow(F.ry, 4.f)) / max(r, .01f), e = max(px, .02f);
    float dist = std::fabs(r - 1) / max(g, .01f), ring = 1 - ss(.07f, .07f + e, dist); V c = V{1.f, .50f, .16f} * (ring * 2.6f + .5f / (1 + dist * dist * 10)) + V{1.f, .5f, .16f} * (r < 1 ? .05f : 0);
    if (F.refRing > 0) { float r2 = std::sqrt(l.x * l.x / (F.refx * F.refx) + l.y * l.y / (F.refy * F.refy)), g2 = std::sqrt(l.x * l.x / std::pow(F.refx, 4.f) + l.y * l.y / std::pow(F.refy, 4.f)) / max(r2, .01f), a = std::atan2(l.y, l.x) * 14 / 3.14159265f; float dd = std::fabs(r2 - 1) / max(g2, .01f); c = c + V{.9f, .9f, 1.f} * ((1 - ss(.05f, .05f + e, dd)) * (std::fmod(a + 28, 2.f) < 1.15f ? .9f : 0.f) * F.refRing); }
    float L = std::sqrt(F.fx * F.fx + F.fy * F.fy); if (L > .6f) { float dx = F.fx / L, dy = F.fy / L, a = l.x * dx + l.y * dy, b = std::fabs(-l.x * dy + l.y * dx), hd = 1.05f;
        float s = a > 0 && a < L - hd ? 1 - ss(.16f, .16f + e, b) : a >= L - hd && a < L ? 1 - ss((L - a) * .48f, (L - a) * .48f + e, b) : 0; c = mix(c, {3.f, 2.6f, 2.0f}, s); }
    return c * F.ellOn;
}

int main(int argc, char **argv) {
    if (argc < 9) { fprintf(stderr, "usage: render scene iterations frames W H first last spp\n"); return 1; }
    int W = atoi(argv[4]), H = atoi(argv[5]), f0 = atoi(argv[6]), f1 = atoi(argv[7]), spp = atoi(argv[8]);
    FILE *fp = fopen(argv[1], "rb"); if (!fp) { perror(argv[1]); return 1; }
    world.read(fp); int g[4]; size_t r = fread(g, 4, 4, fp); X0 = g[0]; Y0 = g[1]; NX = g[2]; NY = g[3]; size_t N = (size_t)NX * NY; land.resize(N); park.resize(N); gs.resize(N); gl.resize(N);
    r += fread(land.data(), 1, N, fp) + fread(park.data(), 1, N, fp) + fread(gs.data(), 4, N, fp) + fread(gl.data(), 4, N, fp); r += fread(&NT, 4, 1, fp);
    vector<float> q(6 * NT); r += fread(q.data(), 4, 6 * NT, fp) + fread(&LEN, 4, 1, fp); tr.resize(NT); for (int i = 0; i < NT; i++) tr[i] = {q[6 * i], q[6 * i + 1], q[6 * i + 2], q[6 * i + 3], q[6 * i + 4], q[6 * i + 5]};
    int np; r += fread(&np, 4, 1, fp); parts.resize(np); for (auto &p : parts) { p.m.read(fp); r += fread(&p.off, 4, 3, fp) + fread(&p.kind, 4, 1, fp); } fclose(fp);
    coast.assign(N, 0); for (int j = 0; j < NY; j++) for (int i = 0; i < NX; i++) { float s = 0; for (int b = -1; b <= 1; b++) for (int a = -1; a <= 1; a++) s += land[(size_t)min(NY - 1, max(0, j + b)) * NX + min(NX - 1, max(0, i + a))]; coast[(size_t)j * NX + i] = s / 9; }
    garden.assign(N, 0); for (int j = 2; j < NY - 2; j++) for (int i = 2; i < NX - 2; i++) { float s = 0; for (int b = -2; b <= 2; b++) for (int a = -2; a <= 2; a++) s += park[(size_t)(j + b) * NX + i + a] == 1; garden[(size_t)j * NX + i] = s / 25; }
    fp = fopen(argv[2], "rb"); if (!fp) { perror(argv[2]); return 1; } int hd[2]; r += fread(hd, 4, 2, fp); NI = hd[0]; int NN = hd[1]; UP = NT / NN; if (NT % NN) { fprintf(stderr, "node count mismatch\n"); return 1; } it.resize((size_t)2 * NI * NN); r += fread(it.data(), 8, (size_t)NI * NN, fp); fclose(fp);
    FILE *ff = fopen(argv[3], "rb"); if (!ff) { perror(argv[3]); return 1; }
    ln.resize(NT); lv.resize(NT); for (auto &x : gn) x.resize(NT); vector<V> hdr(W * H), tmp(W * H); vector<float> dep(W * H); vector<uint8_t> isCar(W * H), out(3 * W * H); int nth = max(1u, std::thread::hardware_concurrency());
    auto par = [&](auto fn) { std::atomic<int> y{0}; vector<std::thread> th; for (int t = 0; t < nth; t++) th.emplace_back([&] { int k; while ((k = y.fetch_add(8)) < H) for (int j = k; j < min(H, k + 8); j++) fn(j); }); for (auto &t : th) t.join(); };
    static const float J[8][2] = {{.375f, .125f}, {.875f, .375f}, {.625f, .875f}, {.125f, .625f}, {.6f, .3f}, {.3f, .4f}, {.7f, .65f}, {.4f, .75f}};
    for (int fr = f0; fr < f1; fr++) {
        fseek(ff, (long)fr * sizeof(Frame), SEEK_SET); if (fread(&F, sizeof F, 1, ff) != 1) { fprintf(stderr, "no frame %d\n", fr); return 1; }
        auto load = [&](float k, vector<float> &n, vector<float> *v) { int a = (int)clamp(k, 0, NI - 1), b = min(a + 1, NI - 1); float t = clamp(k - a, 0, 1); for (int i = 0; i < NT; i++) {                                     // Catmull-Rom between the optimizer's nodes
            int j = i / UP; float x = (i % UP) / (float)UP, w[4] = {-.5f * x + x * x - .5f * x * x * x, 1 - 2.5f * x * x + 1.5f * x * x * x, .5f * x + 2 * x * x - 1.5f * x * x * x, -.5f * x * x + .5f * x * x * x}, o[2] = {0, 0};
            for (int m = 0; m < 4; m++) { size_t c = (j + m - 1 + NN) % NN; for (int q = 0; q < 2; q++) o[q] += w[m] * (it[2 * (a * (size_t)NN + c) + q] * (1 - t) + it[2 * (b * (size_t)NN + c) + q] * t); }
            n[i] = o[0]; if (v) (*v)[i] = o[1]; } };
        load(F.iter, ln, &lv); for (int k = 0; k < 8; k++) if (F.ghost[k][1] > 0) load(F.ghost[k][0], gn[k], nullptr);
        cx = {std::cos(F.yaw), std::sin(F.yaw), std::cos(F.pitch), std::sin(F.pitch), {F.car[0], F.car[1], F.car[2]}};
        Cam C = makeCam(F.cam, F.tgt, F.fov, H), P = makeCam(F.pcam, F.ptgt, F.pfov, H); float cone = C.k;
        auto sample = [&](int x, int y, int k) { float a = (x + J[k][0] - W * .5f) * C.k, b = -(y + J[k][1] - H * .5f) * C.k; V d = norm(C.f + C.r * a + C.u * b); Surf s = shade(C.o, d, cone, 0); s.c = s.c + friction(C.o, d, s.car ? s.depth : 1e9f, cone); s.c = {min(s.c.x, 12.f), min(s.c.y, 12.f), min(s.c.z, 12.f)}; return s; };
        par([&](int y) { for (int x = 0; x < W; x++) { V c = {0, 0, 0}; int nc = 0; float z = 1e9f; int n0 = min(spp, 4); for (int k = 0; k < n0; k++) { Surf s = sample(x, y, k); V m = s.c; float w = 1 / (1 + max(m.x, max(m.y, m.z)) * .25f); c = c + V{m.x * w, m.y * w, m.z * w}; nc += s.car; z = min(z, s.depth); }
            c = c * (1.f / n0); float w = 1 / (1 - min(.24f, max(c.x, max(c.y, c.z)) * .25f / 1.f)); c = c * w; hdr[y * W + x] = c; dep[y * W + x] = z; isCar[y * W + x] = nc * 2 >= n0; } });
        if (F.shutter > 0) {                                               // camera motion blur; the tracked car stays sharp
            par([&](int y) { for (int x = 0; x < W; x++) { int i = y * W + x; tmp[i] = hdr[i]; if (isCar[i]) continue;
                float a = (x + .5f - W * .5f) * C.k, b = -(y + .5f - H * .5f) * C.k; V p = C.o + norm(C.f + C.r * a + C.u * b) * min(dep[i], 5000.f), q = p - P.o; float qz = dot(q, P.f); if (qz < .1f) continue;
                float vx = (dot(q, P.r) / qz / P.k + W * .5f - x - .5f) * F.shutter, vy = (-dot(q, P.u) / qz / P.k + H * .5f - y - .5f) * F.shutter, L = std::sqrt(vx * vx + vy * vy); if (L < .7f) continue; float lim = W * .07f; if (L > lim) vx *= lim / L, vy *= lim / L, L = lim;
                int n = min(24, 3 + (int)(L * .6f)); V c = {0, 0, 0}; float w = 0; float j = rnd(x, y, 1) - .5f; for (int k = 0; k < n; k++) { float t = (k + .5f + j) / n - .5f; int X = (int)(x + .5f + vx * t), Y = (int)(y + .5f + vy * t); if (X < 0 || Y < 0 || X >= W || Y >= H || isCar[Y * W + X]) continue; c = c + hdr[Y * W + X]; w += 1; }
                if (w > 0) tmp[i] = c * (1 / w); } }); hdr.swap(tmp);
        }
        vector<V> bl(W * H, V{0, 0, 0}); int w2 = W, h2 = H; vector<V> lvl(hdr); for (auto &c : lvl) { float m = max(c.x, max(c.y, c.z)), k = max(0.f, m - .95f) / max(m, 1e-3f); c = c * k; }   // bloom pyramid
        for (int L = 0; L < 6; L++) {
            int a = w2 / 2, b = h2 / 2; if (a < 8) break; vector<V> dn(a * b); for (int y = 0; y < b; y++) for (int x = 0; x < a; x++) dn[y * a + x] = (lvl[2 * y * w2 + 2 * x] + lvl[2 * y * w2 + 2 * x + 1] + lvl[(2 * y + 1) * w2 + 2 * x] + lvl[(2 * y + 1) * w2 + 2 * x + 1]) * .25f;
            vector<V> t2(a * b); static const float G[4] = {.383f, .242f, .061f, .006f}; for (int ps = 0; ps < 2; ps++) { for (int y = 0; y < b; y++) for (int x = 0; x < a; x++) { V s = dn[y * a + x] * G[0]; for (int k = 1; k < 4; k++) s = s + (ps ? dn[max(0, y - k) * a + x] + dn[min(b - 1, y + k) * a + x] : dn[y * a + max(0, x - k)] + dn[y * a + min(a - 1, x + k)]) * G[k]; t2[y * a + x] = s; } dn.swap(t2); }
            float wt = .13f; par([&](int y) { for (int x = 0; x < W; x++) { float fx = (x + .5f) * a / W - .5f, fy = (y + .5f) * b / H - .5f; int i = clamp(std::floor(fx), 0, a - 2), j = clamp(std::floor(fy), 0, b - 2); fx = clamp(fx - i, 0, 1); fy = clamp(fy - j, 0, 1); bl[y * W + x] = bl[y * W + x] + mix(mix(dn[j * a + i], dn[j * a + i + 1], fx), mix(dn[(j + 1) * a + i], dn[(j + 1) * a + i + 1], fx), fy) * wt; } });
            lvl = dn; w2 = a; h2 = b;
        }
        par([&](int y) { for (int x = 0; x < W; x++) { V c = hdr[y * W + x] + bl[y * W + x]; float dx = (x - W * .5f) / W, dy = (y - H * .5f) / H, vg = 1 - .45f * (dx * dx + dy * dy); float tp = F.shade >= 0 ? 1 - F.shade * (1 - ss(.10f, .42f, (float)y / H)) : 1 + F.shade * ss(.56f, .72f, (float)y / H); c = c * (vg * tp * 1.18f);
            auto tm = [](float v) { v = max(v, 0.f); return clamp(v * (2.51f * v + .03f) / (v * (2.43f * v + .59f) + .14f), 0, 1); }; float o[3] = {tm(c.x), tm(c.y), tm(c.z)}; for (int k = 0; k < 3; k++) out[3 * (y * W + x) + k] = (uint8_t)clamp(std::pow(o[k], 1 / 2.2f) * 255 + rnd(x, y, k + 11), 0, 255); } });
        fwrite(out.data(), 1, out.size(), stdout); fflush(stdout); fprintf(stderr, "frame %d\n", fr);
    }
    return r ? 0 : 1;
}
