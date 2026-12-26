"""Combustion pulses from the engine model as audio. No samples, no audio files in the repo.

python -m src.sound [kind] [seconds] [rpm] [out.wav]     (from the repo root)
"""
import sys
import wave
import numpy as np
from . import engine as e
from . import scenarios as sc

SR = 48000
KINDS = ("one", "four", "one_to_four", "shot", "crank_stop")
MODES = ((72, 0.075, 1.0), (128, 0.050, 0.8), (215, 0.030, 0.5), (340, 0.016, 0.25))
#        Hz, decay s, gain: exhaust pipe and block


def _filter(x):
    """Pulses through a few damped resonances, then a gentle 45-420 Hz band."""
    t = np.arange(int(0.5 * SR)) / SR
    ir = sum(g * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, d, g in MODES)
    n = 1 << int(np.ceil(np.log2(len(x) + len(ir))))
    f = np.fft.rfftfreq(n, 1 / SR)
    band = 1 / (1 + (45 / np.maximum(f, 1e-3))**6) / (1 + (f / 420)**4)
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n) * band, n)[:len(x)]


def _finish(x):
    k = min(int(0.01 * SR), len(x) // 2)
    ramp = np.linspace(0, 1, k)
    x[:k] *= ramp
    x[-k:] *= ramp[::-1]
    return 0.8 * x / max(np.abs(x).max(), 1e-12)


def _pulse(theta, cyl):
    """Burn push plus exhaust blowdown, scaled to order 1."""
    a = e.local_angle(theta, cyl)
    p = e.pressure(theta, cyl) / 50.0
    blow = np.where((a > e.EVO) & (a < e.EVC), (e.pressure(theta, cyl) - e.P_ATM) / 3.0, 0.0)
    return p + blow


def synth(kind="four", seconds=4.0, rpm=None, blend=(0.35, 0.75)):
    """Float array, 48 kHz mono, peak 0.8.

    rpm: number, or an array spread evenly over the clip (a speed profile). Defaults:
    one 420, four and one_to_four 800. blend: for one_to_four, the shares of the clip
    between which cylinders 3, 4 and 2 join, in firing order.
    """
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    n = int(seconds * SR)
    t = np.arange(n) / SR
    if kind == "shot":
        d = sc.shot()
        # pressure history slowed 6x: a low thud, then the pop as the tube opens
        x = np.interp(t, 0.05 + d["t"] * 6, d["p"] - e.P_ATM, left=0, right=0)
        return _finish(_filter(np.gradient(x)))
    if kind == "crank_stop":
        d = sc.crank_no_flywheel()
        k = 0.9 * seconds / d["t"][-1]
        thump = np.interp(t, 0.05 + d["t"] * 6, d["p"] - e.P_ATM, right=0.0, left=0)
        thump = np.gradient(thump)
        speed = np.abs(np.interp(t, 0.05 + d["t"] * k, d["rpm"], left=0, right=0))
        rub = np.random.default_rng(1).standard_normal(n) * speed / max(speed.max(), 1)
        y, r = _filter(thump), _filter(rub)
        return _finish(y / np.abs(y).max() + 0.12 * r / np.abs(r).max())
    if rpm is None:
        rpm = 420.0 if kind == "one" else 800.0
    rpm = np.atleast_1d(np.asarray(rpm, float))
    speed = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(rpm)), rpm) if len(rpm) > 1 \
        else np.full(n, rpm[0])
    theta = np.cumsum(speed) * 6 / SR - 60.0
    x = _pulse(theta, 0)
    if kind != "one":
        joins = np.linspace(blend[0], blend[1], 3) * seconds
        for j, c in enumerate(np.array(e.FIRING_ORDER[1:]) - 1):
            gain = 1.0 if kind == "four" else np.clip((t - joins[j]) / 0.4, 0, 1)
            x = x + gain * _pulse(theta, c)
    return _finish(_filter(np.gradient(x)))


def write_wav(path, x):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return path


if __name__ == "__main__":
    a = sys.argv[1:]
    y = synth(a[0] if a else "one_to_four", float(a[1]) if len(a) > 1 else 6.0,
              float(a[2]) if len(a) > 2 else None)
    print(write_wav(a[3] if len(a) > 3 else "/tmp/engine_sound.wav", y))
