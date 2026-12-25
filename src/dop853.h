// Dormand-Prince 8(5,3) "DOP853" (Hairer, Norsett & Wanner, Solving ODEs I, Sec. II.5-II.6)
// with step-size control and 7th-order dense output. Works forward and backward in time.
//
// Error scale: one number for position (atol + rtol*|r|) and one for velocity
// (atol/1000 s + rtol*|v|), built from vector lengths rather than single components so that the
// step size does not depend on how the axes are oriented.
#pragma once

#include "gravity.h"

namespace a13 {

// Continuous solution over one accepted step.
struct DenseStep {
    double t_old = 0, h = 0;
    State y_old{};
    State f[7]{};
    State at(double t) const;
};

class Dop853 {
public:
    Dop853(const ForceModel& rhs, double t0, const State& y0, double t_end, double rtol,
           double atol);

    // Take one accepted step toward t_end. False if the step size underflows (or is NaN).
    bool step();
    // Dense output for the last accepted step (three extra force evaluations).
    DenseStep dense();

    bool done() const { return t_ == t_end_; }
    double t() const { return t_; }
    const State& y() const { return y_; }
    long n_steps() const { return n_steps_; }
    long n_rejected() const { return n_rejected_; }
    long n_rhs() const { return n_rhs_; }

    // One step of size h without error control (used by the order-of-convergence test).
    static State fixed_step(const ForceModel& rhs, double t, const State& y, double h);

private:
    void eval(double t, const State& y, State& f) {
        ++n_rhs_;
        rhs_(t, y, f);
    }
    double error_norm(const State& y_new) const;
    double initial_step();

    const ForceModel& rhs_;
    double t_, t_end_, rtol_, atol_, dir_, h_ = 0;
    State y_, f_;            // current state and its derivative
    double t_old_ = 0, h_last_ = 0;
    State y_old_{};
    State k_[16]{};          // stages; [12] = derivative at the new point, [13..15] dense only
    long n_steps_ = 0, n_rejected_ = 0, n_rhs_ = 0;
};

}  // namespace a13
