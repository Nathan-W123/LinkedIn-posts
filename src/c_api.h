/* Plain C interface to the coast integrator (libapollo13.so). Units: km, km/s, TDB seconds since
 * range zero (1970-04-11 19:13:00 UTC). Frame: Earth-centred, ICRF axes. A loaded core is
 * read-only, so several threads may use one handle. */
#ifndef APOLLO13_C_API_H
#define APOLLO13_C_API_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { A13_NO_MOON = 1, A13_NO_SUN = 2, A13_EARTH_J2 = 4 }; /* flags */

enum { /* status */
    A13_REACHED_END = 0,
    A13_STOPPED_AT_ENTRY = 1,
    A13_HIT_MOON = 2,
    A13_BAD_INPUT = -1,
    A13_OUTSIDE_EPHEMERIS = -2,
    A13_STEP_FAILURE = -3
};

enum { A13_MAX_PERIGEES = 16 };

/* Unset doubles are NaN. */
typedef struct {
    int32_t status;
    int32_t moon_interior;  /* 1: true closest approach; 0: nearest point is an end of the path */
    int32_t moon_impact;
    int32_t entry_found;
    int32_t n_perigee;      /* number found; only the first A13_MAX_PERIGEES are stored */
    int32_t return_perigee; /* index of first perigee after leaving the Moon's neighbourhood, or -1 */
    int64_t n_steps, n_rejected, n_rhs;
    double t_stop, y_stop[6];
    double moon_t, moon_distance, moon_y[6]; /* distance from Moon centre; y is geocentric */
    double impact_t;
    double entry_t, entry_y[6], entry_altitude, entry_speed, entry_fpa_deg;
    double perigee_t[A13_MAX_PERIGEES];
    double perigee_altitude[A13_MAX_PERIGEES]; /* geodetic, WGS84 */
    double perigee_moon_distance[A13_MAX_PERIGEES];
    double perigee_y[A13_MAX_PERIGEES][6];
} a13_events;

/* Returns NULL on failure; a13_last_error() then has the reason (per thread). */
void* a13_load(const char* ephemeris_csv);
void a13_free(void* core);
const char* a13_last_error(void);
void a13_ephemeris_span(const void* core, double* t_first, double* t_last);
/* body: 0 Moon, 1 Sun. Returns 0, or A13_OUTSIDE_EPHEMERIS. */
int a13_body_state(const void* core, int body, double t, double y[6]);

/* Integrate y0 from t0 to t_end (either direction). sample_states: n_samples x 6, may be NULL if
 * n_samples is 0. ev may be NULL. Returns the status. */
int a13_coast(const void* core, double t0, const double y0[6], double t_end, double rtol,
              double atol, int flags, int stop_at_entry, int64_t n_samples,
              const double* sample_times, double* sample_states, a13_events* ev);

/* n equal steps, no error control, no events: for the order-of-convergence test. */
int a13_fixed_steps(const void* core, double t0, const double y0[6], double t_end, int64_t n,
                    int flags, double y_end[6]);

/* Moon-relative LVLH axes (Apollo P30) as rows X, Y, Z in ICRF components. */
int a13_lvlh_axes(const void* core, double t, const double y[6], double axes[9]);

void a13_acceleration(const void* core, double t, const double r[3], int flags, double a[3]);
double a13_geodetic_altitude(const double r[3]);

#ifdef __cplusplus
}
#endif
#endif
