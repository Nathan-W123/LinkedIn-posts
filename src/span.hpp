// Full main span: the section model applied on strips and projected onto bending and torsion mode shapes.
#pragma once
#include "section.hpp"
#include <string>
struct SpanConfig {
  double U = 18.8, t_end = 400, dt = 1.0 / 240, dt_out = 1.0 / 30;
  double twist0_deg = 0.5;      // starting twist at the quarter points
  int wave_n = 8; double wave0 = 0.46;  // starting vertical waves: half-wave count and amplitude [m]
  double stop_deg = 40;         // stop when peak twist passes this
  int strips = 240;
  bool structural_damping = true;
};
struct SpanResult { double t_final, peak_deg, energy_error; };
SpanResult run_span(const Params& p, const Derivatives& d, const SpanConfig& c, const std::string& csv);
