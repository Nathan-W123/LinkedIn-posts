# Sources and safe wording

Every page linked here was opened on 2026-12-26 through a fetch tool that returns extracts, so
check exact wording on the page before quoting it on screen. "Unconfirmed" means no opened page says it.

| Fact | Status | Source |
|---|---|---|
| A four-stroke cycle takes two crank turns (720°) | confirmed | [Univ. of Washington copy of a Windsor manual](https://courses.washington.edu/engr100/Section_Wei/engine/UofWindsorManual/Four%20Stroke%20Cycle%20Engines.htm), [Univ. of Florida, ch. 6](https://abe.ufl.edu/faculty/tburks/Presentations/ABE4171/Off-Road%20Chapter%206.pdf) |
| So one stroke in four pushes | follows from the cycle | same pages |
| The camshaft turns once per two crank turns | confirmed | [NASA Glenn](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/engine-mechanical-operation) |
| The flywheel's momentum helps squeeze the charge and return the piston | confirmed | Washington page above |
| A flywheel stores energy when torque is above average and holds speed changes within limits | confirmed | Florida page above |
| A four fires every 180° (180 x 4 / cylinders) | confirmed | Florida page above (formula) |
| 1-3-4-2 gives even 180° firing; 1 and 4 move together, 2 and 3 opposite | confirmed, by a parts maker's page only | [Firgelli](https://www.firgelliauto.com/blogs/mechanisms/four-cylinder-motor) |
| Inline fours almost all use a flat-plane crank (180° between throws) | confirmed | [Wikipedia, Flat-plane crank](https://en.wikipedia.org/wiki/Flat-plane_crank) |
| Exactly one cylinder is on its power stroke at any time in a four | computed (`check.py`); unconfirmed in print | 4 strokes of 180° = 720° |
| Burned gas reaches 2,500 K or more | confirmed | [LibreTexts, Engine Heat Transfer](https://eng.libretexts.org/Bookshelves/Aerospace_Engineering/Aircraft_Engine%3A_Design_and_Analysis/07%3A_Engine_Heat_Transfer/7.01%3A_Introduction) |
| Burned gas about 2,800 K for a chemically balanced mix | confirmed | [MIT 2.61, lecture 9](https://web.mit.edu/2.61/www/Lecture%20notes/Lec.%2009%20SI%20engine%20combustion%20I.pdf) |
| Pure aluminium melts at 660.3 °C (933.5 K) | confirmed | [Royal Society of Chemistry](https://periodic-table.rsc.org/element/13/aluminium) |
| Head, piston and valves cannot withstand burned-gas temperature; heat leaves through the walls to coolant and oil | confirmed | LibreTexts page above |
| Water circulates round the engine, picks up heat from the cylinders, gives it to the air | confirmed | [NASA, cooling](https://www.grc.nasa.gov/WWW/k-12/BGP/cooling.html) |
| Normal burning is a flame spreading from the spark; knock is the abnormal case | confirmed | [MIT 2.61, lecture 10](https://www.ocw.mit.edu/courses/2-61-internal-combustion-engines-spring-2017/35c1c5bbf304c0f41e1de0cec0b0ee85_MIT2_61S17_lec10.pdf) |
| Al-Si casting alloys start to melt near 555 °C, below pure aluminium | unconfirmed (from memory); keep off screen | none opened |
| Bike pedal comparison | our own analogy | none needed |

Wikipedia's "Firing order" and "Inline 4" pages could not be opened.

## Temperature claim
Model peak: about 2,610 K (2,340 °C). Aluminium: 933 K (660 °C).
The absolute ratio is about 2.8. The Celsius ratio (3.5) depends on where the scale puts zero, so
do not say "three times hotter".
- Say: "The fire peaks above 2,000 °C. Aluminium melts at 660."
- Or: "The fire is more than a thousand degrees hotter than what melts aluminium."
- The peak is brief. The metal does not reach it, partly because each burn is short and water carries the heat away.

## Common explanations that are wrong
| Do not say | Why | Say |
|---|---|---|
| "The fuel explodes" | It is a fast flame; explosion-like burning is knock, a fault | "burns fast", "the fire pushes" |
| "Four cylinders push all the time" | One is always on its power stroke, but net gas torque still dips below zero (model: -130 to 580 Nm) | "there is always one on its power stroke" |
| "Four cylinders make it smooth" | Smoother. The model's speed swing halves (0.53 to 0.27) at four times the power on the same flywheel; at equal total power it falls to 0.07. Inline fours also keep a shake at twice crank speed (textbook knowledge, unconfirmed here) | "much smoother", "evens out" |
| "The flywheel adds power" | It only stores and returns energy | "carries it through" |
| "Without a flywheel no engine can turn" | The other cylinders and rotating parts carry it too | "this one stops" |
| "Water stops the engine melting" as the only reason | Aluminium weakens, and oil film fails, well before melting | "water carries the heat away" |
| "The spark fires at the top" | It fires a little before (model: 20°) | "near the top" |
