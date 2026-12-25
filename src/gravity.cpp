#include "gravity.h"

#include "constants.h"

namespace a13 {

// In an inertial (barycentric) frame the spacecraft feels
//     a_sc = -GM_E r/|r|^3 + sum_j GM_j (r_j - r)/|r_j - r|^3,        j = Moon, Sun.
// The origin used here is Earth, which itself falls toward the Moon and Sun with
//     a_E  = sum_j GM_j r_j/|r_j|^3.
// The equation of motion in Earth-centred, non-rotating axes is the difference a_sc - a_E.
static Vec3 third_body(double gm, Vec3 r_body, Vec3 r) {
    const Vec3 d = r_body - r;
    const double d2 = dot(d, d), b2 = dot(r_body, r_body);
    return (gm / (d2 * std::sqrt(d2))) * d - (gm / (b2 * std::sqrt(b2))) * r_body;
}

// Earth J2 with the pole along ICRF +Z (precession 1970-J2000, about 0.17 deg, is ignored).
static Vec3 j2_term(Vec3 r) {
    const double r2 = dot(r, r), rm = std::sqrt(r2);
    const double k = -1.5 * kEarthJ2 * kGmEarth * kEarthRadiusEq * kEarthRadiusEq / (r2 * r2 * rm);
    const double z2 = 5 * r.z * r.z / r2;
    return {k * r.x * (1 - z2), k * r.y * (1 - z2), k * r.z * (3 - z2)};
}

Vec3 ForceModel::acceleration(double t, Vec3 r) const {
    const double r2 = dot(r, r);
    Vec3 a = (-kGmEarth / (r2 * std::sqrt(r2))) * r;
    if (moon) a = a + third_body(kGmMoon, eph->moon_pos(t), r);
    if (sun) a = a + third_body(kGmSun, eph->sun_pos(t), r);
    if (earth_j2) a = a + j2_term(r);
    return a;
}

}  // namespace a13
