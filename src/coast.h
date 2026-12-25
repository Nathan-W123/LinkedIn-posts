// One coast: integrate, watch for events, fill samples.
#pragma once
#include "events.h"

namespace a13 {

enum class CoastStatus {
    ReachedEnd = 0,
    StoppedAtEntry = 1,
    HitMoon = 2,
    BadInput = -1,         // non-finite input, tolerance <= 0, samples not monotone
    OutsideEphemeris = -2, // t0 or t_end not covered by the table
    StepFailure = -3,      // step size underflow or too many steps
};

struct CoastResult {
    CoastStatus status = CoastStatus::BadInput;
    double t = 0;  // where the path ends
    State y{};
    long n_steps = 0, n_rejected = 0, n_rhs = 0;
    EventLog events;
};

// sample_t may rise or fall (monotone), whatever the integration direction. sample_y holds
// 6 doubles per sample; samples outside the path flown are NaN.
CoastResult coast(const ForceModel& model, double t0, const State& y0, double t_end, double rtol,
                  double atol, bool stop_at_entry, long n_samples = 0,
                  const double* sample_t = nullptr, double* sample_y = nullptr);

}  // namespace a13
