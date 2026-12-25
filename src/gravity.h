// Force model: point-mass Earth, Moon and Sun, in an Earth-centred ICRF-aligned frame.
#pragma once
#include "ephemeris.h"
#include "vec3.h"

namespace a13 {

struct ForceModel {
    const Ephemeris* eph = nullptr;
    bool moon = true;
    bool sun = true;
    bool earth_j2 = false;

    // Acceleration (km/s^2) of the spacecraft relative to Earth's centre.
    Vec3 acceleration(double t, Vec3 r) const;

    // dy/dt for y = (r, v).
    void operator()(double t, const State& y, State& dydt) const {
        const Vec3 a = acceleration(t, pos(y));
        dydt = {y[3], y[4], y[5], a.x, a.y, a.z};
    }
};

}  // namespace a13
