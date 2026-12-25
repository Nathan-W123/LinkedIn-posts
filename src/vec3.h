// Minimal 3-vector helpers.
#pragma once
#include <array>
#include <cmath>

namespace a13 {

struct Vec3 {
    double x = 0, y = 0, z = 0;
};
inline Vec3 operator+(Vec3 a, Vec3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
inline Vec3 operator-(Vec3 a, Vec3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
inline Vec3 operator*(double s, Vec3 a) { return {s * a.x, s * a.y, s * a.z}; }
inline double dot(Vec3 a, Vec3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline Vec3 cross(Vec3 a, Vec3 b) {
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
inline double norm(Vec3 a) { return std::sqrt(dot(a, a)); }
inline Vec3 unit(Vec3 a) { return (1.0 / norm(a)) * a; }

// State vector: position (km) then velocity (km/s).
using State = std::array<double, 6>;
inline Vec3 pos(const State& y) { return {y[0], y[1], y[2]}; }
inline Vec3 vel(const State& y) { return {y[3], y[4], y[5]}; }
inline State make_state(Vec3 r, Vec3 v) { return {r.x, r.y, r.z, v.x, v.y, v.z}; }

}  // namespace a13
