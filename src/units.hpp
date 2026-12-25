// Code units, chosen so numbers stay near 1:
//   length 1e6 m (Mm), mass 1e24 kg, time 1000 s
//   => speed 1 km/s, specific energy 1 MJ/kg, density 1e6 kg/m^3, pressure 1 TPa
#pragma once
namespace units {
constexpr double G = 66.743;            // 6.6743e-11 m^3/kg/s^2, CODATA 2018
constexpr double M_EARTH = 5.9722;      // 1e24 kg, IAU/USNO Astronomical Almanac
constexpr double M_MOON = 0.07346;      // 1e24 kg, NASA Moon fact sheet
constexpr double HOUR = 3.6;            // 1000 s
constexpr double kgm3 = 1e-6;           // density: kg/m^3 -> code
constexpr double GPa = 1e-3;            // pressure: GPa -> code
}
