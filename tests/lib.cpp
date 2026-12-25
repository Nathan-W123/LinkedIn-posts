// C interface to src/ so the Python tests can call the simulation code directly.
#include <cstring>
#include "../src/eos.hpp"
#include "../src/sph.hpp"
#include "../src/state.hpp"
#include "../src/tree.hpp"

extern "C" {
void c_eos(int mat, int n, const double* rho, const double* u, double* P, double* c2) {
    for (int i = 0; i < n; i++) { const EosResult e = eos(mat, rho[i], u[i]); P[i] = e.P; c2[i] = e.c2; }
}
void c_params(int mat, double* out) { std::memcpy(out, &TILL[mat], sizeof(Tillotson)); }
long c_count(const char* chk) { return load_checkpoint(chk).p.n(); }

// Tree and direct-sum gravity on a checkpoint: arrays of 4 n (ax ay az pot).
void c_gravity(const char* chk, double theta, double eps, double* tree_out, double* direct_out) {
    State s = load_checkpoint(chk);
    Particles& p = s.p;
    const long n = p.n();
    Tree t; t.build(p); t.gravity(p, theta, eps, units::G);
    for (long i = 0; i < n; i++) {
        double a[4] = {0, 0, 0, 0};
#pragma omp simd reduction(+ : a[:4])
        for (long j = 0; j < n; j++) {
            const double x = p.x[j] - p.x[i], y = p.y[j] - p.y[i], z = p.z[j] - p.z[i];
            const double iv = 1 / std::sqrt(x * x + y * y + z * z + eps * eps), g = units::G * p.m[j] * iv, g3 = g * iv * iv;
            a[0] += g3 * x; a[1] += g3 * y; a[2] += g3 * z; a[3] -= g;
        }
        a[3] += units::G * p.m[i] / eps;   // no self term
        const double b[4] = {p.ax[i], p.ay[i], p.az[i], p.pot[i]};
        for (int k = 0; k < 4; k++) { tree_out[4 * i + k] = b[k]; direct_out[4 * i + k] = a[k]; }
    }
}
// State of a checkpoint with SPH density and pressure: x y z vx vy vz u m h rho P mat, 12 values per particle.
void c_state(const char* chk, double* out) {
    State s = load_checkpoint(chk);
    Particles& p = s.p;
    Tree t; t.build(p); sph_density(p, t, SphParams{});
    for (size_t i = 0; i < p.n(); i++) {
        const double v[12] = {p.x[i], p.y[i], p.z[i], p.vx[i], p.vy[i], p.vz[i], p.u[i], p.m[i], p.h[i], p.rho[i], p.P[i], double(p.mat[i])};
        std::memcpy(out + 12 * i, v, sizeof v);
    }
}
}
