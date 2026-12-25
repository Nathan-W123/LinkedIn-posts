# Sources
| Key | Source | Used for |
|---|---|---|
| starossek2021 | Starossek & Starossek, J. Wind Eng. Ind. Aerodyn. 219 (2021) 104804, https://d-nb.info/1246818078/34 | half chord, mass, inertia, damping, 0.233 and 0.200 Hz, 18.8 m/s, Table 3 (twist-damping coefficient), 12.8 m/s check |
| amca2010 | "Time domain modeling of bridge deck flutter and applications", Mecanica Computacional, https://amcaonline.org.ar/ojs/index.php/mc/article/download/3040/2971 | Table 13 (all eight derivatives, Hamburg-Harburg water channel), Larsen's mass 8500 and inertia 177730 |
| aapt | AAPT, "Twin Views of the Tacoma Narrows Bridge Collapse", https://www.aapt.org/store/upload/tacoma_narrows2.pdf | 39 ft width, 8 ft girders, 14 then 12 twists a minute, 35 deg, vertical-wave counts |
| wsdot | WSDOT bridge history, https://wsdot.wa.gov/TNBHistory/bridges-since-1950.htm | spans, tower heights, 50 ft hangers, sag ratio 1:12 |
| structuremag | https://www.structuremag.org/article/tacoma-narrows-bridge-failure-1940/ and https://www.structuremag.org/article/revisiting-the-galloping-gertie/ | 232 ft sag; 36 to 38 cycles a minute |
| fishbone2024 | https://arxiv.org/pdf/2407.06710 | girder second moment of area 0.154 m^4 |
| irvine | https://www.vibrationdata.com/Tacoma.pdf | Strouhal 0.11 |
| jfm2022 | J. Fluid Mech. 949 (2022) A11, doi:10.1017/jfm.2022.748 | Strouhal 0.111; critical speed 8 to 9 m/s |
| liu_iawe | https://iawe.org/wp-content/uploads/2025/07/Z.W.Liu_.pdf | Larsen 1998 parameters; critical speed about 12.5 m/s |
| asce2022 | J. Bridge Eng., doi:10.1061/(ASCE)BE.1943-5592.0001858 | damping re-estimated at 1.15 % |
| matsumoto2003 | J. Wind Eng. Ind. Aerodyn. 91, 1547-1557 (abstract) | vertical bouncing may hold back the twist |
| billah1991 | Billah & Scanlan, Am. J. Phys. 59 (1991) 118-124, read only through https://arxiv.org/pdf/physics/0408101 and Wikipedia | not simple resonance; 1 Hz against 0.2 Hz |

## Where sources disagree
| Quantity | Used | Others |
|---|---|---|
| Mass per metre | 8,186 kg | 8,500 (Larsen); 7,198 deck only (arXiv 1508.03200) |
| Rotational inertia per metre | 202,400 kg m | 177,730 (Larsen). Starossek calls the literature inconclusive |
| Twist frequency | 0.20 Hz | 0.233 Hz in the first minutes |
| Damping | 0.54 % | 0.5 % (Larsen); 1.15 % (asce2022) |
| Twist-damping derivative | starossek2021 Table 3 | amca2010 Table 13, same laboratory, is mostly 10 to 30 % higher |
| Peak twist seen | 35 deg | 45 deg (HAER WA-99) |

The tables above are facts copied for calculation; the papers themselves are not redistributed. The primary 1949 Farquharson report was read only through the papers that quote it.
