// Splats SPH particles front to back into an HDR image. Called from render.py through ctypes.
// Each splat is an ellipse holding the kernel's projected column: opacity = 1 - exp(-tau * F(q)).
#include <algorithm>
#include <cmath>
#include <numeric>
#include <vector>

static constexpr int NT = 1024;

// Wendland C2 kernel (src/kernel.hpp) integrated along the line of sight, against q^2 = (b / 2h)^2.
// Scaled to 1 at the centre, so tau is the optical depth through the middle of the splat.
static std::vector<float> column_table() {
    std::vector<float> F(NT + 2, 0.0f);
    for (int k = 0; k < NT; k++) {
        const double b2 = 4.0 * k / NT, zmax = std::sqrt(4 - b2);
        double s = 0;
        for (int i = 0; i < 200; i++) {
            const double z = zmax * (i + 0.5) / 200, q = std::sqrt(b2 + z * z), a = 1 - 0.5 * q;
            s += a * a * a * a * (2 * q + 1) * zmax / 200;
        }
        F[k] = s;
    }
    const float top = F[0];
    for (float& f : F) f /= top;
    return F;
}

// Pixel centre x, y; ellipse half axes a (along ex, ey) and b in pixels; tau; depth; colour rgb.
// out: W*H*4 floats = premultiplied r, g, b, opacity.
extern "C" void splat(int W, int H, int n, const float* x, const float* y, const float* a, const float* b,
                      const float* ex, const float* ey, const float* tau, const float* depth, const float* rgb, float* out) {
    static const std::vector<float> F = column_table();
    std::vector<int> ord;
    ord.reserve(n);
    for (int i = 0; i < n; i++)
        if (depth[i] > 0 && x[i] + a[i] > 0 && x[i] - a[i] < W && y[i] + a[i] > 0 && y[i] - a[i] < H) ord.push_back(i);
    std::sort(ord.begin(), ord.end(), [&](int i, int j) { return depth[i] < depth[j]; });
    std::fill(out, out + size_t(W) * H * 4, 0.0f);
    std::vector<float> clear(size_t(W) * H, 1.0f);           // light still getting through
    constexpr int BAND = 32;                                 // rows per task: bands never share pixels
#pragma omp parallel for schedule(dynamic)
    for (int y0 = 0; y0 < H; y0 += BAND) {
        const int y1 = std::min(H, y0 + BAND);
        for (int i : ord) {
            const int ya = std::max(y0, (int)std::ceil(y[i] - a[i])), yb = std::min(y1 - 1, (int)std::floor(y[i] + a[i]));
            if (ya > yb) continue;
            const int xa = std::max(0, (int)std::ceil(x[i] - a[i])), xb = std::min(W - 1, (int)std::floor(x[i] + a[i]));
            const float ia = 1 / a[i], ib = 1 / b[i];
            for (int py = ya; py <= yb; py++) {
                const float dy = py - y[i];
                for (int px = xa; px <= xb; px++) {
                    float& T = clear[size_t(py) * W + px];
                    if (T < 0.004f) continue;
                    const float dx = px - x[i];
                    const float s = (dx * ex[i] + dy * ey[i]) * ia, t = (dy * ex[i] - dx * ey[i]) * ib, q = (s * s + t * t) * NT;
                    if (q >= NT) continue;
                    const int k = (int)q;
                    const float w = T * (1 - std::exp(-tau[i] * (F[k] + (q - k) * (F[k + 1] - F[k]))));
                    float* o = out + (size_t(py) * W + px) * 4;
                    o[0] += w * rgb[3 * i]; o[1] += w * rgb[3 * i + 1]; o[2] += w * rgb[3 * i + 2];
                    o[3] += w;
                    T -= w;
                }
            }
        }
    }
}
