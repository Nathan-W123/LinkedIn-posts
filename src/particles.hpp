// Structure-of-arrays particle store. Everything is reordered along the Morton curve each step.
#pragma once
#include <cstdint>
#include <vector>

struct Particles {
    std::vector<double> x, y, z, vx, vy, vz, u;          // state
    std::vector<double> m, h, rho, omega, P, c, bals;    // derived (mass is constant)
    std::vector<double> ax, ay, az, du, pot, sig, div;        // rates, potential, signal speed, velocity divergence
    std::vector<uint8_t> mat, body;                      // material; 0 = proto-Earth, 1 = impactor
    std::vector<uint32_t> id;
    size_t n() const { return x.size(); }
    template <class F> void each_double(F f) {
        for (auto* p : {&x, &y, &z, &vx, &vy, &vz, &u, &m, &h, &rho, &omega, &P, &c, &bals,
                        &ax, &ay, &az, &du, &pot, &sig, &div}) f(*p);
    }
    void resize(size_t n) {
        each_double([n](std::vector<double>& p) { p.resize(n, 0.0); });
        mat.resize(n); body.resize(n); id.resize(n);
    }
    void reorder(const std::vector<uint32_t>& ord);
};
