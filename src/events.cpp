#include "events.h"

#include <algorithm>
#include <cmath>

#include "constants.h"
#include "geodesy.h"

namespace a13 {

namespace {
// Each step is checked on this many sub-intervals, so that two events in one step are separated.
constexpr int kSubdivisions = 16;
}  // namespace

EventFinder::EventFinder(const ForceModel& model, double t0, const State& y0, double direction,
                         bool stop_at_entry)
    : model_(model), dir_(direction), stop_at_entry_(stop_at_entry && direction > 0),
      prev_(node(t0, y0)), inside_moon_zone_(prev_.moon_distance < kMoonNeighbourhood),
      nearest_end_(prev_) {}

EventFinder::Node EventFinder::node(double t, const State& y) const {
    const State m = model_.eph->moon_state(t);
    const Vec3 d = pos(y) - pos(m), w = vel(y) - vel(m);
    const Geodetic g = geodetic(pos(y));
    return {t,          dir_ * dot(pos(y), vel(y)), dir_ * dot(d, w),
            g.altitude, dir_ * dot(g.up, vel(y)),   norm(d),
            y};
}

// Bisection to the last bit of t for g(node) changing sign between a and b.
// Returns the node on the far side of the sign change.
template <class G>
EventFinder::Node EventFinder::find(const DenseStep& step, Node a, Node b, G g) const {
    const bool side = g(a) < 0;
    while (true) {
        const double tm = 0.5 * (a.t + b.t);
        if (tm == a.t || tm == b.t) return b;
        const Node m = node(tm, step.at(tm));
        ((g(m) < 0) == side ? a : b) = m;
    }
}

bool EventFinder::scan(const DenseStep& step) {
    const auto r_rate = [](const Node& n) { return n.r_rate; };
    const auto moon_rate = [](const Node& n) { return n.moon_rate; };
    const auto altitude_rate = [](const Node& n) { return n.altitude_rate; };
    const auto above_entry = [](const Node& n) { return n.altitude - kEntryAltitude; };
    const auto above_moon = [](const Node& n) { return n.moon_distance - kMoonRadius; };
    const auto rising = [](auto g, const Node& a, const Node& b) { return g(a) < 0 && g(b) >= 0; };
    const auto falling = [](auto g, const Node& a, const Node& b) { return g(a) >= 0 && g(b) < 0; };

    for (int i = 1; i <= kSubdivisions; ++i) {
        const double t = i == kSubdivisions ? step.t_old + step.h
                                            : step.t_old + step.h * i / kSubdivisions;
        const Node a = prev_, b = node(t, step.at(t));

        // Split at the lowest points over Earth and Moon, so that a graze (down and up again
        // within one sub-interval) still shows as a pair of crossings.
        std::vector<Node> cut{a};
        const bool moon_min = rising(moon_rate, a, b);
        Node ca{};
        if (moon_min) cut.push_back(ca = find(step, a, b, moon_rate));
        if (rising(altitude_rate, a, b)) cut.push_back(find(step, a, b, altitude_rate));
        cut.push_back(b);
        std::sort(cut.begin(), cut.end(),
                  [&](const Node& p, const Node& q) { return dir_ * p.t < dir_ * q.t; });

        bool stop = false;
        for (size_t k = 1; k < cut.size() && !stop; ++k) {
            const Node &p = cut[k - 1], &q = cut[k];
            const bool hits_moon = model_.moon && falling(above_moon, p, q);
            const bool enters = !log_.entry && (dir_ > 0 ? falling(above_entry, p, q)
                                                         : rising(above_entry, p, q));
            if (enters) {
                const Node e = find(step, p, q, above_entry);
                log_.entry = true;
                log_.entry_t = e.t;
                log_.entry_y = e.y;
                if (stop_at_entry_) stop = true, t_stop_ = e.t;
            }
            if (hits_moon) {
                const Node e = find(step, p, q, above_moon);
                log_.moon_impact = true;
                log_.impact_t = e.t;
                stop = true, t_stop_ = e.t;
            }
        }
        const auto reached = [&](double te) { return !stop || dir_ * te <= dir_ * t_stop_; };

        if (moon_min && reached(ca.t) &&
            (!log_.moon_interior || ca.moon_distance < log_.moon_distance)) {
            log_.moon_interior = true;
            log_.moon_t = ca.t;
            log_.moon_distance = ca.moon_distance;
            log_.moon_y = ca.y;
        }

        const bool inside = b.moon_distance < kMoonNeighbourhood;
        if (inside_moon_zone_ && !inside && !left_moon_zone_) {
            left_moon_zone_ = true;
            log_.return_perigee = -1;  // anything earlier was on the way out
        }
        inside_moon_zone_ = inside;

        if (rising(r_rate, a, b)) {
            const Node p = find(step, a, b, r_rate);
            if (reached(p.t)) {
                log_.perigees.push_back({p.t, p.altitude, p.moon_distance, p.y});
                if (log_.return_perigee < 0 && p.moon_distance >= kMoonNeighbourhood)
                    log_.return_perigee = int(log_.perigees.size()) - 1;
            }
        }
        if (stop) return true;
        prev_ = b;
    }
    return false;
}

void EventFinder::consider_end(const Node& n) {
    if (n.moon_distance < nearest_end_.moon_distance) nearest_end_ = n;
}

const EventLog& EventFinder::finish(double t, const State& y) {
    consider_end(node(t, y));
    if (!log_.moon_interior || nearest_end_.moon_distance < log_.moon_distance) {
        log_.moon_interior = false;
        log_.moon_t = nearest_end_.t;
        log_.moon_distance = nearest_end_.moon_distance;
        log_.moon_y = nearest_end_.y;
    }
    return log_;
}

}  // namespace a13
