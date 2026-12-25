I let an algorithm drive Monaco.

It knew two things: where the walls are and what the car can do. After 1,501 steps, it had taught itself the racing line.

The surprise: the shortest way around is terrible. It takes about 93 s, barely better than driving down the middle of the road (95.3 s). The fastest line takes 77.1 s.

Here's how it's put together.

The track. The real street layout and buildings from OpenStreetMap, with road widths from published descriptions.

The car. A 2026-style F1 model with published numbers for mass, power, downforce and tire grip. I froze them before the first lap and never tuned them.

The physics. The tires can only push so hard, and downforce raises that limit with speed. A forward and a backward pass find the highest speed the car can hold at every point.

The search. The solver nudges the whole line toward a faster lap, then repeats. The changing line in the video is its own saved steps.

The check. The real 2026 pole was 72.051 s, so my lap is 7% slower. Six different starting lines all finished within 0.06 s of each other.

Nobody told it the racing line. Entering wide and clipping the inside came out of the physics.

The crazy part: no game engine and no driving data. Even the renderer is my own C++ ray tracer. (Yachts, trees and window lights are scenery, and I opened up the tunnel so you can see the line.)

Which track should it drive next?

#Formula1 #Optimization #CPlusPlus #Simulation

Map data © OpenStreetMap contributors
