"""Targeted checks of the physics core. Run one: python3 -m pytest tests/test_core.py -k <name>. Needs `make` first."""
import json
import subprocess

import numpy as np
import pytest


def run(*a):
    return json.loads(subprocess.run(["build/tacoma", *a], check=True, capture_output=True, text=True).stdout)


def column(path, name):
    rows = [l.strip().split(",") for l in open(path) if l[0] != "#"]
    i = rows[0].index(name)
    return np.array([float(r[i]) for r in rows[1:]])


def test_energy_without_wind(tmp_path):
    f = str(tmp_path / "r.csv")
    run("span", "U=0", "damping=0", "t_end=200", f"out={f}")
    e = column(f, "E")
    assert abs(e[-1] / e[0] - 1) < 1e-6


def test_energy_balance_with_wind():
    assert run("span")["energy_balance_error"] < 1e-6


def test_reproduces_published_critical_speed():
    # Starossek 2021: 12.8 m/s, twist only, 0.233 Hz
    assert run("critical", "f_t=0.233")["U_twist_only_ms"] == pytest.approx(12.8, abs=0.05)


def test_twist_dies_below_and_grows_above_critical(tmp_path):
    uc = run("critical")["U_coupled_ms"]
    for s, grows in ((0.9, False), (1.2, True)):
        f = str(tmp_path / "s.csv")
        run("span", f"U={s * uc}", "wave_n=0", "t_end=400", f"out={f}")
        a = np.abs(column(f, "a02"))
        assert (a[-300:].max() > a[:300].max()) == grows


def test_vortex_push_answers_at_its_own_frequency():
    r = run("vortex", "cm=0.2")
    assert r["f_response_Hz"] == pytest.approx(r["f_shed_Hz"], rel=1e-3)
    assert r["amp_deg"] < 0.2


def test_bad_key_is_rejected():
    assert subprocess.run(["build/tacoma", "span", "typo=1"], capture_output=True).returncode == 1
