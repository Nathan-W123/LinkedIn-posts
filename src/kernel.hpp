// Wendland C2 kernel in 3D (Wendland 1995; Dehnen & Aly 2012), support radius 2h.
#pragma once
constexpr float WSIG = 0.41777897f;    // 21 / (16 pi)
constexpr double ETA_H = 1.4;          // h = ETA_H (m/rho)^(1/3)  -> about 92 neighbours

#pragma omp declare simd
inline float w_shape(float q) {        // W h^3
    const float s = 1.0f - 0.5f * q, s2 = s * s;
    return q < 2.0f ? WSIG * s2 * s2 * (2.0f * q + 1.0f) : 0.0f;
}
#pragma omp declare simd
inline float dw_over_q(float q) {      // (dW/dr) h^5 / r : finite at r = 0
    const float s = 1.0f - 0.5f * q;
    return q < 2.0f ? -5.0f * WSIG * s * s * s : 0.0f;
}
