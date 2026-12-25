#include "config.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <stdexcept>

namespace a13 {

static std::string trim(const std::string& s) {
    const size_t a = s.find_first_not_of(" \t\r"), b = s.find_last_not_of(" \t\r");
    return a == std::string::npos ? "" : s.substr(a, b - a + 1);
}

Config::Config(const std::string& path) : path_(path) {
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot open config " + path);
    for (std::string line; std::getline(in, line);) {
        line = trim(line.substr(0, line.find('#')));
        if (line.empty()) continue;
        const size_t eq = line.find('=');
        if (eq == std::string::npos) throw std::runtime_error(path + ": no '=' in: " + line);
        const std::string key = trim(line.substr(0, eq));
        if (!values_.emplace(key, trim(line.substr(eq + 1))).second)
            throw std::runtime_error(path + ": key given twice: " + key);
    }
}

std::string Config::text(const std::string& key) const {
    const auto it = values_.find(key);
    if (it == values_.end() || it->second.empty())
        throw std::runtime_error(path_ + ": missing key " + key);
    return it->second;
}

std::vector<double> Config::numbers(const std::string& key, size_t count) const {
    const std::string s = text(key);
    std::vector<double> out;
    const char* p = s.c_str();
    while (true) {
        while (*p == ' ' || *p == ',' || *p == '\t') ++p;
        if (!*p) break;
        char* end;
        const double v = std::strtod(p, &end);
        if (end == p || !std::isfinite(v))
            throw std::runtime_error(path_ + ": bad number in " + key);
        out.push_back(v);
        p = end;
    }
    if (out.size() != count)
        throw std::runtime_error(path_ + ": " + key + " needs " + std::to_string(count) +
                                 " number(s)");
    return out;
}

void Config::allow_only(const std::vector<std::string>& keys) const {
    for (const auto& kv : values_)
        if (std::find(keys.begin(), keys.end(), kv.first) == keys.end())
            throw std::runtime_error(path_ + ": unknown key " + kv.first);
}

}  // namespace a13
