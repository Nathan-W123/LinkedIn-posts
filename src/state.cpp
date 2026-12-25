#include "state.hpp"
#include <cstdio>
#include <cstring>
#include <stdexcept>

template <class T> static void put(FILE* f, const T* d, size_t n) {
    if (fwrite(d, sizeof(T), n, f) != n) throw std::runtime_error("write failed");
}
template <class T> static void get(FILE* f, T* d, size_t n) {
    if (fread(d, sizeof(T), n, f) != n) throw std::runtime_error("read failed (truncated file?)");
}
static FILE* open(const std::string& p, const char* mode) {
    FILE* f = fopen(p.c_str(), mode);
    if (!f) throw std::runtime_error("cannot open " + p);
    return f;
}

void save_checkpoint(const std::string& path, const State& s) {
    const std::string tmp = path + ".tmp";       // write then rename, so a kill never corrupts it
    FILE* f = open(tmp, "wb");
    const uint64_t n = s.p.n();
    put(f, "MOONCHK1", 8); put(f, &n, 1); put(f, &s.t, 1); put(f, &s.step, 1);
    const Particles& p = s.p;
    for (auto* v : {&p.x, &p.y, &p.z, &p.vx, &p.vy, &p.vz, &p.u, &p.m, &p.h}) put(f, v->data(), n);
    put(f, p.mat.data(), n); put(f, p.body.data(), n); put(f, p.id.data(), n);
    fclose(f);
    if (rename(tmp.c_str(), path.c_str())) throw std::runtime_error("rename failed");
}

State load_checkpoint(const std::string& path) {
    FILE* f = open(path, "rb");
    char tag[8]; get(f, tag, 8);
    if (memcmp(tag, "MOONCHK1", 8)) throw std::runtime_error(path + " is not a checkpoint");
    State s; uint64_t n;
    get(f, &n, 1); get(f, &s.t, 1); get(f, &s.step, 1);
    s.p.resize(n);
    Particles& p = s.p;
    for (auto* v : {&p.x, &p.y, &p.z, &p.vx, &p.vy, &p.vz, &p.u, &p.m, &p.h}) get(f, v->data(), n);
    get(f, p.mat.data(), n); get(f, p.body.data(), n); get(f, p.id.data(), n);
    fclose(f);
    return s;
}

void save_snapshot(const std::string& path, const State& s) {
    FILE* f = open(path + ".tmp", "wb");
    const Particles& p = s.p;
    const uint64_t n = p.n();
    put(f, "MOONSNP1", 8); put(f, &n, 1); put(f, &s.t, 1);
    std::vector<float> b(n);
    for (auto* v : {&p.x, &p.y, &p.z, &p.vx, &p.vy, &p.vz, &p.u, &p.rho, &p.h, &p.P, &p.pot}) {
        for (size_t i = 0; i < n; i++) b[p.id[i]] = (*v)[i];
        put(f, b.data(), n);
    }
    std::vector<uint8_t> c(n);
    for (auto* v : {&p.mat, &p.body}) {
        for (size_t i = 0; i < n; i++) c[p.id[i]] = (*v)[i];
        put(f, c.data(), n);
    }
    fclose(f);
    rename((path + ".tmp").c_str(), path.c_str());
}
