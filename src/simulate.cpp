#include "simulate.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include "units.hpp"

static constexpr double U_FLOOR = 1e-9;

static double now() {
    using namespace std::chrono;
    return duration<double>(steady_clock::now().time_since_epoch()).count();
}

static double phase[5];   // seconds in tree build, gravity, density, forces; number of calls

static void rates(Particles& p, const RunParams& rp) {
    static Tree tree;
    const double T0 = now();
    tree.build(p);
    const double T1 = now();
    std::fill(p.ax.begin(), p.ax.end(), 0); std::fill(p.ay.begin(), p.ay.end(), 0);
    std::fill(p.az.begin(), p.az.end(), 0); std::fill(p.pot.begin(), p.pot.end(), 0);
    if (rp.gravity) tree.gravity(p, rp.theta, rp.eps, units::G);
    const double T2 = now();
    sph_density(p, tree, rp.sph);
    const double T3 = now();
    sph_forces(p, tree, rp.sph);
    const double T4 = now();
    phase[0] += T1 - T0; phase[1] += T2 - T1; phase[2] += T3 - T2; phase[3] += T4 - T3; phase[4] += 1;
}

static double step_size(const Particles& p, double cfl) {
    double dt = 1e30;
    const size_t N = p.n();
#pragma omp parallel for reduction(min : dt)
    for (size_t i = 0; i < N; i++) {
        const double a = std::sqrt(p.ax[i] * p.ax[i] + p.ay[i] * p.ay[i] + p.az[i] * p.az[i]);
        dt = std::min({dt, cfl * p.h[i] / p.sig[i], 0.25 * std::sqrt(p.h[i] / (a + 1e-30))});
    }
    return dt;
}

static void log_line(FILE* f, const State& s, double dt) {
    const Particles& p = s.p;
    double K = 0, U = 0, W = 0, L[3] = {0}, M[3] = {0};
#pragma omp parallel for reduction(+ : K, U, W, L[:3], M[:3])
    for (size_t i = 0; i < p.n(); i++) {
        const double m = p.m[i];
        K += 0.5 * m * (p.vx[i] * p.vx[i] + p.vy[i] * p.vy[i] + p.vz[i] * p.vz[i]);
        U += m * p.u[i]; W += 0.5 * m * p.pot[i];
        L[0] += m * (p.y[i] * p.vz[i] - p.z[i] * p.vy[i]);
        L[1] += m * (p.z[i] * p.vx[i] - p.x[i] * p.vz[i]);
        L[2] += m * (p.x[i] * p.vy[i] - p.y[i] * p.vx[i]);
        M[0] += m * p.vx[i]; M[1] += m * p.vy[i]; M[2] += m * p.vz[i];
    }
    fprintf(f, "%llu,%.8g,%.5g,%.10g,%.10g,%.10g,%.10g,%.9g,%.9g,%.9g,%.4g,%.4g,%.4g\n", (unsigned long long)s.step, s.t, dt,
            K, U, W, K + U + W, L[0], L[1], L[2], M[0], M[1], M[2]);
    fflush(f);
}

bool simulate(State& s, const RunParams& rp) {
    namespace fs = std::filesystem;
    Particles& p = s.p;
    const size_t N = p.n();
    const double t0 = now();
    fs::create_directories(rp.out);
    const std::string lp = rp.out + "/log.csv";
    const bool fresh = s.step == 0 || !fs::exists(lp);
    FILE* log = fopen(lp.c_str(), fresh ? "w" : "a");
    if (fresh) fprintf(log, "step,t,dt,E_kin,E_int,E_pot,E_tot,Lx,Ly,Lz,px,py,pz\n");
    auto snap_name = [&](double t) { char b[64]; snprintf(b, 64, "/snap_%08ld.bin", std::lround(t * 1000)); return rp.out + b; };
    auto next_snap = [&](double t) {
        const double d = t >= rp.t_snap2 - 1e-9 && rp.snap_dt2 > 0 ? rp.snap_dt2 : rp.snap_dt;
        return d > 0 ? d * (std::floor(t / d + 1e-6) + 1) : 1e30;
    };

    rates(p, rp);
    if (s.step == 0) { log_line(log, s, 0); if (rp.snap_dt > 0) save_snapshot(snap_name(s.t), s); }
    std::vector<double> &vx = p.vx, &vy = p.vy, &vz = p.vz;
    const uint64_t step0 = s.step;
    bool done = false;
    while (!(done = s.t >= rp.t_end - 1e-9) && now() - t0 < rp.wall) {
        double dt = step_size(p, rp.cfl);
        const double ts = std::min(next_snap(s.t), rp.t_end), left = ts - s.t;
        const bool snap = dt >= left;
        if (snap) dt = left; else if (dt > 0.5 * left) dt = 0.5 * left;

        // Kick half, drift, then predict v and u at the new time for the viscous forces.
        const double hd = 0.5 * dt;
#pragma omp parallel for
        for (size_t i = 0; i < N; i++) {
            vx[i] += hd * p.ax[i]; vy[i] += hd * p.ay[i]; vz[i] += hd * p.az[i];
            p.u[i] = std::max(p.u[i] + hd * p.du[i], U_FLOOR);
            p.x[i] += dt * vx[i]; p.y[i] += dt * vy[i]; p.z[i] += dt * vz[i];
            p.h[i] *= std::exp(std::clamp(p.div[i] * dt / 3, -0.1, 0.1));     // first guess for the new h
        }
        // Remember the half-step values by id, because rates() reorders the particles.
        static std::vector<double> hv[4];
        for (auto& v : hv) v.resize(N);
#pragma omp parallel for
        for (size_t i = 0; i < N; i++) {
            const uint32_t k = p.id[i];
            hv[0][k] = vx[i]; hv[1][k] = vy[i]; hv[2][k] = vz[i]; hv[3][k] = p.u[i];
            vx[i] += hd * p.ax[i]; vy[i] += hd * p.ay[i]; vz[i] += hd * p.az[i];
            p.u[i] = std::max(p.u[i] + hd * p.du[i], U_FLOOR);
        }
        rates(p, rp);
        const double f = s.t < rp.t_damp ? std::exp(-rp.damp * dt) : 1.0;
#pragma omp parallel for
        for (size_t i = 0; i < N; i++) {
            const uint32_t k = p.id[i];
            vx[i] = f * (hv[0][k] + hd * p.ax[i]); vy[i] = f * (hv[1][k] + hd * p.ay[i]); vz[i] = f * (hv[2][k] + hd * p.az[i]);
            p.u[i] = std::max(hv[3][k] + hd * p.du[i], U_FLOOR);
        }
        s.t = snap ? ts : s.t + dt;
        s.step++;
        if (s.step % rp.log_every == 0 || s.t >= rp.t_end) log_line(log, s, dt);
        if (snap && rp.snap_dt > 0) save_snapshot(snap_name(s.t), s);
    }
    fclose(log);
    save_checkpoint(rp.out + "/state.chk", s);
    const double el = now() - t0;
    printf("%s t = %.3f h, step %llu, %.3f s per step\n", done ? "finished:" : "paused:  ", s.t / units::HOUR,
           (unsigned long long)s.step, el / std::max<uint64_t>(1, s.step - step0));
    printf("per step: tree %.3f, gravity %.3f, density %.3f, forces %.3f s\n", phase[0] / phase[4], phase[1] / phase[4], phase[2] / phase[4], phase[3] / phase[4]);
    return done;
}
