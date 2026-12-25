// Random burn errors: how much, and which way, the real burn differs from the planned one.
#pragma once
#include <cstdint>
#include <random>
#include <vector>

#include "vec3.h"

namespace a13 {

struct BurnError {
    double magnitude = 0;  // fraction of |dv|
    double angle1 = 0;     // rad, tilt toward axis e1 (inside the LVLH X-Z plane for in-plane burns)
    double angle2 = 0;     // rad, tilt toward axis e2 (out of plane for in-plane burns)
};

// dv scaled by (1 + magnitude) and rotated by hypot(angle1, angle2). Components in LVLH.
Vec3 apply_error(Vec3 dv, const BurnError& e);

// n independent Gaussian errors. mt19937_64 with a hand-written Box-Muller transform, because
// std::normal_distribution gives different numbers in different standard libraries.
std::vector<BurnError> draw_errors(uint64_t seed, int n, double sigma_magnitude,
                                   double sigma_angle);

}  // namespace a13
