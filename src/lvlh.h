// Moon-relative local-vertical/local-horizontal axes, Apollo P30 convention.
#pragma once
#include "vec3.h"

namespace a13 {

// Unit axes in ICRF components:
//   Z = -r/|r|            toward the Moon's centre
//   Y = -(r x v)/|r x v|  opposite the orbital angular momentum
//   X = Y x Z             horizontal, roughly along the velocity
// with r, v the spacecraft state relative to the Moon.
struct Lvlh {
    Vec3 x, y, z;
    Vec3 to_inertial(Vec3 d) const { return d.x * x + d.y * y + d.z * z; }
};

inline Lvlh lvlh_axes(const State& craft, const State& moon) {
    const Vec3 r = pos(craft) - pos(moon), v = vel(craft) - vel(moon);
    Lvlh f;
    f.z = -1.0 * unit(r);
    f.y = -1.0 * unit(cross(r, v));
    f.x = cross(f.y, f.z);
    return f;
}

}  // namespace a13
