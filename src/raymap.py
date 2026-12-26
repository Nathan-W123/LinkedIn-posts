"""Thin ctypes wrapper around build/libkerr.so."""
import ctypes as C
import os
import numpy as np

LIB = os.path.join(os.path.dirname(__file__), "..", "build", "libkerr.so")
SAMPLE = np.dtype([("pix", "i4"), ("status", "i4"), ("weight", "f4"), ("lam", "f4"),
                   ("gcam", "f4"), ("sky", "f4", 3), ("r", "f4", 2), ("phi", "f4", 2),
                   ("nhit", "i4")])
FIELDS = ("status nhit r1 phi1 r2 phi2 sx sy sz lam eta dE dlam deta steps gcam").split()
_d, _i = C.c_double, C.c_int
_lib = C.CDLL(os.path.abspath(LIB))
_lib.trace_map.restype = C.c_int64
_lib.trace_map.argtypes = [_d, _d, _d, _i, _i, _d, _d, _d, _d, _d, _d, _d, _i, _d, _i, C.c_void_p, C.c_int64]
_lib.trace_rays.argtypes = [_i, _d, _d, _d, C.c_void_p, C.c_void_p, _d, C.c_void_p]
_lib.compare_batch.argtypes = _lib.trace_rays.argtypes
assert _lib.sample_size() == SAMPLE.itemsize


def trace_rays(a, rcam, theta, sx, sy, tol=1e-9):
    """Trace rays with diagnostics. sx, sy are tangent-plane screen coordinates.
    Returns a dict of arrays; status 0 = captured, 1 = escaped, 2 = unresolved."""
    sx, sy = (np.ascontiguousarray(v, float).ravel() for v in np.broadcast_arrays(sx, sy))
    out = np.zeros((sx.size, 16))
    _lib.trace_rays(sx.size, a, rcam, theta, sx.ctypes.data, sy.ctypes.data, tol, out.ctypes.data)
    return {k: out[:, i] for i, k in enumerate(FIELDS)}


def compare_batch(a, rcam, theta, sx, sy, tol=1e-6):
    """(mismatches, max relative crossing-radius gap, max sky-direction gap), batch vs single tracer."""
    sx, sy = np.ascontiguousarray(sx, float), np.ascontiguousarray(sy, float)
    out = np.zeros(3)
    _lib.compare_batch(sx.size, a, rcam, theta, sx.ctypes.data, sy.ctypes.data, tol, out.ctypes.data)
    return tuple(out)


def trace_map(a, rcam, theta, W, H, cx, cy, m_per_px, roll=0.0, r_lo=0.0, r_keep=1e9,
              tol=1e-6, ss=3, sky_px=4.0, layers=1):
    """Full-frame ray map as a flat sample list (see Sample in raymap.cpp).
    layers=2 when the disk plane is see-through and both crossings show,
    layers=3 for extra rays wherever the gas is seen squeezed or up close."""
    cap = int(W * H * 1.6)
    while True:
        buf = np.empty(cap, SAMPLE)
        n = _lib.trace_map(a, rcam, theta, W, H, cx, cy, m_per_px, roll, r_lo, r_keep, tol, ss,
                           sky_px, layers, buf.ctypes.data, cap)
        if n >= 0:
            return buf[:n]
        cap = -n
