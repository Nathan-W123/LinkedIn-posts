// Barnes-Hut octree over Morton-sorted particles. One tree serves both gravity and neighbour search.
#pragma once
#include <cstdint>
#include <vector>
#include "particles.hpp"

struct Node {
    uint32_t start, end, next;   // particle range; next = index of the node after this subtree
    bool leaf;
    float lo[3], hi[3];          // tight bounding box
    float size;                  // longest side of the tight box
    float hmax;                  // largest smoothing length inside
    double com[3], mass;
    float q[6];                  // traceless quadrupole xx yy zz xy xz yz
};
struct Group { uint32_t start, end; };

struct Tree {
    std::vector<Node> nodes;
    std::vector<Group> groups;   // small particle blocks that share one tree walk
    void build(Particles& p);    // sorts p, builds nodes, moments and groups
    void update_hmax(const Particles& p);
    // Adds gravity to acceleration and sets potential. eps = Plummer softening length.
    void gravity(Particles& p, double theta, double eps, double G) const;
private:
    void make(const std::vector<uint64_t>& key, uint32_t s, uint32_t e, int level);
};
