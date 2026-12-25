// flow2d: 2D air flow around the H-shaped deck section while it twists with a PRESCRIBED motion.
// FOR VISUALS ONLY. The twist comes from results/span_run.csv; nothing computed here feeds the bridge model.
//
// Method: D2Q9 lattice Boltzmann, collision in central moments (cumulant-type equilibrium for the 4th
// moment, all high orders relaxed at once) + Smagorinsky eddy viscosity; interpolated (Bouzidi) moving-wall
// bounce-back; uncovered nodes refilled from fluid neighbours; Galilean-invariant momentum exchange for loads;
// absorbing layers on all four sides. Lattice axes: x downwind (left to right), y up.
//
// Usage: flow2d key=value ...   (see struct Opt). Outputs: <out>.csv (loads, probe), <out>.bin (velocity window).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include <omp.h>
#include <immintrin.h>

using std::vector;
constexpr double PI = 3.14159265358979323846;
constexpr int CX[9] = {0, 1, -1, 0, 0, 1, -1, 1, -1};
constexpr int CY[9] = {0, 0, 0, 1, -1, 1, -1, -1, 1};
constexpr int OPP[9] = {0, 2, 1, 4, 3, 6, 5, 8, 7};
constexpr float W[9] = {4.f/9, 1.f/9, 1.f/9, 1.f/9, 1.f/9, 1.f/36, 1.f/36, 1.f/36, 1.f/36};

static float feq(int i, float r, float u, float v) {
    // full product form, consistent with the collision
    auto g = [](int c, float w) { return c == 0 ? 2.f/3 - w*w : 0.5f*(1.f/3 + w*w + c*w); };
    return r * g(CX[i], u) * g(CY[i], v);
}

struct Section { // H shape in body axes, lattice units
    float hb, hd, tg, td; // half width, half depth, half girder thickness, half deck thickness
    static float box(float x, float y, float a, float b) {
        float qx = std::fabs(x) - a, qy = std::fabs(y) - b;
        float ox = std::max(qx, 0.f), oy = std::max(qy, 0.f);
        return std::sqrt(ox*ox + oy*oy) + std::min(std::max(qx, qy), 0.f);
    }
    float sdf(float x, float y) const {
        return std::min(box(std::fabs(x) - (hb - tg), y, tg, hd), box(x, y, hb - tg, td));
    }
};

struct Record { // a02(t) by cubic Hermite, so the angular velocity is continuous
    vector<double> t, a;
    void load(const std::string& path) {
        std::ifstream f(path); std::string line;
        if (!f) { std::fprintf(stderr, "cannot open %s\n", path.c_str()); std::exit(1); }
        int col = -1;
        while (std::getline(f, line)) {
            if (line.empty() || line[0] == '#') continue;
            std::stringstream ss(line); std::string c; vector<std::string> v;
            while (std::getline(ss, c, ',')) v.push_back(c);
            if (col < 0) { for (size_t i = 0; i < v.size(); ++i) if (v[i] == "a02") col = int(i);
                if (col < 0) { std::fprintf(stderr, "no a02 column\n"); std::exit(1); } continue; }
            t.push_back(std::stod(v[0])); a.push_back(std::stod(v[size_t(col)]));
        }
    }
    void at(double s, double& al, double& da) const {
        double h = t[1] - t[0], p = (s - t[0]) / h;
        int i = std::clamp(int(std::floor(p)), 1, int(t.size()) - 3);
        double x = p - i, m0 = (a[i+1]-a[i-1])/2, m1 = (a[i+2]-a[i])/2, d = a[i+1]-a[i];
        double c2 = 3*d - 2*m0 - m1, c3 = m0 + m1 - 2*d;
        al = a[i] + x*(m0 + x*(c2 + x*c3));
        da = (m0 + x*(2*c2 + 3*x*c3)) / h;
    }
};

int main(int argc, char** argv) {
    std::map<std::string, std::string> o = {
        {"mode", "twist"}, {"N", "32"}, {"Re", "5000"}, {"u", "0.1"}, {"cs", "0.1"}, {"wall", "4"},
        {"t0", "85"}, {"t1", "105"}, {"runin", "15"}, {"Lx", "6.5"}, {"Ly", "4.2"}, {"xc", "2.6"},
        {"csv", "results/span_run.csv"}, {"out", "build/flow/run"}, {"snap", "60"},
        {"wx0", "-11.5"}, {"wx1", "11"}, {"wy0", "-12"}, {"wy1", "17"}};
    for (int k = 1; k < argc; ++k) {
        std::string s = argv[k]; auto p = s.find('=');
        if (p == std::string::npos || !o.count(s.substr(0, p))) { std::fprintf(stderr, "bad option %s\n", argv[k]); return 1; }
        o[s.substr(0, p)] = s.substr(p + 1);
    }
    auto num = [&](const char* k) { return std::stod(o[k]); };
    _MM_SET_FLUSH_ZERO_MODE(_MM_FLUSH_ZERO_ON);

    const double B = 11.88, D = 2.44, U = 18.8, rho_air = 1.225; // data/params.cfg
    const bool twist = o["mode"] == "twist";
    const double N = num("N"), Re = num("Re"), Cs = num("cs");
    const float u0 = float(num("u"));
    const double dx = D / N, dt = dx * u0 / U;                    // metres per cell, seconds per step
    const double nu = u0 * N / Re;
    const float tau0 = float(3*nu + 0.5), smag = float(18*Cs*Cs);
    const int nx = int(num("Lx")*B/dx), ny = int(num("Ly")*B/dx), st = nx + 2;
    const float xc = float(num("xc")*B/dx) + 0.5f, yc = 0.5f*ny + 0.5f;
    const float tw = float(num("wall"))/2;
    const Section sec{float(B/dx/2), float(N/2), tw, tw};
    const double t0 = num("t0"), t1 = num("t1"), ts = t0 - num("runin");
    const long nsteps = std::lround((t1 - ts)/dt);
    std::printf("grid %d x %d, D=%.0f cells, wall %.0f cells, Re_D=%.0f, tau0=%.5f, %ld steps, dt=%.2e s\n",
                nx, ny, N, 2*tw, Re, tau0, nsteps, dt);
    Record rec; if (twist) rec.load(o["csv"]);
    auto motion = [&](double t, double& al, double& da) { // al [rad], windward edge up positive
        if (!twist) { al = da = 0; return; }
        rec.at(t, al, da);
        double s = std::clamp((t - ts)/2.0, 0.0, 1.0);      // ease the motion in over 2 s, long before the window
        double r = s*s*(3 - 2*s), dr = 6*s*(1 - s)/2.0;
        da = da*r + al*dr; al *= r;
    };

    const size_t cells = size_t(st)*size_t(ny + 2);
    vector<float> A[2] = {vector<float>(9*cells), vector<float>(9*cells)};
    vector<float> ux(cells, u0), uy(cells, 0.f), sig(cells, 0.f), rh(cells, 1.f);
    auto id = [&](int x, int y) { return size_t(y)*size_t(st) + size_t(x); };
    // absorbing layers
    const double ls = 0.45*B/dx, lr = 1.0*B/dx;
    for (int y = 1; y <= ny; ++y) for (int x = 1; x <= nx; ++x) {
        auto q = [](double d, double l) { double s = std::max(0.0, 1 - d/l); return s*s; };
        sig[id(x, y)] = float(std::min(0.05, 0.03*q(nx - x, lr) + 0.02*(q(x, ls) + q(y, ls) + q(ny - y, ls))));
    }
    #pragma omp parallel for schedule(static)
    for (int y = 0; y < ny + 2; ++y) for (int x = 0; x < st; ++x) {
        float v = 0.01f*u0*std::sin(x*0.02f)*std::exp(-std::pow((y - yc)/float(2*N), 2.f)); // seed asymmetry
        for (int i = 0; i < 9; ++i) A[0][i*cells + id(x, y)] = A[1][i*cells + id(x, y)] = feq(i, 1, u0, (x && y && x <= nx && y <= ny) ? v : 0);
    }
    // bounding box of the section
    const int R = int(std::hypot(sec.hb, sec.hd)) + 4;
    const int bx0 = int(xc) - R, bx1 = int(xc) + R, by0 = int(yc) - R, by1 = int(yc) + R, bw = bx1 - bx0 + 1;
    vector<float> sd(size_t(bw)*size_t(by1 - by0 + 1), 1.f);
    auto S = [&](int x, int y) -> float& { return sd[size_t(y - by0)*size_t(bw) + size_t(x - bx0)]; };
    vector<uint8_t> was(sd.size(), 0);
    bool first = true;

    // output window
    const int ox0 = int(xc + num("wx0")/dx), ox1 = int(xc + num("wx1")/dx), oy0 = int(yc + num("wy0")/dx), oy1 = int(yc + num("wy1")/dx);
    const int ow = ox1 - ox0 + 1, oh = oy1 - oy0 + 1;
    FILE* fb = nullptr;
    const double snap = num("snap"), tsnap = t0 - 4.0; // snapshots start 4 s early so that the dye can develop
    if (snap > 0) {
        fb = std::fopen((o["out"] + ".bin").c_str(), "wb");
        if (!fb) { std::perror("open"); return 1; }
        double hd[10] = {double(ow), double(oh), ox0 - double(xc), oy0 - double(yc), dx, snap, tsnap, t0, t1, 2*tw*dx};
        std::fwrite(hd, 8, 10, fb);
    }
    FILE* fc = std::fopen((o["out"] + ".csv").c_str(), "w");
    if (!fc) { std::perror("open"); return 1; }
    std::fprintf(fc, "# Re_D=%.0f N=%.0f wall=%.0f u=%.3f grid=%dx%d; per metre of span; alpha,M positive windward edge up; probe v/U at x=+B, y=+D/2\n", Re, N, 2*tw, double(u0), nx, ny);
    std::fprintf(fc, "t,alpha,dalpha,M_Nm_per_m,CD,CL,v_probe\n");

    const double toF = rho_air*U*U/(u0*u0)*dx, toM = toF*dx;    // lattice force/moment to N/m, Nm/m
    double aF[3] = {0, 0, 0}; int nav = 0; const int every = std::max(1, int(1.0/120/dt));
    long snaps = 0; double wall0 = omp_get_wtime();
    int cur = 0;
    for (long n = 0; n < nsteps; ++n) {
        const double t = ts + (n + 1)*dt;
        double al, da; motion(t, al, da);
        const float c = float(std::cos(al)), s = float(std::sin(al));
        const float om = float(-da*dt);                          // lattice rotation rate, counter-clockwise positive
        float* f = A[cur].data(); float* g = A[1 - cur].data();
        double Fx = 0, Fy = 0, Mz = 0;
        #pragma omp parallel
        {
            #pragma omp for schedule(static)
            for (int y = by0; y <= by1; ++y) {
                float* r = &S(bx0, y);
                #pragma omp simd
                for (int k = 0; k < bw; ++k) {                    // positive alpha turns clockwise (left edge up)
                    float X = bx0 + k - xc, Y = y - yc;
                    r[k] = sec.sdf(c*X - s*Y, s*X + c*Y);
                }
            }
            #pragma omp single
            {   // refill nodes that have just become fluid: local wall velocity + neighbours' density and non-equilibrium
                if (!first) for (int y = by0 + 1; y < by1; ++y) for (int x = bx0 + 1; x < bx1; ++x) {
                    size_t k = size_t(y - by0)*size_t(bw) + size_t(x - bx0);
                    if (!was[k] || sd[k] <= 0) continue;
                    float r = 0, neq[9] = {0}; int m = 0;
                    for (int i = 1; i < 9; ++i) {
                        int X = x + CX[i], Y = y + CY[i]; size_t kk = size_t(Y - by0)*size_t(bw) + size_t(X - bx0);
                        if (was[kk] || sd[kk] <= 0) continue;
                        size_t q = id(X, Y); r += rh[q]; ++m;
                        for (int j = 0; j < 9; ++j) neq[j] += f[j*cells + q] - feq(j, rh[q], ux[q], uy[q]);
                    }
                    if (m) r /= m; else r = 1;
                    float uw = -om*(y - yc), vw = om*(x - xc);
                    for (int j = 0; j < 9; ++j) f[j*cells + id(x, y)] = feq(j, r, uw, vw) + (m ? neq[j]/m : 0);
                    rh[id(x, y)] = r;
                }
                for (size_t k = 0; k < sd.size(); ++k) was[k] = sd[k] <= 0;
                first = false;
            }
            vector<float> buf(9*size_t(st));
            float* p[9]; for (int i = 0; i < 9; ++i) p[i] = buf.data() + i*st;
            #pragma omp for schedule(static) reduction(+:Fx,Fy,Mz)
            for (int y = 1; y <= ny; ++y) {
                for (int i = 0; i < 9; ++i) std::memcpy(p[i] + 1, f + i*cells + id(1 - CX[i], y - CY[i]), size_t(nx)*4);
                if (y > by0 && y < by1) for (int x = bx0 + 1; x < bx1; ++x) {
                    float d = S(x, y);
                    if (d > 2.f) continue;
                    if (d <= 0) { float uw = -om*(y - yc), vw = om*(x - xc); for (int i = 0; i < 9; ++i) p[i][x] = feq(i, 1, uw, vw); continue; }
                    size_t q0 = id(x, y);
                    for (int i = 1; i < 9; ++i) {
                        float ds = S(x - CX[i], y - CY[i]);
                        if (ds > 0) continue;
                        const int b = OPP[i];
                        float q = std::clamp(d/(d - ds), 0.02f, 1.f);
                        float rx = x - q*CX[i] - xc, ry = y - q*CY[i] - yc;
                        float uw = -om*ry, vw = om*rx;
                        float mv = 6*W[i]*rh[q0]*(CX[i]*uw + CY[i]*vw);
                        float fo = f[b*cells + q0], fn;
                        if (q < 0.5f) {
                            if (S(x + CX[i], y + CY[i]) > 0) fn = 2*q*fo + (1 - 2*q)*f[b*cells + id(x + CX[i], y + CY[i])] + mv;
                            else fn = fo + mv;
                        } else fn = (fo + mv)/(2*q) + (2*q - 1)/(2*q)*f[i*cells + q0];
                        p[i][x] = fn;
                        double ax = (CX[b] - uw)*fo - (CX[i] - uw)*fn, ay = (CY[b] - vw)*fo - (CY[i] - vw)*fn;
                        Fx += ax; Fy += ay; Mz += rx*ay - ry*ax;
                    }
                }
                float *g0 = g + id(0, y), *U_ = &ux[id(0, y)], *V_ = &uy[id(0, y)], *R_ = &rh[id(0, y)]; const float* sg = &sig[id(0, y)];
                #pragma omp simd
                for (int x = 1; x <= nx; ++x) {
                    float f0 = p[0][x], f1 = p[1][x], f2 = p[2][x], f3 = p[3][x], f4 = p[4][x], f5 = p[5][x], f6 = p[6][x], f7 = p[7][x], f8 = p[8][x];
                    float ex = f5 + f7, wx = f6 + f8;             // diagonals going +x, -x
                    float r = f0 + f1 + f2 + f3 + f4 + ex + wx, ir = 1.f/r;
                    float u = (f1 - f2 + ex - wx)*ir, v = (f3 - f4 + f5 + f8 - f6 - f7)*ir;
                    float dg = ex + wx;
                    float k20 = f1 + f2 + dg - r*u*u, k02 = f3 + f4 + dg - r*v*v, k11 = f5 + f6 - f7 - f8 - r*u*v;
                    float df = k20 - k02;
                    float tau = 0.5f*(tau0 + std::sqrt(tau0*tau0 + smag*std::sqrt(df*df + 4*k11*k11)*ir));
                    float sp = sg[x]; tau += 4*sp;
                    float w = 1.f - 1.f/tau;
                    df *= w; k11 *= w;
                    r += sp*(1.f - r); u += sp*(u0 - u); v -= sp*v;
                    float a = r*(1.f/3) + 0.5f*df, cc = r*(1.f/3) - 0.5f*df, q = (a*cc + 2*k11*k11)/r;
                    // back-transform in x for each y-order j
                    float m20 = a + u*u*r, m10 = u*r;
                    float P0 = 0.5f*(m20 + m10), M0 = 0.5f*(m20 - m10), Z0 = r - m20;
                    float P1 = 0.5f*(2*u*k11 + k11), M1 = 0.5f*(2*u*k11 - k11), Z1 = -2*u*k11;
                    float m22 = q + u*u*cc, m12 = u*cc;
                    float P2 = 0.5f*(m22 + m12), M2 = 0.5f*(m22 - m12), Z2 = cc - m22;
                    // back-transform in y
                    float n1, n2;
                    n1 = P1 + v*P0; n2 = P2 + 2*v*P1 + v*v*P0;
                    g0[1*cells + x] = P0 - n2; g0[5*cells + x] = 0.5f*(n2 + n1); g0[7*cells + x] = 0.5f*(n2 - n1);
                    n1 = M1 + v*M0; n2 = M2 + 2*v*M1 + v*v*M0;
                    g0[2*cells + x] = M0 - n2; g0[8*cells + x] = 0.5f*(n2 + n1); g0[6*cells + x] = 0.5f*(n2 - n1);
                    n1 = Z1 + v*Z0; n2 = Z2 + 2*v*Z1 + v*v*Z0;
                    g0[x] = Z0 - n2; g0[3*cells + x] = 0.5f*(n2 + n1); g0[4*cells + x] = 0.5f*(n2 - n1);
                    U_[x] = u; V_[x] = v; R_[x] = r;
                }
            }
        }
        cur = 1 - cur;
        aF[0] += Fx; aF[1] += Fy; aF[2] += Mz; ++nav;
        if (nav == every) {
            double q = 0.5*u0*u0*N*nav;
            std::fprintf(fc, "%.5f,%.6f,%.6f,%.2f,%.4f,%.4f,%.4f\n", t, al, da, -aF[2]/nav*toM, aF[0]/q, aF[1]/q,
                         double(uy[id(int(xc + B/dx), int(yc + N/2))]/u0));
            aF[0] = aF[1] = aF[2] = 0; nav = 0;
        }
        if (fb && t >= tsnap + snaps/snap) {
            vector<_Float16> h(size_t(ow)*size_t(oh)*2);
            size_t k = 0;
            for (int y = oy0; y <= oy1; ++y) for (int x = ox0; x <= ox1; ++x, k += 2) { h[k] = _Float16(ux[id(x, y)]/u0); h[k+1] = _Float16(uy[id(x, y)]/u0); }
            double hh[2] = {t, al}; std::fwrite(hh, 8, 2, fb); std::fwrite(h.data(), 2, h.size(), fb); ++snaps;
        }
        if (n % 5000 == 0 || n == nsteps - 1) {
            float um = 0; for (size_t k = 0; k < cells; ++k) um = std::max(um, std::fabs(ux[k]));
            double el = omp_get_wtime() - wall0;
            std::printf("step %ld t=%.2f umax/U=%.2f  %.0f MLUPS\n", n, t, um/u0, double(nx)*ny*(n + 1)/el/1e6); std::fflush(stdout);
            if (!(um < 5*u0) || !std::isfinite(rh[id(int(xc) - R, int(yc))])) { std::fprintf(stderr, "unstable\n"); return 2; }
        }
    }
    if (fb) std::fclose(fb);
    std::fclose(fc);
}
