// Reads "key = value" files. '#' starts a comment. Numbers in a list are split by spaces or commas.
#pragma once
#include <map>
#include <string>
#include <vector>

namespace a13 {

class Config {
public:
    explicit Config(const std::string& path);  // throws std::runtime_error

    bool has(const std::string& key) const { return values_.count(key) > 0; }
    std::string text(const std::string& key) const;
    std::vector<double> numbers(const std::string& key, size_t count) const;
    double number(const std::string& key) const { return numbers(key, 1)[0]; }
    double number(const std::string& key, double fallback) const {
        return has(key) ? number(key) : fallback;
    }
    // Throws if the file holds a key not in the list (catches typing mistakes).
    void allow_only(const std::vector<std::string>& keys) const;

private:
    std::string path_;
    std::map<std::string, std::string> values_;
};

}  // namespace a13
