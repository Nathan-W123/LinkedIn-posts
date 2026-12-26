# Sources, line by line

Pages were read on 2026-12-26 through a tool that returns extracts, some from stored copies. Check exact wording before quoting.
"Earlier" means the support comes from `src/sources.md` and was not reopened for this file.

No spoken line was found false. Three are simplified: 8, 12 and 16.

| # | Spoken claim | Support | Source |
|---|---|---|---|
| 1 | A car engine is a fire in a tube | Fuel and air enter the cylinder; hot gas pushes the piston. "Tube" is plain wording. | [NASA Glenn, engine operation][nasa] |
| 2 | On its own, that works exactly once | Our reasoning: with no way to refill, there is nothing left to burn. No page says it. | none |
| 3, 4 | Plug, fuel and fire in a tube make a cannon | Our analogy. | none |
| 5 | The piston turns a crankshaft | "The force on the piston is transmitted by the piston rod to the crankshaft." The pedal is our analogy. | [NASA Glenn][nasa] |
| 6 | At the bottom, the push runs out | Geometry: at bottom dead center the rod and crank line up, so the push has no turning effect. Computed in `src/`; no page quoted. | none |
| 7 | A heavy flywheel keeps it going | It stores energy when torque is above average. It helps compress the charge, and its inertia helps push the piston back up. | [Univ. of Florida, ch. 6][uf], [Univ. of Washington][uw] |
| 8 | Spark again and nothing: it is full of burnt gas | Partial support: an engine "may misfire" when leftover burnt gas is high. No fire at all in a cylinder of only burnt gas is our reasoning. | [NPTEL, lecture 9][nptel] |
| 9 | Valves let burnt gas out, fresh air and fuel in | Exhaust is pushed out past one valve; fuel and air are drawn in past the other. | [NASA Glenn][nasa] |
| 10 | Open one too early and the fire walks out | Both valves are closed in the power stroke. The escape is our inference. Real exhaust valves open slightly before the bottom (textbook knowledge, unconfirmed here); "too early" still holds. | [Univ. of Washington][uw] |
| 11 | Bumps on a camshaft open the valves on time | "The bulge in the cam will cause the valve to open"; valves must be in step with the pistons. | [How a Car Works, camshaft][cam] |
| 12 | Four strokes take two turns | A cycle needs "two revolutions (720°) of the crankshaft." | [Univ. of Washington][uw] |
| 12 | A belt runs the camshaft at half speed | "Driven at half the speed of the crankshaft", by belt, chain or gears. Many cars use a chain. | [How a Car Works, camshaft][cam], [NASA Glenn][nasa] |
| 13 | Only one stroke in four pushes | Follows from the four strokes: one is the power stroke. | [NASA Glenn][nasa], [Univ. of Washington][uw] |
| 13 | It lurches | Torque is below average for most of the cycle. The driving lesson is our analogy. | [Univ. of Florida][uf] |
| 14 | Four tubes take turns; one fires as the last fades | Average firing gap is 180 x 4 / 4 = 180°. More cylinders give smoother power. | [Univ. of Florida][uf] |
| 14 (picture) | Firing order 1-3-4-2 | "A typical inline four-cylinder has a 1-3-4-2 firing sequence." Second and third sources agree. | [JEGS][jegs], [Rick's Free Auto Repair Advice][rick], [Firgelli][firg] (earlier) |
| 15 | The fire is hot enough to melt the metal around it | Burnt gas reaches 2,500 K or more, "far above" what the head and piston can resist; another page says up to 2,500 °C. Pure aluminum melts at 660.3 °C. | [LibreTexts][libre], [HowStuffWorks][hsw], [Royal Society of Chemistry][rsc] (earlier) |
| 16 | Water in the walls carries the heat away | Channels run through the block and head; water picks up heat from the cylinders. Oil takes some too, and real coolant is usually water mixed with antifreeze (general knowledge). | [How a Car Works, cooling][cool], [NASA, cooling][nasacool], [LibreTexts][libre] |
| 17 | Every part is there to get you to the next fire | Summary of the story, not a measured fact. | none |

Caption only: "above 2,000 °C" is supported by LibreTexts (2,500 K is about 2,230 °C) and HowStuffWorks. It is a brief peak in the gas, not the metal's temperature.

[nasa]: https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/engine-mechanical-operation
[uw]: https://courses.washington.edu/engr100/Section_Wei/engine/UofWindsorManual/Four%20Stroke%20Cycle%20Engines.htm
[uf]: https://abe.ufl.edu/faculty/tburks/Presentations/ABE4171/Off-Road%20Chapter%206.pdf
[nptel]: https://archive.nptel.ac.in/content/storage2/courses/112104033/lecture9/9_4.htm
[cam]: https://howacarworks.com/camshaft
[jegs]: https://www.jegs.com/tech-articles/engine-firing-order-explained/
[rick]: https://ricksfreeautorepairadvice.com/what-is-the-firing-order-for-a-4-cylinder-engine/
[firg]: https://www.firgelliauto.com/blogs/mechanisms/four-cylinder-motor
[libre]: https://eng.libretexts.org/Bookshelves/Aerospace_Engineering/Aircraft_Engine%3A_Design_and_Analysis/07%3A_Engine_Heat_Transfer/7.01%3A_Introduction
[hsw]: https://auto.howstuffworks.com/cooling-system5.htm
[rsc]: https://periodic-table.rsc.org/element/13/aluminium
[cool]: https://www.howacarworks.com/basics/how-an-engine-cooling-system-works
[nasacool]: https://www.grc.nasa.gov/WWW/k-12/BGP/cooling.html
