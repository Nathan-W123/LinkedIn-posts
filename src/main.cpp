// Command line for the physics core. Run from the repo root.
//   tacoma sweep   [key=value ...]   total damping of each motion against wind speed (CSV on stdout)
//   tacoma critical[...]             wind speed where total twist damping reaches zero
//   tacoma modes                     natural frequencies
//   tacoma span  out=file.csv [...]  full-span time simulation
//   tacoma vortex U=18.8 cm=1 [out=] pure vortex resonance
// Overrides: any params.cfg key, plus a2=starossek2021|tc, U, t_end, twist0, wave_n, wave0, stop, dt, damping=0|1
#include "span.hpp"
#include "vortex.hpp"
#include <cstdio>
#include <iostream>
int main(int argc, char** argv) try {
  if (argc < 2) { std::cerr << "usage: tacoma modes|sweep|critical|span|vortex [key=value ...]\n"; return 2; }
  std::string cmd = argv[1], out, a2 = "starossek2021", data = "data"; std::map<std::string, double> o;
  for (int i = 2; i < argc; i++) {
    std::string s = argv[i]; auto e = s.find('=');
    if (e == std::string::npos) throw std::runtime_error("expected key=value, got " + s);
    std::string k = s.substr(0, e), v = s.substr(e + 1);
    if (k == "out") out = v; else if (k == "a2") a2 = v; else if (k == "data") data = v; else o[k] = std::stod(v);
  }
  Params p(data + "/params.cfg");
  static const std::map<std::string, int> run_keys{{"U",0},{"t_end",0},{"twist0",0},{"wave_n",0},{"wave0",0},{"stop",0},{"dt",0},{"damping",0},{"cm",0}};
  for (auto& [k, v] : o) { if (p.v.count(k)) p.v[k] = v; else if (!run_keys.count(k)) throw std::runtime_error("unknown key " + k); }
  if (a2 != "starossek2021" && a2 != "tc") throw std::runtime_error("a2 must be starossek2021 or tc");
  Derivatives d(data, a2);
  auto get = [&](const char* k, double def) { return o.count(k) ? o[k] : def; };
  double fh = vertical_frequency(p, 2), ft = p("f_t");
  if (cmd == "modes") {
    puts("motion,half_waves,f_Hz,cycles_per_min");
    for (int n = 2; n <= 10; n++) printf("vertical,%d,%.4f,%.1f\n", n, vertical_frequency(p, n), 60 * vertical_frequency(p, n));
    printf("torsion,2,%.4f,%.1f\n", ft, 60 * ft);
  } else if (cmd == "sweep") {
    puts("U,zeta_twist_1dof,zeta_twist,f_twist,zeta_heave,f_heave");
    for (double U = 0; U <= 24.001; U += 0.25) {
      Roots r = section_roots(p, d, U, fh, ft);
      printf("%.2f,%.6f,%.6f,%.5f,%.6f,%.5f\n", U, twist_damping_1dof(p, d, U, ft), r.twist.zeta, r.twist.omega / (2 * PI), r.heave.zeta, r.heave.omega / (2 * PI));
    }
  } else if (cmd == "critical") {
    double c1 = critical_speed(p, d, fh, ft, false), c2 = critical_speed(p, d, fh, ft, true);
    printf("{\"f_t\": %.3f, \"a2\": \"%s\", \"U_twist_only_ms\": %.3f, \"U_coupled_ms\": %.3f, \"U_coupled_mph\": %.2f}\n", ft, a2.c_str(), c1, c2, c2 / 0.44704);
  } else if (cmd == "span") {
    SpanConfig c; c.U = get("U", p("U1940")); c.t_end = get("t_end", c.t_end); c.twist0_deg = get("twist0", c.twist0_deg);
    c.wave_n = int(get("wave_n", c.wave_n)); c.wave0 = get("wave0", c.wave0); c.stop_deg = get("stop", c.stop_deg);
    c.dt = get("dt", c.dt); c.structural_damping = get("damping", 1) != 0;
    SpanResult r = run_span(p, d, c, out);
    printf("{\"U\": %.3f, \"t_final\": %.3f, \"peak_twist_deg\": %.3f, \"energy_balance_error\": %.3e}\n", c.U, r.t_final, r.peak_deg, r.energy_error);
  } else if (cmd == "vortex") {
    VortexResult r = run_vortex(p, get("U", p("U1940")), get("cm", 1), get("t_end", 1200), out);
    printf("{\"U\": %.3f, \"f_shed_Hz\": %.4f, \"amp_deg\": %.4f, \"f_response_Hz\": %.4f, \"cm_needed_for_35deg\": %.4g}\n", get("U", p("U1940")), r.f_shed, r.amp_deg, r.f_response, r.cm_for_35deg);
  } else throw std::runtime_error("unknown command " + cmd);
} catch (const std::exception& e) { std::cerr << "error: " << e.what() << "\n"; return 1; }
