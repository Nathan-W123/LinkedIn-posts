#include "ephemeris.h"

#include <cmath>
#include <cstdlib>
#include <fstream>
#include <stdexcept>

namespace a13 {

Ephemeris Ephemeris::load_csv(const std::string& path) {
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot open ephemeris " + path);
    Ephemeris e;
    std::vector<double> times;
    std::string line;
    bool header_seen = false;
    for (size_t line_no = 1; std::getline(in, line); ++line_no) {
        const size_t first = line.find_first_not_of(" \t\r");
        if (first == std::string::npos || line[first] == '#') continue;
        double c[13];
        const char* p = line.c_str();
        int n = 0;
        for (; n < 13; ++n) {
            char* end;
            c[n] = std::strtod(p, &end);
            if (end == p || !std::isfinite(c[n])) break;
            p = end;
            while (*p == ' ' || *p == ',') ++p;
        }
        if (n == 0 && times.empty() && !header_seen) {  // column-name line
            header_seen = true;
            continue;
        }
        if (n != 13)
            throw std::runtime_error(path + ": bad row at line " + std::to_string(line_no));
        times.push_back(c[0]);
        e.rows_.push_back({{{c[1], c[2], c[3]}, {c[7], c[8], c[9]}},
                           {{c[4], c[5], c[6]}, {c[10], c[11], c[12]}}});
    }
    if (times.size() < 2) throw std::runtime_error(path + ": needs at least two rows");
    e.t0_ = times.front();
    e.h_ = (times.back() - times.front()) / double(times.size() - 1);
    if (!(e.h_ > 0)) throw std::runtime_error(path + ": times must increase");
    for (size_t i = 0; i < times.size(); ++i)
        if (std::fabs(times[i] - (e.t0_ + e.h_ * double(i))) > 1e-5)
            throw std::runtime_error(path + ": time step is not uniform");
    return e;
}

size_t Ephemeris::locate(double t, double& s) const {
    const double u = (t - t0_) / h_;
    double k = std::floor(u);
    const double k_max = double(rows_.size() - 2);
    k = k < 0 ? 0 : (k > k_max ? k_max : k);
    s = u - k;
    return size_t(k);
}

Vec3 Ephemeris::position(double t, int body) const {
    double s;
    const size_t k = locate(t, s);
    const Row &a = rows_[k], &b = rows_[k + 1];
    const double q = 1 - s;
    return (q * q * (1 + 2 * s)) * a.r[body] + (s * s * (3 - 2 * s)) * b.r[body] +
           (h_ * s * q * q) * a.v[body] - (h_ * s * s * q) * b.v[body];
}

// Velocity is the exact time derivative of the interpolated position, so events that use both
// are self-consistent.
State Ephemeris::state(double t, int body) const {
    double s;
    const size_t k = locate(t, s);
    const Row &a = rows_[k], &b = rows_[k + 1];
    const Vec3 v = (6 * s * (1 - s) / h_) * (b.r[body] - a.r[body]) +
                   ((1 - s) * (1 - 3 * s)) * a.v[body] + (s * (3 * s - 2)) * b.v[body];
    return make_state(position(t, body), v);
}

}  // namespace a13
