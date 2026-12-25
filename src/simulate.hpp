// Time integration: leapfrog (kick-drift-kick) with one shared adaptive step.
#pragma once
#include <string>
#include "sph.hpp"
#include "state.hpp"

struct RunParams {
    std::string out;                 // folder for log.csv, snapshots and the checkpoint
    double t_end = 1;                // 1000 s
    double theta = 0.5;              // gravity opening angle
    double eps = 0.05;               // gravity softening, Mm
    bool gravity = true;
    double cfl = 0.3;
    double damp = 0, t_damp = 0;     // velocity damping rate (1/1000 s) until t_damp, for settling
    double snap_dt = 0;              // snapshot spacing; 0 = none
    double snap_dt2 = 0, t_snap2 = 1e30;   // wider spacing after t_snap2
    double wall = 1e30;              // stop after this many seconds and checkpoint
    int log_every = 10;
    SphParams sph;
};
// Returns true when t_end is reached, false when it stopped at the wall-clock limit.
bool simulate(State& s, const RunParams& rp);
