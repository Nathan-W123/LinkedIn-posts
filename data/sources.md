# Constants and setup choices

No data was downloaded. Every number below is typed into the code or the run script. Checked 2026-12-25.
**yes** = read in the linked source. **calc** = recomputed here. **no** = not confirmed in a source.

## Constants

| Quantity | Value in the code | Source | Checked |
|---|---|---|---|
| Gravitational constant | 6.6743e-11 m³/kg/s² | [NIST CODATA](https://www.physics.nist.gov/cgi-bin/cuu/Value?bg) | yes |
| Earth mass | 5.9722e24 kg | [NASA Earth fact sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html?level=1) | yes |
| Moon mass | 7.346e22 kg | [NASA Moon fact sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/moonfact.html) | yes |
| Earth-Moon angular momentum (analyze.py) | 3.5e34 kg m²/s | [Canup 2014](https://pmc.ncbi.nlm.nih.gov/articles/PMC4128262) | yes |

## Tillotson equation of state

Source: [Reinhardt & Stadel 2017](https://arxiv.org/pdf/1701.08296), Table A1, eqs A1-A3. It credits Benz 1987 for iron and
Marinova 2011 for olivine; those two papers were not opened. The table labels ρ0 "[g]" and gives A and B without units; cgs is assumed.

| Parameter | Iron | Olivine | Checked |
|---|---|---|---|
| ρ0 (g/cm³) | 7.86 | 3.5 | yes |
| a, b | 0.5, 1.5 | 0.5, 1.4 | yes |
| A, B (erg/cm³) | 1.28e12, 1.05e12 | 1.31e12, 4.9e11 | yes |
| u0 (erg/g) | 9.5e10 | 5.5e12 | yes |
| u_iv, u_cv (erg/g) | 1.42e10, 8.45e10 | 4.5e10, 1.5e11 | yes |
| α, β | 5, 5 | 5, 5 | yes |
| Specific heat (J/kg/K) | 449 | 1000 | iron yes; olivine **no**, the paper gives none. A round choice |

α goes with the exponent linear in (ρ0/ρ - 1) and β with the squared one, as in eq. A2 (yes). Both are 5, so a swap would change nothing.
Negative pressure in stretched cold matter is set to zero, as in the paper (yes). The 0.5 km/s sound speed floor there is our choice.
**Our one change to the equations:** between u_iv and u_cv the cold-branch pressure is floored at zero *before* it is blended with the vapor pressure (eq. A3 blends it as is). Without this, thin gas just below u_cv got sound speeds of hundreds of km/s, because the cold branch tends to B - A = -80 GPa there. With the same start and settings it raised the 20,000-particle disk at hour 13 from 1.56 to 2.27 Moons and cut its iron share from 27% to 8%.

## Impact setup

| Choice | Value | Source | Checked |
|---|---|---|---|
| Impactor / total mass | 0.13 | [arXiv:1608.08959](https://arxiv.org/pdf/1608.08959) for "run119" | yes; our masses give 0.134 |
| Total mass | 1.025 Earth masses | same paper: 1.02; [arXiv:2311.00516](https://arxiv.org/pdf/2311.00516): 1.025 | yes |
| Target, impactor mass | 0.8875, 0.1375 | arXiv:2311.00516 Table 1 | yes |
| Impact angle | 46° | arXiv:1608.08959 | yes, but **see mismatch 1** |
| Impact speed | mutual escape speed | arXiv:1608.08959 | yes |
| Iron core share | 30% | both papers | yes |
| Warm start | 2000 K at the surface | [Canup 2004](https://www2.boulder.swri.edu/~robin/canup2004a.pdf) sec. 3.2 | yes |
| Viscosity | α 1.5, β 3 | Canup 2004 appendix A | yes |
| Softening, θ 0.7, CFL 0.5, 4 h settling | run script | our choices | tested in tests/ |

## Analysis

| Choice | Value | Source | Checked |
|---|---|---|---|
| Moment of inertia factor K | 0.335 | Canup 2004 sec. 3.3 | yes |
| Planet density | 5.5 g/cm³ in the paper; 4.90 in the code | Canup 2004 sec. 3.3 | yes, **mismatch 2** |
| Flattening formula | (5/2)(ω/ω_K)² / [1 + (5/2 - 15K/4)²] | [arXiv:1903.02525](https://arxiv.org/pdf/1903.02525) eq. 2 | yes; calc: gives 1/298.9 for today's Earth (measured 1/298.3) |
| Roche radius | 2.456 R (ρp/ρ)^(1/3), Moon density 3.34 g/cm³; 2.79 R here | Canup 2004 sec. 2: 2.456 R (ρp/ρ)^(1/3) | yes |
| Orbiting mass of successful impacts | 1.0 to 2.1 Moons | Canup 2004 Table 1: 1.04 to 2.14 ([revised preprint](https://www2.boulder.swri.edu/~robin/c03finalrev.pdf)) | yes; its conclusion says "maximum" masses are 1.5 to 2.1 |
| Particles needed for a converged satellite | at least 1e7 | [Kegerreis et al. 2022](https://arxiv.org/pdf/2210.01814) | yes; exact masses not fully converged even there |
| Wendland C2 kernel | 21/(16π), support 2h | [arXiv:2104.09016](https://arxiv.org/pdf/2104.09016) eq. 18 | yes, after rescaling h |

## Mismatches

1. **Angle of run119.** arXiv:1608.08959 says 46° (at contact); arXiv:2311.00516 Table 1 says 50.9° at 8.34 km/s without saying where on the path.
   Canup 2004 itself has no run numbers. Its closest described run has b = 0.73, which is 47°.
2. **Planet density.** classify() uses the settled target's own mean density, not 5.5. In the 20k sample this moves the final disk mass by 1%.
3. **Roche radius.** The often quoted 2.9 R belongs to a 5.5 g/cm³ planet; ours is 4.90 g/cm³, which gives 2.79 R.
4. **Angular momentum.** The sample starts with 1.32 L_EM. Canup's nearest run (b 0.73, 1.019 Earth masses) has 1.25.
5. **Equation of state.** Canup 2004 used M-ANEOS and run119 in arXiv:1608.08959 used CTH, not Tillotson. Agreement is not expected to be exact.
   For scale, that CTH run has 1.65 Moons in orbit, 8% iron, at 13 h (Table 7).

Not checked: the flattening formula in Canup, Ward & Cameron 2001 (eq. A3 was garbled in the extracted PDF text).
