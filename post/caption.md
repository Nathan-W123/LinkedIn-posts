I simulated Apollo 13's way home.

After the explosion, the crew fired the lunar lander's engine to get home sooner. I reran that burn 256 times with small errors. 19 runs came home safely. 102 missed Earth completely.

Here's how it's put together.

The data. Position and speed come from NASA's 1970 Mission Report, and the burns are the numbers radioed to the crew.

The physics. Earth, Moon and Sun all pull on the ship, solved in C++. Leave out the Sun and it comes in too steep.

The errors. Typically 1% in size and 1° in direction, exaggerated so you can see the spread. With errors ten times smaller, 160 of 256 get home. Gold is safe, blue skips or misses, red is too steep.

The check. From NASA's numbers 47 hours before the flyby, plus the course fix on the way, my ship passes the Moon at 238 to 271 km (95% range, from rounding in the report). The record says 254. The only thing I fitted is a 0.12 m/s trim to the return burn.

Aim matters far more than power. From my trimmed path, a burn 4% too strong or weak still works, but point it a quarter of a degree off in the worst direction and the ship misses Earth.

The crazy part: the real ship was missing too. NASA's report lists "no entry" after that burn. The crew made two later corrections, which my runs leave out.

For orbital mechanics people: would you correct early, when it's cheap, or wait for better tracking?

#Apollo13 #OrbitalMechanics #Aerospace #CPlusPlus
