// Finds events inside one integration step by root-finding on the dense output:
// closest approach to the Moon, perigees, entry-altitude crossing, Moon impact.
#pragma once
#include <vector>

#include "dop853.h"

namespace a13 {

struct Perigee {
    double t, altitude, moon_distance;
    State y;
};

struct EventLog {
    // Closest approach to the Moon. moon_interior is true at a genuine minimum of distance,
    // false if the closest point is just an end of the path.
    bool moon_interior = false;
    double moon_t = 0, moon_distance = 0;
    State moon_y{};

    bool moon_impact = false;
    double impact_t = 0;

    // Every local minimum of |r|, in path order.
    std::vector<Perigee> perigees;
    // First perigee outside the Moon's neighbourhood after the path first leaves it
    // (or simply the first perigee if the path never enters it). -1 if none.
    int return_perigee = -1;

    // First crossing of 121.92 km geodetic altitude that is downward in physical time.
    bool entry = false;
    double entry_t = 0;
    State entry_y{};
};

class EventFinder {
public:
    // direction: +1 forward in time, -1 backward. stop_at_entry has no effect going backward.
    EventFinder(const ForceModel& model, double t0, const State& y0, double direction,
                bool stop_at_entry);

    // Scan one accepted step. Returns true if the path must stop inside it (at stop_time()).
    bool scan(const DenseStep& step);
    double stop_time() const { return t_stop_; }

    const EventLog& finish(double t, const State& y);  // compares with the final point

private:
    struct Node {  // path quantities at one time; rates are along the path direction
        double t, r_rate, moon_rate, altitude, altitude_rate, moon_distance;
        State y;
    };
    Node node(double t, const State& y) const;
    template <class G>
    Node find(const DenseStep& step, Node a, Node b, G g) const;
    void consider_end(const Node& n);

    const ForceModel& model_;
    double dir_;
    bool stop_at_entry_;
    double t_stop_ = 0;
    Node prev_;
    bool inside_moon_zone_, left_moon_zone_ = false;
    EventLog log_;
    Node nearest_end_;
};

}  // namespace a13
