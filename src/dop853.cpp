#include "dop853.h"

#include <algorithm>
#include <cmath>
#include <limits>

#include "dop853_coefficients.h"

namespace a13 {
namespace {

// y + h * sum_j coef[j] k[j], j < n
State combine(const State& y, double h, const double* coef, const State* k, int n) {
    State s{};
    for (int j = 0; j < n; ++j) {
        const double c = coef[j];
        if (c == 0) continue;
        for (int i = 0; i < 6; ++i) s[i] += c * k[j][i];
    }
    for (int i = 0; i < 6; ++i) s[i] = y[i] + h * s[i];
    return s;
}

double norm3(const double* a) { return std::sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]); }

// RMS size of a derivative-like vector against the position and velocity scales.
double scaled_rms(const State& a, double sr, double sv) {
    const double p = norm3(&a[0]) / sr, q = norm3(&a[3]) / sv;
    return std::sqrt((p * p + q * q) / 6);
}

constexpr double kVelocityAtolPerSecond = 1e-3;

}  // namespace

// Nested form of Hairer's CONTD8.
State DenseStep::at(double t) const {
    const double x = (t - t_old) / h;
    State y{};
    for (int i = rk::kInterpolatorPower - 1; i >= 0; --i) {
        const double m = (i % 2 == 0) ? x : 1 - x;
        for (int c = 0; c < 6; ++c) y[c] = (y[c] + f[i][c]) * m;
    }
    for (int c = 0; c < 6; ++c) y[c] += y_old[c];
    return y;
}

Dop853::Dop853(const ForceModel& rhs, double t0, const State& y0, double t_end, double rtol,
               double atol)
    : rhs_(rhs), t_(t0), t_end_(t_end), rtol_(rtol), atol_(atol), dir_(t_end >= t0 ? 1 : -1),
      y_(y0) {
    eval(t_, y_, f_);
    if (!done()) h_ = initial_step();
}

// Starting step (Hairer, Norsett & Wanner, Sec. II.4, algorithm HINIT).
double Dop853::initial_step() {
    const double sr = atol_ + rtol_ * norm3(&y_[0]);
    const double sv = kVelocityAtolPerSecond * atol_ + rtol_ * norm3(&y_[3]);
    const double d0 = scaled_rms(y_, sr, sv), d1 = scaled_rms(f_, sr, sv);
    const double span = std::fabs(t_end_ - t_);
    double h0 = (d0 < 1e-5 || d1 < 1e-5) ? 1e-6 : 0.01 * d0 / d1;
    h0 = std::min(h0, span);
    State y1, f1, df;
    for (int i = 0; i < 6; ++i) y1[i] = y_[i] + dir_ * h0 * f_[i];
    eval(t_ + dir_ * h0, y1, f1);
    for (int i = 0; i < 6; ++i) df[i] = f1[i] - f_[i];
    const double dm = std::max(d1, scaled_rms(df, sr, sv) / h0);
    const double h1 = dm <= 1e-15 ? std::max(1e-6, h0 * 1e-3) : std::pow(0.01 / dm, 1.0 / 8);
    return std::min({100 * h0, h1, span});
}

// Combined 5th/3rd-order estimate, as in DOP853. The caller multiplies by |h|.
double Dop853::error_norm(const State& y_new) const {
    const double sr = atol_ + rtol_ * std::max(norm3(&y_[0]), norm3(&y_new[0]));
    const double sv = kVelocityAtolPerSecond * atol_ +
                      rtol_ * std::max(norm3(&y_[3]), norm3(&y_new[3]));
    const State zero{};
    const double e5 = scaled_rms(combine(zero, 1, rk::E5, k_, 13), sr, sv);
    const double e3 = scaled_rms(combine(zero, 1, rk::E3, k_, 13), sr, sv);
    if (e5 == 0 && e3 == 0) return 0;
    return e5 * e5 / std::sqrt(e5 * e5 + 0.01 * e3 * e3);
}

bool Dop853::step() {
    constexpr double kSafety = 0.9, kMinFactor = 1.0 / 3, kMaxFactor = 6;
    bool rejected = false;
    while (true) {
        const double h_min = 16 * std::numeric_limits<double>::epsilon() * std::fabs(t_);
        const double left = std::fabs(t_end_ - t_);
        if (!(h_ > h_min) && !(left <= h_min)) return false;
        // Land exactly on t_end, and never leave a sliver for a last tiny step.
        const bool last = h_ * 1.01 >= left;
        const double t_new = last ? t_end_ : t_ + dir_ * h_;
        const double h = t_new - t_;

        k_[0] = f_;
        for (int s = 1; s < rk::kStages; ++s)
            eval(t_ + rk::C[s] * h, combine(y_, h, rk::A[s], k_, s), k_[s]);
        const State y_new = combine(y_, h, rk::B, k_, rk::kStages);
        eval(t_new, y_new, k_[12]);

        const double err = std::fabs(h) * error_norm(y_new);
        if (err <= 1) {
            double fac = err == 0 ? kMaxFactor
                                  : std::clamp(kSafety * std::pow(err, -1.0 / 8), kMinFactor,
                                               kMaxFactor);
            if (rejected) fac = std::min(fac, 1.0);
            t_old_ = t_;
            h_last_ = h;
            y_old_ = y_;
            t_ = t_new;
            y_ = y_new;
            f_ = k_[12];
            h_ = std::fabs(h) * fac;
            ++n_steps_;
            return true;
        }
        if (std::isnan(err)) return false;
        rejected = true;
        ++n_rejected_;
        h_ = std::fabs(h) * std::max(kMinFactor, kSafety * std::pow(err, -1.0 / 8));
    }
}

DenseStep Dop853::dense() {
    const double h = h_last_;
    for (int s = 13; s < rk::kStagesExtended; ++s)
        eval(t_old_ + rk::C[s] * h, combine(y_old_, h, rk::A[s], k_, s), k_[s]);
    DenseStep d;
    d.t_old = t_old_;
    d.h = h;
    d.y_old = y_old_;
    for (int i = 0; i < 6; ++i) {
        const double dy = y_[i] - y_old_[i];
        d.f[0][i] = dy;
        d.f[1][i] = h * k_[0][i] - dy;
        d.f[2][i] = 2 * dy - h * (k_[12][i] + k_[0][i]);
    }
    const State zero{};
    for (int p = 0; p < 4; ++p)
        d.f[3 + p] = combine(zero, h, rk::D[p], k_, rk::kStagesExtended);
    return d;
}

State Dop853::fixed_step(const ForceModel& rhs, double t, const State& y, double h) {
    State k[rk::kStages];
    rhs(t, y, k[0]);
    for (int s = 1; s < rk::kStages; ++s)
        rhs(t + rk::C[s] * h, combine(y, h, rk::A[s], k, s), k[s]);
    return combine(y, h, rk::B, k, rk::kStages);
}

}  // namespace a13
