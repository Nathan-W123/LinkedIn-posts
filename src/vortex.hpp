// Pure vortex-resonance test: an ordinary damped torsional oscillator pushed at the vortex-shedding frequency.
// The push does NOT depend on the motion. That is the difference from flutter.
#pragma once
#include "params.hpp"
#include <string>
struct VortexResult { double f_shed, amp_deg, f_response, cm_for_35deg; };
// cm: moment coefficient of the oscillating vortex push, M = 1/2 rho U^2 B^2 cm sin(2 pi f_s t).
VortexResult run_vortex(const Params& p, double U, double cm, double t_end, const std::string& csv);
