// Files: a checkpoint is the full double-precision state; a snapshot is float32, ordered by particle id.
#pragma once
#include <string>
#include "particles.hpp"

struct State { double t = 0; uint64_t step = 0; Particles p; };
void save_checkpoint(const std::string& path, const State& s);
State load_checkpoint(const std::string& path);
// Snapshot layout: "MOONSNP1", uint64 N, double t (1000 s), then float32 arrays
// x y z vx vy vz u rho h P pot (code units), then uint8 mat, uint8 body.
void save_snapshot(const std::string& path, const State& s);
