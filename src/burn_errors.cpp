#include "burn_errors.h"

#include <cmath>

namespace a13 {

Vec3 apply_error(Vec3 dv, const BurnError& e) {
    if (norm(dv) == 0) return dv;
    const Vec3 u = unit(dv);
    // e1 = Y x u lies in the LVLH X-Z plane. For a burn along Y itself, start from X instead.
    const Vec3 y{0, 1, 0}, x{1, 0, 0};
    const Vec3 e1 = unit(cross(std::fabs(u.y) < 0.99 ? y : x, u));
    const Vec3 e2 = cross(u, e1);
    const double angle = std::hypot(e.angle1, e.angle2);
    Vec3 dir = u;
    if (angle > 0)
        dir = std::cos(angle) * u +
              (std::sin(angle) / angle) * (e.angle1 * e1 + e.angle2 * e2);
    return (norm(dv) * (1 + e.magnitude)) * dir;
}

std::vector<BurnError> draw_errors(uint64_t seed, int n, double sigma_magnitude,
                                   double sigma_angle) {
    std::mt19937_64 bits(seed);
    // Uniform on (0, 1], from the top 53 bits.
    const auto uniform = [&] { return (double(bits() >> 11) + 1.0) * 0x1.0p-53; };
    bool have_spare = false;
    double spare = 0;
    const auto gaussian = [&] {
        if (have_spare) {
            have_spare = false;
            return spare;
        }
        const double radius = std::sqrt(-2 * std::log(uniform()));
        const double phase = 2 * M_PI * uniform();
        spare = radius * std::sin(phase);
        have_spare = true;
        return radius * std::cos(phase);
    };
    std::vector<BurnError> out(static_cast<size_t>(n));
    for (BurnError& e : out) {
        e.magnitude = sigma_magnitude * gaussian();
        e.angle1 = sigma_angle * gaussian();
        e.angle2 = sigma_angle * gaussian();
    }
    return out;
}

}  // namespace a13
