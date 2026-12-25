#include "coast.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace a13 {

namespace {
constexpr long kMaxSteps = 5'000'000;

// Walks the requested sample times along the path direction.
class Sampler {
public:
    Sampler(long n, const double* t, double* y, double dir) : n_(n), t_(t), y_(y), dir_(dir) {
        std::fill(y_, y_ + 6 * n_, std::numeric_limits<double>::quiet_NaN());
        reversed_ = n_ > 1 && dir_ * (t_[n_ - 1] - t_[0]) < 0;
    }
    bool monotone() const {
        for (long i = 0; i < n_; ++i) {
            if (!std::isfinite(t_[i])) return false;
            if (i > 0 && dir_ * (t_[index(i)] - t_[index(i - 1)]) < 0) return false;
        }
        return true;
    }
    void start(double t0, const State& y0) {
        while (next_ < n_ && dir_ * (time() - t0) < 0) ++next_;
        while (next_ < n_ && time() == t0) put(y0);
    }
    void fill(const DenseStep& step, double t_limit) {
        while (next_ < n_ && dir_ * (time() - t_limit) <= 0) put(step.at(time()));
    }

private:
    long index(long i) const { return reversed_ ? n_ - 1 - i : i; }
    double time() const { return t_[index(next_)]; }
    void put(const State& s) {
        std::copy(s.begin(), s.end(), y_ + 6 * index(next_));
        ++next_;
    }
    long n_;
    const double* t_;
    double* y_;
    double dir_;
    bool reversed_ = false;
    long next_ = 0;
};
}  // namespace

CoastResult coast(const ForceModel& model, double t0, const State& y0, double t_end, double rtol,
                  double atol, bool stop_at_entry, long n_samples, const double* sample_t,
                  double* sample_y) {
    CoastResult out;
    out.t = t0;
    out.y = y0;
    const double dir = t_end >= t0 ? 1 : -1;
    Sampler sampler(n_samples, sample_t, sample_y, dir);

    bool finite = std::isfinite(t0) && std::isfinite(t_end);
    for (double c : y0) finite = finite && std::isfinite(c);
    if (!finite || !(rtol > 0) || !(atol >= 0) || !sampler.monotone()) return out;
    if (!model.eph->covers(t0) || !model.eph->covers(t_end)) {
        out.status = CoastStatus::OutsideEphemeris;
        return out;
    }

    Dop853 solver(model, t0, y0, t_end, rtol, atol);
    EventFinder finder(model, t0, y0, dir, stop_at_entry);
    sampler.start(t0, y0);
    out.status = CoastStatus::ReachedEnd;
    while (!solver.done()) {
        if (solver.n_steps() >= kMaxSteps || !solver.step()) {
            out.status = CoastStatus::StepFailure;
            break;
        }
        const DenseStep dense = solver.dense();
        const bool stop = finder.scan(dense);
        out.t = stop ? finder.stop_time() : solver.t();
        out.y = stop ? dense.at(out.t) : solver.y();
        sampler.fill(dense, out.t);
        if (stop) {
            out.status = CoastStatus::StoppedAtEntry;
            break;
        }
    }
    out.events = finder.finish(out.t, out.y);
    if (out.events.moon_impact) out.status = CoastStatus::HitMoon;
    out.n_steps = solver.n_steps();
    out.n_rejected = solver.n_rejected();
    out.n_rhs = solver.n_rhs();
    return out;
}

}  // namespace a13
