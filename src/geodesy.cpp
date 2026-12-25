#include "geodesy.h"

#include <algorithm>

#include "constants.h"

namespace a13 {

// Bowring's method, iterated. Converges to rounding level outside the ellipsoid and stays finite
// for the deep "vacuum" perigees of paths that pass through the Earth.
Geodetic geodetic(Vec3 r) {
    constexpr double a = kEarthRadiusEq, f = kEarthFlattening;
    constexpr double b = a * (1 - f), e2 = f * (2 - f), ep2 = e2 / (1 - e2);
    const double p = std::hypot(r.x, r.y);
    double beta = std::atan2(r.z, (1 - f) * p);
    double sp = 0, cp = 1;
    for (int i = 0; i < 4; ++i) {
        const double sb = std::sin(beta), cb = std::cos(beta);
        const double num = r.z + ep2 * b * sb * sb * sb;
        const double den = p - e2 * a * cb * cb * cb;
        const double n = std::hypot(num, den);
        sp = num / n;
        cp = den / n;
        beta = std::atan2((1 - f) * sp, cp);
    }
    const double cx = p > 0 ? r.x / p : 1, cy = p > 0 ? r.y / p : 0;
    return {p * cp + r.z * sp - a * std::sqrt(1 - e2 * sp * sp), {cp * cx, cp * cy, sp}};
}

double flight_path_angle_deg(const State& y) {
    const Vec3 r = pos(y), v = vel(y);
    const double s = dot(r, v) / (norm(r) * norm(v));
    return std::asin(std::clamp(s, -1.0, 1.0)) * (180 / M_PI);
}

}  // namespace a13
