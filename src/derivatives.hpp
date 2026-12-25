// Measured flutter derivatives of the Tacoma H-section, interpolated in reduced velocity.
// Convention (Scanlan & Tomko form, h and lift DOWN positive, alpha windward-edge-UP positive), K = B omega / U:
//   L = rho U^2 B   [ K H1 h'/U + K H2 B a'/U + K^2 H3 a + K^2 H4 h/B ]
//   M = rho U^2 B^2 [ K A1 h'/U + K A2 B a'/U + K^2 A3 a + K^2 A4 h/B ]
#pragma once
#include <string>
#include <vector>
struct Curve {                       // piecewise linear, clamped at the ends of the measured range
  std::vector<double> x, y;
  double at(double q) const;
};
struct Derivatives {
  Curve H1, H2, H3, H4, A1, A2, A3, A4;   // functions of ured = U/(omega b)
  // a2_source: "starossek2021" (default, 8 deg amplitude) or "tc" (Table 13)
  Derivatives(const std::string& dir, const std::string& a2_source);
};
