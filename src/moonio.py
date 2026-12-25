"""Read moonsim snapshots and measure what is in orbit. Units: Mm, km/s, 1e24 kg, MJ/kg."""
import numpy as np

G, M_EARTH, M_MOON, HOUR = 66.743, 5.9722, 0.07346, 3.6
FIELDS = "x y z vx vy vz u rho h P pot".split()


def read_snapshot(path):
    """Return a dict of arrays ordered by particle id, plus t in hours."""
    with open(path, "rb") as f:
        if f.read(8) != b"MOONSNP1":
            raise ValueError(f"{path} is not a snapshot")
        n = int(np.frombuffer(f.read(8), "<u8")[0])
        t = float(np.frombuffer(f.read(8), "<f8")[0])
        d = {k: np.frombuffer(f.read(4 * n), "<f4") for k in FIELDS}
        d["mat"] = np.frombuffer(f.read(n), "u1")    # 0 iron, 1 rock, 2 test gas
        d["body"] = np.frombuffer(f.read(n), "u1")   # 0 proto-Earth, 1 impactor
    d["t"] = t / HOUR
    return d


def classify(s, m, r_ref, m_ref, k_moment=0.335):
    """Sort particles into planet (0), orbiting disk (1) and escaping (2).

    Iterative scheme of Canup, Ward & Cameron (2001): a bound particle joins the planet when the
    circular orbit with its angular momentum about the spin axis lies inside the planet's equator.
    The planet keeps the mean density (m_ref, r_ref) and is flattened by its spin (f formula and
    K = 0.335 from the same paper). Also returns the stricter count from Keplerian periapses.
    """
    x = np.stack([s[k] for k in ("x", "y", "z")], 1).astype(float)
    v = np.stack([s[k] for k in ("vx", "vy", "vz")], 1).astype(float)
    dense = s["rho"] > 1e-3                                  # start from everything above 1000 kg/m^3
    c0 = np.median(x[dense], 0)
    planet = dense & (((x - c0) ** 2).sum(1) < (1.5 * r_ref) ** 2)
    for _ in range(100):
        M = m * planet.sum()
        c, w = x[planet].mean(0), v[planet].mean(0)
        dx, dv = x - c, v - w
        r = np.sqrt((dx**2).sum(1))
        j = np.cross(dx, dv)
        Lp = m * j[planet].sum(0)
        axis = Lp / np.linalg.norm(Lp)
        R = r_ref * (M / m_ref) ** (1 / 3)
        om2 = (np.linalg.norm(Lp) / (k_moment * M * R * R)) ** 2 / (G * M / R**3)
        f = min(2.5 * om2 / (1 + (2.5 - 3.75 * k_moment) ** 2), 0.5)
        Req = R / (1 - f) ** (1 / 3)
        E = 0.5 * (dv**2).sum(1) - G * M / np.maximum(r, 0.1)
        jz = j @ axis
        rc = jz**2 / (G * M)
        esc = (E > 0) & (r > Req)
        new = ~esc & ((rc < Req) | (jz < 0) | (r < 0.9 * R))
        if (new == planet).all():
            break
        planet = new
    cls = np.where(esc, 2, np.where(planet, 0, 1)).astype("u1")
    e = np.sqrt(np.maximum(0, 1 + 2 * E * (j**2).sum(1) / (G * M) ** 2))
    a = -G * M / (2 * np.where(E < 0, E, -1e-9))
    disk = cls == 1
    info = dict(t_hours=s["t"], M_planet=M / M_EARTH, R_eq_km=Req * 1e3, flattening=f,
                disk_moons=m * disk.sum() / M_MOON, escaped_moons=m * (cls == 2).sum() / M_MOON,
                disk_periapsis_moons=m * ((E < 0) & (r > Req) & (a * (1 - e) > Req)).sum() / M_MOON,
                L_disk=float(m * jz[disk].sum()), n_disk=int(disk.sum()))
    if disk.any():
        info.update(disk_impactor_fraction=float((s["body"][disk] == 1).mean()),
                    disk_iron_fraction=float((s["mat"][disk] == 0).mean()))
    aR = 2.456 * R * (M / (4 / 3 * np.pi * R**3) / 3.34e-3) ** (1 / 3)   # Roche limit for lunar density, 3340 kg/m^3
    info["beyond_roche_moons"] = m * (disk & (rc > aR)).sum() / M_MOON
    return cls, info
