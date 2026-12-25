// Physical constants. Units: km, s, km^3/s^2. Every number has its source beside it.
#pragma once

namespace a13 {

// GM values: JPL DE421. Folkner, Williams & Boggs (2009), "The Planetary and Lunar Ephemeris
// DE 421", IPN Progress Report 42-178.
inline constexpr double kGmEarth = 398600.436233;
inline constexpr double kGmMoon = 4902.800076;
inline constexpr double kGmSun = 132712440040.944;

// Earth ellipsoid: WGS84 (NIMA TR8350.2, 3rd ed.).
inline constexpr double kEarthRadiusEq = 6378.137;
inline constexpr double kEarthFlattening = 1.0 / 298.257223563;

// Earth oblateness J2, rounded; used only when the optional J2 flag is set (sensitivity check).
// WGS84/EGM96 give 1.08263e-3 (NIMA TR8350.2).
inline constexpr double kEarthJ2 = 1.0826e-3;

// Moon mean radius: IAU WGCCRE report, Archinal et al. (2018), Celest. Mech. Dyn. Astr. 130:22.
inline constexpr double kMoonRadius = 1737.4;

// Apollo entry interface: 400,000 ft (exact feet-to-km conversion).
inline constexpr double kEntryAltitude = 121.92;

// Radius of the Moon's "neighbourhood": Laplace sphere of influence,
// a_moon * (GM_M / GM_E)^(2/5) with a_moon = 384400 km. It only sorts perigees into
// "near the Moon" and "back at Earth"; it never enters the dynamics.
inline constexpr double kMoonNeighbourhood = 66200.0;

}  // namespace a13
