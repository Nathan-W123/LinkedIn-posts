// Reads data/params.cfg ("key value  # comment") so every constant lives next to its source.
#pragma once
#include <cmath>
#include <fstream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
constexpr double PI = 3.14159265358979323846;
struct Params {
  std::map<std::string, double> v;
  explicit Params(const std::string& path) {
    std::ifstream f(path);
    if (!f) throw std::runtime_error("cannot open " + path);
    std::string line;
    while (std::getline(f, line)) {
      line = line.substr(0, line.find('#'));
      std::istringstream s(line);
      std::string k; double x;
      if (s >> k >> x) v[k] = x;
    }
  }
  double operator()(const std::string& k) const {
    auto it = v.find(k);
    if (it == v.end()) throw std::runtime_error("missing parameter " + k);
    return it->second;
  }
};
