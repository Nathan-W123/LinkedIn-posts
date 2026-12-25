#include "derivatives.hpp"
#include "params.hpp"
#include <algorithm>
static std::vector<std::vector<double>> read_csv(const std::string& path) {
  std::ifstream f(path);
  if (!f) throw std::runtime_error("cannot open " + path);
  std::vector<std::vector<double>> rows; std::string line; bool header = true;
  while (std::getline(f, line)) {
    if (line.empty() || line[0] == '#') continue;
    if (header) { header = false; continue; }
    std::vector<double> r; std::stringstream s(line); std::string c;
    while (std::getline(s, c, ',')) r.push_back(std::stod(c));
    rows.push_back(r);
  }
  return rows;
}
double Curve::at(double q) const {
  if (q <= x.front()) return y.front();
  if (q >= x.back()) return y.back();
  size_t i = std::upper_bound(x.begin(), x.end(), q) - x.begin();
  double s = (q - x[i - 1]) / (x[i] - x[i - 1]);
  return y[i - 1] + s * (y[i] - y[i - 1]);
}
Derivatives::Derivatives(const std::string& dir, const std::string& a2_source) {
  auto t = read_csv(dir + "/tc_derivatives.csv");
  std::reverse(t.begin(), t.end());                 // k falls -> ured = 1/k rises
  auto add = [&](Curve& c, int kc, int vc, double sign) {
    for (auto& r : t) { c.x.push_back(1 / r[kc]); c.y.push_back(sign * r[vc]); }
  };
  add(H2, 0, 1, -1); add(H3, 0, 2, -1); add(A3, 0, 4, 1);
  add(H1, 5, 6, -1); add(H4, 5, 7, -1); add(A1, 5, 8, 1); add(A4, 5, 9, 1);
  if (a2_source == "tc") add(A2, 0, 3, 1);
  else for (auto& r : read_csv(dir + "/a2_starossek2021.csv")) { A2.x.push_back(r[0]); A2.y.push_back(PI / 16 * r[1]); }
}
