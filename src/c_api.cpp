#include "c_api.h"

#include <algorithm>
#include <exception>
#include <limits>
#include <string>

#include "coast.h"
#include "geodesy.h"
#include "lvlh.h"

using namespace a13;

namespace {
thread_local std::string last_error;

const Ephemeris& ephemeris(const void* core) { return *static_cast<const Ephemeris*>(core); }

ForceModel model_for(const void* core, int flags) {
    return {&ephemeris(core), !(flags & A13_NO_MOON), !(flags & A13_NO_SUN),
            (flags & A13_EARTH_J2) != 0};
}
State to_state(const double* y) { return {y[0], y[1], y[2], y[3], y[4], y[5]}; }
void put(const State& s, double* out) { std::copy(s.begin(), s.end(), out); }

void export_events(const CoastResult& res, a13_events& ev) {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const EventLog& e = res.events;
    ev.status = int(res.status);
    ev.moon_interior = e.moon_interior;
    ev.moon_impact = e.moon_impact;
    ev.entry_found = e.entry;
    ev.n_perigee = int(e.perigees.size());
    ev.return_perigee = e.return_perigee < A13_MAX_PERIGEES ? e.return_perigee : -1;
    ev.n_steps = res.n_steps;
    ev.n_rejected = res.n_rejected;
    ev.n_rhs = res.n_rhs;
    ev.t_stop = res.t;
    put(res.y, ev.y_stop);
    const bool ran = res.status != CoastStatus::BadInput &&
                     res.status != CoastStatus::OutsideEphemeris;
    ev.moon_t = ran ? e.moon_t : nan;
    ev.moon_distance = ran ? e.moon_distance : nan;
    State blank;
    blank.fill(nan);
    put(ran ? e.moon_y : blank, ev.moon_y);
    ev.impact_t = e.moon_impact ? e.impact_t : nan;
    ev.entry_t = e.entry ? e.entry_t : nan;
    put(e.entry ? e.entry_y : blank, ev.entry_y);
    ev.entry_altitude = e.entry ? geodetic(pos(e.entry_y)).altitude : nan;
    ev.entry_speed = e.entry ? norm(vel(e.entry_y)) : nan;
    ev.entry_fpa_deg = e.entry ? flight_path_angle_deg(e.entry_y) : nan;
    for (int i = 0; i < A13_MAX_PERIGEES; ++i) {
        const bool have = i < int(e.perigees.size());
        ev.perigee_t[i] = have ? e.perigees[i].t : nan;
        ev.perigee_altitude[i] = have ? e.perigees[i].altitude : nan;
        ev.perigee_moon_distance[i] = have ? e.perigees[i].moon_distance : nan;
        put(have ? e.perigees[i].y : blank, ev.perigee_y[i]);
    }
}
}  // namespace

extern "C" {

void* a13_load(const char* path) {
    try {
        return new Ephemeris(Ephemeris::load_csv(path));
    } catch (const std::exception& e) {
        last_error = e.what();
        return nullptr;
    }
}
void a13_free(void* core) { delete static_cast<Ephemeris*>(core); }
const char* a13_last_error(void) { return last_error.c_str(); }

void a13_ephemeris_span(const void* core, double* t_first, double* t_last) {
    *t_first = ephemeris(core).t_first();
    *t_last = ephemeris(core).t_last();
}

int a13_body_state(const void* core, int body, double t, double y[6]) {
    const Ephemeris& e = ephemeris(core);
    if (!e.covers(t)) return A13_OUTSIDE_EPHEMERIS;
    put(body == 0 ? e.moon_state(t) : e.sun_state(t), y);
    return 0;
}

int a13_coast(const void* core, double t0, const double y0[6], double t_end, double rtol,
              double atol, int flags, int stop_at_entry, int64_t n_samples,
              const double* sample_times, double* sample_states, a13_events* ev) {
    const CoastResult res = coast(model_for(core, flags), t0, to_state(y0), t_end, rtol, atol,
                                  stop_at_entry != 0, n_samples, sample_times, sample_states);
    if (ev) export_events(res, *ev);
    return int(res.status);
}

int a13_fixed_steps(const void* core, double t0, const double y0[6], double t_end, int64_t n,
                    int flags, double y_end[6]) {
    const ForceModel m = model_for(core, flags);
    if (n < 1) return A13_BAD_INPUT;
    if (!m.eph->covers(t0) || !m.eph->covers(t_end)) return A13_OUTSIDE_EPHEMERIS;
    const double h = (t_end - t0) / double(n);
    State y = to_state(y0);
    for (int64_t i = 0; i < n; ++i) y = Dop853::fixed_step(m, t0 + h * double(i), y, h);
    put(y, y_end);
    return 0;
}

int a13_lvlh_axes(const void* core, double t, const double y[6], double axes[9]) {
    const Ephemeris& e = ephemeris(core);
    if (!e.covers(t)) return A13_OUTSIDE_EPHEMERIS;
    const Lvlh f = lvlh_axes(to_state(y), e.moon_state(t));
    const Vec3 rows[3] = {f.x, f.y, f.z};
    for (int i = 0; i < 3; ++i) {
        axes[3 * i] = rows[i].x;
        axes[3 * i + 1] = rows[i].y;
        axes[3 * i + 2] = rows[i].z;
    }
    return 0;
}

void a13_acceleration(const void* core, double t, const double r[3], int flags, double a[3]) {
    const Vec3 acc = model_for(core, flags).acceleration(t, {r[0], r[1], r[2]});
    a[0] = acc.x, a[1] = acc.y, a[2] = acc.z;
}

double a13_geodetic_altitude(const double r[3]) { return geodetic({r[0], r[1], r[2]}).altitude; }

}  // extern "C"
