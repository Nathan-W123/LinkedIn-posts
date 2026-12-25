// apollo13_dispersion CONFIG
// Monte Carlo of one burn near the Moon: run 0 is the planned burn, runs 1..n_runs have random
// burn errors. Each run coasts home in vacuum and is sorted by its entry angle.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <limits>
#include <stdexcept>
#include <thread>

#include "burn_errors.h"
#include "coast.h"
#include "config.h"
#include "constants.h"
#include "geodesy.h"
#include "lvlh.h"

using namespace a13;

namespace {

constexpr double kDeg = M_PI / 180;
constexpr double kNan = std::numeric_limits<double>::quiet_NaN();
constexpr int kThreads = 2;

struct Setup {
    Ephemeris eph;
    ForceModel model;
    double t0, t_end, rtol, atol, shallow, steep;
    State before_burn;
    Vec3 dv;
    std::vector<double> sample_t;
};

struct Run {
    BurnError error;
    Vec3 dv_error;  // km/s, LVLH
    const char* cls = "miss";
    CoastStatus status{};
    double perigee_alt = kNan, perigee_t = kNan;
    double entry_t = kNan, entry_fpa = kNan, entry_speed = kNan;
};

// One coast in vacuum, straight through the atmosphere to t_end: it gives the entry point and
// the vacuum perigee together.
void fly(const Setup& s, Run& run, float* track) {
    const Lvlh axes = lvlh_axes(s.before_burn, s.eph.moon_state(s.t0));
    const Vec3 dv = apply_error(s.dv, run.error);
    run.dv_error = dv - s.dv;
    const State y0 = make_state(pos(s.before_burn), vel(s.before_burn) + axes.to_inertial(dv));

    const size_t n = s.sample_t.size();
    std::vector<double> path(6 * n);
    const CoastResult res = coast(s.model, s.t0, y0, s.t_end, s.rtol, s.atol, false, long(n),
                                  s.sample_t.data(), path.data());
    run.status = res.status;
    const EventLog& e = res.events;
    if (e.return_perigee >= 0) {
        const Perigee& p = e.perigees[size_t(e.return_perigee)];
        run.perigee_alt = p.altitude;
        run.perigee_t = p.t;
    }
    // A crossing on some later pass, after the first return perigee, does not count.
    double t_cut = std::numeric_limits<double>::infinity();
    if (e.entry && !(e.entry_t > run.perigee_t)) {
        run.entry_t = e.entry_t;
        run.entry_fpa = flight_path_angle_deg(e.entry_y);
        run.entry_speed = norm(vel(e.entry_y));
        run.cls = run.entry_fpa < s.steep ? "steep" : run.entry_fpa > s.shallow ? "shallow" : "safe";
        if (std::strcmp(run.cls, "shallow") != 0) t_cut = e.entry_t;
    }
    for (size_t i = 0; i < n; ++i)
        for (size_t c = 0; c < 3; ++c)
            track[3 * i + c] = s.sample_t[i] <= t_cut ? float(path[6 * i + c]) : float(kNan);
}

std::FILE* open_output(const std::string& path, const char* mode) {
    const std::filesystem::path parent = std::filesystem::path(path).parent_path();
    if (!parent.empty()) std::filesystem::create_directories(parent);
    std::FILE* f = std::fopen(path.c_str(), mode);
    if (!f) throw std::runtime_error("cannot write " + path);
    return f;
}

void close_output(std::FILE* f, const std::string& path) {
    const bool bad = std::ferror(f) != 0;
    if (std::fclose(f) != 0 || bad) throw std::runtime_error("write failed: " + path);
}

void write_summary(const std::string& path, const std::vector<Run>& runs) {
    std::FILE* f = open_output(path, "w");
    std::fprintf(f, "run,class,err_mag_frac,err_dir1_deg,err_dir2_deg,dvx_err,dvy_err,dvz_err,"
                    "perigee_alt_km,perigee_time_s,entry_time_s,entry_fpa_deg,entry_speed_kms\n");
    for (size_t i = 0; i < runs.size(); ++i) {
        const Run& r = runs[i];
        std::fprintf(f, "%zu,%s", i, r.cls);
        for (double v : {r.error.magnitude, r.error.angle1 / kDeg, r.error.angle2 / kDeg,
                         1e3 * r.dv_error.x, 1e3 * r.dv_error.y, 1e3 * r.dv_error.z,
                         r.perigee_alt, r.perigee_t, r.entry_t, r.entry_fpa, r.entry_speed}) {
            if (std::isnan(v)) std::fputs(",nan", f);
            else std::fprintf(f, ",%.10g", v);
        }
        std::fputc('\n', f);
    }
    close_output(f, path);
}

void write_tracks(const std::string& path, const std::vector<float>& tracks, size_t n_runs,
                  size_t n_samples, double start, double step) {
    static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__, "tracks are little-endian");
    std::FILE* f = open_output(path, "wb");
    std::fwrite(tracks.data(), sizeof(float), tracks.size(), f);
    close_output(f, path);
    const std::string side = path + ".json";
    f = open_output(side, "w");
    std::fprintf(f, "{\"t0\": %.17g, \"step\": %.17g, \"shape\": [%zu, %zu, 3], "
                    "\"dtype\": \"<f4\", \"units\": \"km\", \"frame\": \"geocentric ICRF\"}\n",
                 start, step, n_runs, n_samples);
    close_output(f, side);
}

int run_all(const char* config_path) {
    const Config cfg(config_path);
    cfg.allow_only({"ephemeris", "t0", "state", "t_burn", "dv_lvlh", "n_runs", "sigma_mag",
                    "sigma_dir_deg", "seed", "rtol", "atol", "earth_j2", "t_end",
                    "corridor_shallow_deg", "corridor_steep_deg", "sample_start", "sample_step",
                    "out_summary", "out_tracks"});
    Setup s;
    s.eph = Ephemeris::load_csv(cfg.text("ephemeris"));
    s.model = {&s.eph, true, true, cfg.number("earth_j2", 0) != 0};
    s.t0 = cfg.number("t0");
    if (cfg.number("t_burn", s.t0) != s.t0) throw std::runtime_error("t_burn must equal t0");
    s.t_end = cfg.number("t_end");
    if (!(s.t_end > s.t0)) throw std::runtime_error("t_end must be after t0");
    s.rtol = cfg.number("rtol");
    s.atol = cfg.number("atol", 1e-9);
    s.shallow = cfg.number("corridor_shallow_deg");
    s.steep = cfg.number("corridor_steep_deg");
    if (!(s.steep < s.shallow && s.shallow <= 0))
        throw std::runtime_error("need corridor_steep_deg < corridor_shallow_deg <= 0");
    const auto y = cfg.numbers("state", 6);
    std::copy(y.begin(), y.end(), s.before_burn.begin());
    const auto dv = cfg.numbers("dv_lvlh", 3);
    s.dv = {dv[0], dv[1], dv[2]};
    const double start = cfg.number("sample_start"), step = cfg.number("sample_step");
    if (!(step > 0) || start > s.t_end) throw std::runtime_error("bad sample_start/sample_step");
    for (long i = 0, n = long(std::floor((s.t_end - start) / step + 1e-9)) + 1; i < n; ++i)
        s.sample_t.push_back(start + step * double(i));
    const double n_runs = cfg.number("n_runs"), seed = cfg.number("seed");
    if (!(n_runs >= 0 && n_runs <= 1e7 && n_runs == std::floor(n_runs)))
        throw std::runtime_error("n_runs must be a whole number from 0 to 1e7");
    if (!(seed >= 0 && seed <= 9e15 && seed == std::floor(seed)))
        throw std::runtime_error("seed must be a whole number from 0 to 9e15");

    // All errors are drawn first, in order, so the result does not depend on the threads.
    std::vector<Run> runs(1);
    for (const BurnError& e : draw_errors(uint64_t(seed), int(n_runs), cfg.number("sigma_mag"),
                                          cfg.number("sigma_dir_deg") * kDeg)) {
        Run r;
        r.error = e;
        runs.push_back(r);
    }
    const size_t stride = 3 * s.sample_t.size();
    std::vector<float> tracks(runs.size() * stride);
    std::atomic<size_t> next{0};
    const auto worker = [&] {
        for (size_t i; (i = next++) < runs.size();) fly(s, runs[i], &tracks[i * stride]);
    };
    std::vector<std::thread> pool;
    for (int k = 0; k < kThreads; ++k) pool.emplace_back(worker);
    for (std::thread& t : pool) t.join();

    size_t failed = 0, hit_moon = 0, no_perigee = 0;
    for (const Run& r : runs) {
        failed += int(r.status) < 0;
        hit_moon += r.status == CoastStatus::HitMoon;
        no_perigee += std::isnan(r.perigee_t);
    }
    if (failed) {
        std::fprintf(stderr, "error: %zu of %zu coasts failed (status %d for run 0); is the "
                             "ephemeris long enough?\n", failed, runs.size(), int(runs[0].status));
        return 1;
    }
    write_summary(cfg.text("out_summary"), runs);
    write_tracks(cfg.text("out_tracks"), tracks, runs.size(), s.sample_t.size(), start, step);

    for (const char* c : {"safe", "steep", "shallow", "miss"})
        std::printf("%-8s %ld\n", c, long(std::count_if(runs.begin() + 1, runs.end(),
                    [&](const Run& r) { return std::strcmp(r.cls, c) == 0; })));
    std::printf("run 0 (planned burn): %s, entry angle %.4f deg, vacuum perigee %.2f km\n",
                runs[0].cls, runs[0].entry_fpa, runs[0].perigee_alt);
    if (hit_moon) std::printf("warning: %zu runs hit the Moon (counted as miss)\n", hit_moon);
    if (no_perigee)
        std::printf("warning: %zu runs had no perigee before t_end\n", no_perigee);
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::fprintf(stderr, "usage: %s CONFIG\n", argv[0]);
        return 2;
    }
    try {
        return run_all(argv[1]);
    } catch (const std::exception& e) {
        std::fprintf(stderr, "error: %s\n", e.what());
        return 1;
    }
}
