// lapopt: command-line front end. Prints one JSON object. See src/context.md for the options.
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <random>
#include "objective.hpp"
#include "optimizer.hpp"
using std::string;

struct Args {
    std::map<string, string> o; KV set;
    Args(int c, char** v) {
        for (int i = 1; i < c; ++i) {
            string k = v[i]; if (k.rfind("--", 0) || i + 1 >= c) throw std::runtime_error("expected --option value, got " + k);
            string x = v[++i];
            if (k == "--set") { auto e = x.find('='); if (e == string::npos) throw std::runtime_error("--set key=value"); set[x.substr(0, e)] = std::stod(x.substr(e + 1)); }
            else o[k.substr(2)] = x;
        }
    }
    string s(const string& k, const string& d) const { auto i = o.find(k); return i == o.end() ? d : i->second; }
    double d(const string& k, double q) const { auto i = o.find(k); return i == o.end() ? q : std::stod(i->second); }
};

static Vec read_column(const string& file) {
    std::ifstream f(file); if (!f) throw std::runtime_error("cannot open " + file);
    Vec r; double x; while (f >> x) r.push_back(x); return r;
}

// --mode profile: speed along a given path, one |kappa| per line, even spacing --ds. Prints v per node.
static int run_profile(const Args& a, const Car& car) {
    const Vec k = read_column(a.s("path", "")); const bool per = a.d("periodic", 0) != 0;
    Profile p(car, (int)k.size(), per);
    for (int i = 0; i < p.n; ++i) { p.k[i] = std::fabs(k[i]); p.ds[i] = a.d("ds", 1); }
    p.solve(a.d("v0", 0), a.d("v1", 1e3));
    std::printf("{\"lap_time\": %.12g, \"max_violation\": %.3g, \"v\": [", p.T, p.max_violation());
    for (int i = 0; i < p.n; ++i) std::printf("%s%.10g", i ? "," : "", p.v[i]);
    std::printf("]}\n"); return 0;
}

// Random smooth start: random control points on the coarsest level, 80 % of the free width.
static Vec start_line(const string& how, const Vec& bound) {
    Vec c(bound.size(), 0.0);
    if (how == "center") return c;
    if (how == "left") return bound;
    if (how == "right") { for (size_t i = 0; i < c.size(); ++i) c[i] = -bound[i]; return c; }
    if (how.rfind("random:", 0) == 0) {
        std::mt19937 r(std::stoul(how.substr(7)));
        for (size_t i = 0; i < c.size(); ++i) c[i] = .8 * bound[i] * (2.0 * r() / 4294967295.0 - 1);
        return c;
    }
    Vec f = read_column(how); if (f.size() != c.size()) throw std::runtime_error("start file has the wrong number of knots");
    return f;
}

int main(int argc, char** argv) try {
    const Args a(argc, argv);
    KV kv = read_flat_json(a.s("car", "data/car.json"));
    for (auto& [k, v] : a.set) { if (!kv.count(k)) throw std::runtime_error("unknown car key " + k); kv[k] = v; }
    const double ms = a.d("mu-scale", 1);
    for (auto k : {"mu_x_at_Fz1", "mu_x_at_Fz2", "mu_y_at_Fz1", "mu_y_at_Fz2"}) kv[k] *= ms;
    const Car car(kv);
    if (a.s("mode", "optimize") == "profile") return run_profile(a, car);

    const Track t = load_track(a.s("track", "data/processed/track.csv"), a.d("refine", 2), a.d("width-delta", 0));
    const string gs = a.s("goal", "time");
    const Goal goal = gs == "time" ? Goal::Time : gs == "length" ? Goal::Length : gs == "curvature" ? Goal::Curvature : throw std::runtime_error("goal?");
    const bool grade = a.d("grade", 0) != 0; const double smooth = goal == Goal::Time ? a.d("smooth", 0) : 0;
    const int levels = (int)a.d("levels", 4), K0 = std::max(4, int(std::lround(t.L / a.d("knot", 10) / (1 << (levels - 1)))));
    const int iters = (int)a.d("iters", 2000); const double ftol = a.d("ftol", 1e-8);

    std::vector<double> taus; { std::stringstream q(a.s("taus", "0")); string w; while (std::getline(q, w, ',')) taus.push_back(std::stod(w)); }
    if (goal != Goal::Time) taus = {0};

    // Offset and speed at the csv nodes of every accepted iterate.
    std::vector<float> rec; Vec hist; const int stride = std::max(1, t.n / t.n0);
    const bool save = a.o.count("out") > 0;
    const auto t0 = std::chrono::steady_clock::now();
    Vec c; int evals = 0; OptResult r{0, 0, 0}; double Tstart = 0;
    for (int l = 0; l < levels; ++l) {
        Objective J(car, t, K0 << l, goal, grade, smooth);
        if (l) c = refine_knots(c); else c = start_line(a.s("start", "center"), J.line.bound);
        J.line.project(c);
        auto keep = [&](const Vec& q, double) {                 // always the exact (tau = 0) lap time
            const double tau = J.prof.tau; J.prof.tau = 0; hist.push_back(J.lap_time(q));
            if (save) for (int i = 0; i < t.n0; ++i) { rec.push_back((float)J.line.off[i * stride]); rec.push_back((float)J.prof.v[i * stride]); }
            J.prof.tau = tau;
        };
        if (!l) { Tstart = J.lap_time(c); keep(c, 0); }
        for (double tau : taus) {                              // coarse levels only use the first (roundest) tau
            if (l + 1 < levels && tau != taus[0]) break;
            J.prof.tau = tau;
            r = minimize([&](const Vec& q, Vec& g) { return J(q, g); }, c, J.line.bound, iters, ftol, 2.0, a.d("ell", 15) / J.line.B.H, keep);
            if (a.d("verbose", 0)) std::fprintf(stderr, "K %d tau %g it %d T %.4f\n", J.line.B.K, tau, r.iters, hist.back());
        }
        evals += J.evals;
    }
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();

    Objective J(car, t, K0 << (levels - 1), goal, grade, smooth);
    // Directional check of the analytic gradient against central differences, coordinate by coordinate.
    double gerr = 0, gmax = 0; int bad = 0; J.prof.tau = a.d("check-tau", 0);
    if (a.d("gradcheck", 0)) {
        Vec g, dummy; const double e = a.d("eps", 1e-5); J(c, g);
        for (double q : g) gmax = std::max(gmax, std::fabs(q));
        for (size_t i = 0; i < c.size(); ++i) {
            Vec q = c; q[i] = c[i] + e; const double fp = J(q, dummy); q[i] = c[i] - e; const double fm = J(q, dummy);
            const double d = std::fabs((fp - fm) / (2 * e) - g[i]); gerr = std::max(gerr, d); bad += d > 1e-2 * gmax;
        }
    }
    J.prof.tau = 0; const double T = J.lap_time(c); J.prof.node_accel();
    double len = 0, umax = 0, room = 1e9; for (int i = 0; i < t.n; ++i) {
        len += J.prof.ds[i]; umax = std::max(umax, car.usage(J.prof.u[i], J.prof.k[i], J.prof.ax[i] - J.prof.ga[i]));
        room = std::min(room, t.hw[i] - car.half_car - car.margin - std::fabs(J.line.off[i])); }

    if (save) {
        const string dir = a.s("out", ".") + "/";
        std::ofstream f(dir + "iterations.bin", std::ios::binary);
        const int32_t hd[2] = {(int32_t)hist.size(), t.n0};
        f.write((const char*)hd, 8); f.write((const char*)rec.data(), rec.size() * 4);
        std::ofstream h(dir + "history.csv"); h.precision(10); h << "iteration,lap_time\n";
        for (size_t i = 0; i < hist.size(); ++i) h << i << ',' << hist[i] << '\n';
        FILE* o = std::fopen((dir + "lap.csv").c_str(), "w"); if (!o) throw std::runtime_error("cannot write to " + dir);
        std::fprintf(o, "s,x,y,z,offset,v,ax,ay,kappa,t,usage\n"); double tm = 0;
        for (int i = 0; i < t.n; ++i) {
            if (i % stride == 0) {
                const int q = i / stride; const double n = J.line.off[i], u = J.prof.u[i], k = J.line.kap[i];
                std::fprintf(o, "%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.8f,%.6f,%.8f\n", t.s0[q], t.x0[q] + n * t.nx0[q], t.y0[q] + n * t.ny0[q],
                             t.z0[q], n, J.prof.v[i], J.prof.ax[i], u * k, k, tm, car.usage(u, std::fabs(k), J.prof.ax[i] - J.prof.ga[i]));
            }
            tm += 2 * J.prof.ds[i] / (J.prof.v[i] + J.prof.v[J.prof.nx(i)]);
        }
        std::fclose(o);
    }
    if (a.o.count("save-knots")) { std::ofstream f(a.s("save-knots", "")); f.precision(17); for (double q : c) f << q << '\n'; }

    std::printf("{\"lap_time\": %.9f, \"start_lap_time\": %.9f, \"path_length_m\": %.4f, \"iterations\": %zu, \"evals\": %d, \"seconds\": %.3f, "
                "\"knots\": %d, \"knot_spacing_m\": %.3f, \"mesh_m\": %.4f, \"projected_gradient\": %.3g, \"max_usage\": %.9f, "
                "\"max_violation_mps2\": %.3g, \"max_switch_clamp_mps2\": %.3g, \"min_room_m\": %.6g, \"gradcheck_max_abs_err\": %.3g, "
                "\"gradcheck_grad_max\": %.3g, \"gradcheck_n_over_1pct\": %d}\n",
                T, Tstart, len, hist.size() - 1, evals, secs, J.line.B.K, J.line.B.H, t.h, r.pg, umax, J.prof.max_violation(), J.prof.max_clamp, room, gerr, gmax, bad);
    return 0;
} catch (const std::exception& e) { std::cerr << "lapopt: " << e.what() << '\n'; return 1; }
