// moonsim: command line. Settings are key=value pairs; run without arguments for the list.
#include <cmath>
#include <cstdio>
#include <fstream>
#include <map>
#include <random>
#include <stdexcept>
#include "eos.hpp"
#include "kernel.hpp"
#include "planet.hpp"
#include "simulate.hpp"
#include "units.hpp"

using Args = std::map<std::string, std::string>;
static double num(const Args& a, const std::string& k, double def) { auto i = a.find(k); return i == a.end() ? def : std::stod(i->second); }
static std::string str(const Args& a, const std::string& k) {
    auto i = a.find(k);
    if (i == a.end()) throw std::runtime_error("missing " + k + "=");
    return i->second;
}

static RunParams run_params(const Args& a) {
    RunParams r;
    r.out = str(a, "out");
    r.t_end = num(a, "hours", 1) * units::HOUR;
    r.theta = num(a, "theta", r.theta); r.eps = num(a, "eps_km", 50) * 1e-3; r.gravity = num(a, "gravity", 1) != 0;
    r.cfl = num(a, "cfl", r.cfl);
    r.damp = num(a, "damp", 0); r.t_damp = num(a, "damp_hours", 0) * units::HOUR;
    r.snap_dt = num(a, "snap_s", 0) * 1e-3; r.snap_dt2 = num(a, "snap2_s", 0) * 1e-3;
    r.t_snap2 = num(a, "snap2_after_hours", 1e9) * units::HOUR;
    r.wall = num(a, "wall", 1e30); r.log_every = (int)num(a, "log_every", 10);
    r.sph.alpha = num(a, "alpha", 1.5); r.sph.beta = num(a, "beta", 2 * r.sph.alpha);
    r.sph.balsara = num(a, "balsara", 1) != 0; r.sph.hmax = num(a, "hmax_km", 3000) * 1e-3;
    return r;
}

static void cmd_planet(const Args& a) {
    const Profile pr = solve_profile(num(a, "mass", 1) * units::M_EARTH, num(a, "core", 0.3), num(a, "tsurf", 2000));
    printf("hydrostatic solution: R = %.1f km, core %.1f km, centre %.1f GPa\n", pr.R * 1e3, pr.Rcore * 1e3, pr.P[0] * 1e3);
    if (a.count("profile")) write_profile(a.at("profile"), pr);
    State s;
    s.p = place_particles(pr, num(a, "mpart", 1e-5) * units::M_EARTH, (uint8_t)num(a, "body", 0), (unsigned)num(a, "seed", 1));
    save_checkpoint(str(a, "out"), s);
    printf("placed %zu particles\n", s.p.n());
}

// Joins two settled planets on a parabolic approach (escape speed at contact) at a set impact angle.
static void cmd_impact(const Args& a) {
    State T = load_checkpoint(str(a, "target")), I = load_checkpoint(str(a, "impactor"));
    const double Rt = str(a, "rt_km").empty() ? 0 : num(a, "rt_km", 0) * 1e-3, Ri = num(a, "ri_km", 0) * 1e-3;
    const double ang = num(a, "angle", 46) * M_PI / 180, vfac = num(a, "vfac", 1), before = num(a, "before_hours", 1) * units::HOUR;
    auto centre = [](Particles& p) {
        double M = 0, c[6] = {0};
        for (size_t i = 0; i < p.n(); i++) {
            const double v[6] = {p.x[i], p.y[i], p.z[i], p.vx[i], p.vy[i], p.vz[i]};
            for (int k = 0; k < 6; k++) c[k] += p.m[i] * v[k];
            M += p.m[i];
        }
        for (size_t i = 0; i < p.n(); i++) {
            p.x[i] -= c[0] / M; p.y[i] -= c[1] / M; p.z[i] -= c[2] / M; p.vx[i] -= c[3] / M; p.vy[i] -= c[4] / M; p.vz[i] -= c[5] / M;
        }
        return M;
    };
    const double Mt = centre(T.p), Mi = centre(I.p), M = Mt + Mi, mu = units::G * M, d = Rt + Ri;
    const double vesc = std::sqrt(2 * mu / d), v = vfac * vesc;
    // At contact the impactor sits at +x from the target and moves inward at `ang` from the line of centres.
    double x = d, y = 0, vx = v * std::cos(ang), vy = -v * std::sin(ang);   // reversed velocity: march back in time
    const double dt = 1e-4;
    for (double t = 0; t < before; t += dt) {
        auto acc = [&](double X, double Y) { const double r3 = std::pow(X * X + Y * Y, 1.5); return std::pair(-mu * X / r3, -mu * Y / r3); };
        auto [ax, ay] = acc(x, y); vx += dt / 2 * ax; vy += dt / 2 * ay; x += dt * vx; y += dt * vy;
        auto [bx, by] = acc(x, y); vx += dt / 2 * bx; vy += dt / 2 * by;
    }
    vx = -vx; vy = -vy;
    printf("contact %.0f km, escape speed %.3f km/s, start separation %.0f km, L = %.4f\n", d * 1e3, vesc, std::hypot(x, y) * 1e3,
           Mt * Mi / M * (x * vy - y * vx));
    State s; const size_t nt = T.p.n(), N = nt + I.p.n(); s.p.resize(N);
    for (int b = 0; b < 2; b++) {
        const Particles& q = b ? I.p : T.p; const double f = b ? Mt / M : -Mi / M; const size_t o = b ? nt : 0;
        for (size_t i = 0; i < q.n(); i++) {
            const size_t k = o + i;
            s.p.x[k] = q.x[i] + f * x; s.p.y[k] = q.y[i] + f * y; s.p.z[k] = q.z[i];
            s.p.vx[k] = q.vx[i] + f * vx; s.p.vy[k] = q.vy[i] + f * vy; s.p.vz[k] = q.vz[i];
            s.p.u[k] = q.u[i]; s.p.m[k] = q.m[i]; s.p.h[k] = q.h[i];
            s.p.mat[k] = q.mat[i]; s.p.body[k] = b; s.p.id[k] = o + q.id[i];
        }
    }
    save_checkpoint(str(a, "out"), s);
}

// Test problems. Units are arbitrary for the blast wave (gravity off).
static void cmd_block(const Args& a) {
    const std::string kind = str(a, "kind");
    const int n = (int)num(a, "n", 50);
    State s;
    std::mt19937_64 rng(7); std::uniform_real_distribution<double> J(-0.02, 0.02);
    auto lattice = [&](int nx, int ny, int nz, double d, double x0, double vx, double u, double m, uint8_t mat, uint8_t body) {
        const size_t o = s.p.n(); s.p.resize(o + size_t(nx) * ny * nz); size_t k = o;
        for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) for (int l = 0; l < nz; l++, k++) {
            s.p.x[k] = x0 + (i + 0.5 + J(rng)) * d; s.p.y[k] = (j + 0.5 - ny / 2.0 + J(rng)) * d; s.p.z[k] = (l + 0.5 - nz / 2.0 + J(rng)) * d;
            s.p.vx[k] = vx; s.p.u[k] = u; s.p.m[k] = m; s.p.h[k] = ETA_H * d; s.p.mat[k] = mat; s.p.body[k] = body; s.p.id[k] = k;
        }
    };
    if (kind == "sedov") {                    // unit energy released at the centre of a cold unit-density cube
        const double d = 1.0 / n; lattice(n, n, n, d, -0.5, 0, 1e-8, d * d * d, GAS, 0);
        double w = 0; const double rs = 2 * d; std::vector<double> f(s.p.n());
        for (size_t i = 0; i < f.size(); i++) { const double r2 = s.p.x[i] * s.p.x[i] + s.p.y[i] * s.p.y[i] + s.p.z[i] * s.p.z[i]; f[i] = std::exp(-r2 / (rs * rs)); w += f[i]; }
        for (size_t i = 0; i < f.size(); i++) s.p.u[i] += f[i] / w / s.p.m[i];
    } else if (kind == "slabs") {             // two rock blocks meet face to face: a flat shock with a known answer
        const double L = num(a, "length_km", 1000) * 1e-3, d = L / n, v = num(a, "speed", 8) / 2, rho = TILL[ROCK].rho0;
        lattice(n, n, n, d, -L, v, 0.01, rho * d * d * d, ROCK, 0); lattice(n, n, n, d, 0, -v, 0.01, rho * d * d * d, ROCK, 1);
    } else throw std::runtime_error("kind= must be sedov or slabs");
    save_checkpoint(str(a, "out"), s);
    printf("%s: %zu particles\n", kind.c_str(), s.p.n());
}

int main(int argc, char** argv) try {
    Args a;
    for (int i = 2; i < argc; i++) {
        const std::string s = argv[i]; const size_t e = s.find('=');
        if (e == std::string::npos) throw std::runtime_error("expected key=value, got " + s);
        a[s.substr(0, e)] = s.substr(e + 1);
    }
    const std::string c = argc > 1 ? argv[1] : "";
    if (c == "planet") cmd_planet(a);
    else if (c == "impact") cmd_impact(a);
    else if (c == "block") cmd_block(a);
    else if (c == "run") {                    // exit code 0 = finished, 3 = paused at the wall limit
        const RunParams r = run_params(a);
        const std::string chk = r.out + "/state.chk";
        const bool resume = std::ifstream(chk).good();
        State s = load_checkpoint(resume ? chk : str(a, "in"));
        return simulate(s, r) ? 0 : 3;
    } else {
        printf("moonsim planet mass= core= tsurf= mpart= body= out= [profile=]   (masses in Earth masses)\n"
               "moonsim impact target= impactor= rt_km= ri_km= angle= vfac= before_hours= out=\n"
               "moonsim block  kind=sedov|slabs n= out=\n"
               "moonsim run    in= out= hours= [theta= eps_km= cfl= damp= damp_hours= snap_s= snap2_s= snap2_after_hours= wall= gravity= alpha= balsara=]\n");
        return c.empty() ? 0 : 1;
    }
} catch (const std::exception& e) { fprintf(stderr, "error: %s\n", e.what()); return 1; }
