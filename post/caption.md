<!-- TIMING: do not post until at least 4 weeks after the upcoming non-spinning black hole remake. -->

I made my black hole spin.

At 99.8% of the maximum spin, gas can stably orbit almost five times closer to the hole than it can with no spin.

Every light path in the video is traced through Einstein's equations for a rotating black hole. I set the spin and the camera. The equations do the rest.

Here's how it's put together.

The spacetime. The Kerr metric. A spinning hole drags space around with it, faster the closer you get. The glowing lines illustrate that: markers held at a fixed distance, with no spin of their own, wound up by the hole.

The light. For each pixel, a C++ solver follows light backward from the camera until it hits gas, falls in or escapes.

The gas. A thin disk starting at the innermost stable orbit. Its color and brightness come from its heat, its speed and gravity. I softened the brightness. The streaks are artistic but move at the computed orbital speed, with time scaled for the video.

The check. The shadow's edge matches the exact Kerr solution to within one part in ten million of its width.

The flat side of the shadow comes purely from spin. Take the spin away and it's a perfect circle from every angle.

The crazy part: no game engine and no relativity library. Written in terms of 1/r, the main equations stay smooth right through the horizon.

If all you had was the shadow's outline, how would you tell a slower spin seen edge-on from a faster spin seen at an angle?

#BlackHoles #GeneralRelativity #Cpp #Simulation
