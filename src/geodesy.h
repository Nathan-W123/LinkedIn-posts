// Height above the WGS84 ellipsoid, and flight-path angle.
// The ellipsoid's pole is taken as ICRF +Z. Earth's true pole in April 1970 is about 0.17 deg
// away (precession from 1970 to J2000), which moves the ellipsoid surface by less than 0.07 km.
#pragma once
#include "vec3.h"

namespace a13 {

struct Geodetic {
    double altitude;  // km above the ellipsoid
    Vec3 up;          // outward ellipsoid normal = gradient of altitude
};
Geodetic geodetic(Vec3 r);

// Inertial flight-path angle in degrees, against the geocentric local horizontal
// (the plane normal to r). Negative = descending.
double flight_path_angle_deg(const State& y);

}  // namespace a13
