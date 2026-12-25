// Moon and Sun positions from a uniform table: cubic Hermite interpolation, O(1) lookup.
#pragma once
#include <string>
#include <vector>

#include "vec3.h"

namespace a13 {

class Ephemeris {
public:
    // CSV: '#' comments, optional header, rows t,mx,my,mz,mvx,mvy,mvz,sx,sy,sz,svx,svy,svz
    // (geocentric ICRF; km, km/s, TDB seconds from range zero). Throws std::runtime_error.
    static Ephemeris load_csv(const std::string& path);

    double t_first() const { return t0_; }
    double t_last() const { return t0_ + h_ * double(rows_.size() - 1); }
    bool covers(double t) const { return t >= t_first() - 1e-6 && t <= t_last() + 1e-6; }

    Vec3 moon_pos(double t) const { return position(t, 0); }
    Vec3 sun_pos(double t) const { return position(t, 1); }
    State moon_state(double t) const { return state(t, 0); }
    State sun_state(double t) const { return state(t, 1); }

private:
    struct Row {
        Vec3 r[2], v[2];  // 0 = Moon, 1 = Sun
    };
    Vec3 position(double t, int body) const;
    State state(double t, int body) const;
    size_t locate(double t, double& s) const;

    double t0_ = 0, h_ = 0;
    std::vector<Row> rows_;
};

}  // namespace a13
