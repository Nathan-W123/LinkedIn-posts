# Fact check, line by line

Checked 26 Dec 2026 against audio/story.json. Line numbers start at 0.
**[R]** = page fetched again for this check. The fetch tool returns extracts, some from stored copies, so read the page before quoting it in public. Links without [R] were opened by the engine modeller (src/sources.md) and not opened again here.
**Model** = our own arithmetic in src/engine.py (take-off power, standing still). It is not an outside source.
This is the logic of the machine, not its history.

**Result: nothing false. No line has to change.** Lines marked "with limits" are fair in speech; the limit is given.

| # | Line | Verdict | Support | Links |
|---|---|---|---|---|
| Headline | Why don't jet engines melt? | True as a question | Gas entering the turbine is above the blade alloy's melting point (line 10). | A, B, C |
| 0 | The fire in this engine could melt the engine's own blades. | True with limits | "Could" means without cooling, at high power. Gas about 1600 C, alloys melt at about 1200 to 1400 C. Model: 1627 C gas entering the turbine. Real blades would soften and stretch before melting. | A, B, C |
| 1 | So why doesn't it? | Question | Answered by lines 11 to 13. | |
| 2 | Start with a fire in a tube. It blows out both ends, so you go nowhere. | True with limits | Our reasoning, no page says it directly: equal gas out of each end gives equal and opposite pushes. Only for this open tube standing still. Ramjets and pulsejets work without a compressor. | D (thrust comes from throwing gas back) |
| 3 | So put spinning blades at the front, to cram air in. That's the compressor. | True | The compressor raises the pressure of the incoming air, one row at a time. | E, F |
| 4 | Now the easy way out is the back. | True with limits | While the compressor turns, pressure is high at its exit and falls through the engine to the back. In a bad stall the flow can reverse. | F, G, H |
| 5 | But nothing is turning those blades. They slow down, and the fire creeps forward. | True with limits | The turbine is what powers the compressor, so without it the blades run down. If delivery pressure drops, flow can reverse, and a NASA study models burner gas reaching the compressor inlet. The slow creep in the picture is our illustration. The model says a real rotor would lose half its speed in about 0.4 s. | I, H, J |
| 6 | So put a turbine in the exhaust, and join the two with a shaft. | True | "The turbines are linked by a shaft to turn the blades in the compressor." | I |
| 7 | Now the fire drives its own compressor. | True with limits | The hot gas turns the turbine, which turns the compressor. A starter gets it going and fuel keeps it going. | I, G |
| 8 | But now the air rushes in so fast, it blows the fire out. | True | Air can reach the chamber at 150 m/s (500 ft/s), and a flame there "would be blown away". Kerosene flame speed: only a few m/s. Model: 123 m/s of air against a flame speed of about 6. | K [R], L [R] |
| 9 | So widen the path to slow the air, and shelter the flame in a can full of holes. | True | Both parts are needed. The diffuser slows the air, but at about 80 ft/s a flame would still blow away. The flame tube lets the air in by stages and makes a calmer, turning-back pocket. Model: diffuser 123 to 49 m/s. | K [R], L [R], M [R], N [R] |
| 10 | But now the gas is hotter than the melting point of the turbine blades. | True with limits | True of gas ENTERING the turbine at high power. See "Four key claims". It does not say the blades are that hot. | A [R], C [R], O [R], W [R] |
| 11 | So make them hollow. | True | Cooling passages are cast inside the blades. Applies to the hottest, first rows. | A [R] |
| 12 | Cooler air from the compressor runs inside, and leaks out through tiny holes. | True | Air is taken from the compressor's exit, runs through the blade and leaves by tiny drilled holes. | A [R], C [R], P [R] |
| 13 | It wraps each blade in a thin film that helps hold back the heat. | True with limits | This is film cooling. "Helps" is right: inside cooling and a ceramic coat also do much of the work, and the film thins out behind each row of holes. "Each blade" means each cooled blade. | A [R], C [R], Q |
| 14 | And that cooler air? Still hotter than your oven. | True with limits | 700 to 800 C by an engineer, 618 C in our model, at high power. Most home ovens stop at 550 F (288 C). | A [R], P [R], R [R] |
| 15 | But a thin, fast jet is loud, and it wastes fuel. | True | The best way to cut jet noise is to slow the jet. Speeding a little air up a lot costs more energy for the same push. "Wastes" means compared with a big slow jet. | S [R], T [R] |
| 16 | So put a second turbine behind the first, on its own shaft. That one spins a huge fan. | True with limits | Turbofans "usually" have a separate turbine and shaft for the fan, running through the core shaft. Some have a gearbox or a third shaft. The line describes this engine. | G [R], U [R] |
| 17 | On an airliner, most of the push comes from air that never goes near the fire. | True with limits | Modern high-bypass engines only: "the fan produces most of the thrust". Model: 83% from air that goes round. "Airliner" here means a jet airliner. | V [R], U [R] |
| 18 | And that's it. You made a jet engine. | No factual claim | The viewer has followed every part in this video. A real engine also needs a starter, fuel system, bearings and controls, which the video leaves out. | none needed |

## Four key claims, opened again

**1. Gas above the blade alloy's melting point: TRUE at high power.**
- Alloy: CMSX-4, a nickel single-crystal alloy used for turbine blades. Starts to melt at 1320 C (solidus), fully liquid at 1382 C (liquidus). These are values a paper on the alloy assumed for its work (W). Another lab measured first melting of as-cast CMSX-4 at about 1307 C (O).
- Gas: "about 1600 degrees as they enter the turbine", against alloys that melt at "typically about 12-1400 degrees" (Rolls-Royce engineer, A).
- US Department of Energy handbook: fired "at temperatures in excess of the material melting temperature limits" (C).
- Limit: a moving blade feels less than the incoming gas. Our model gives about 1300 C on average and 1410 C at its hottest. So never say the blade itself is at 1600 C.

**2. Film cooling and the cooling air's temperature: TRUE.**
- Film cooling is "bleeding internal cooling flows onto the exterior skin" (C). The air leaves through tiny drilled holes and forms a film (A).
- "The cooling air temperature is the compressor discharge temperature" (MIT, P). About 700 to 800 C (A); 618 C in our model.
- A ceramic coat about a quarter of a millimetre thick also helps (A).

**3. The fan makes most of the thrust: TRUE for modern jet airliners.**
- "In such engines, the fan produces most of the thrust, while the core contributes less." Bypass ratios of about 8 to 12 are typical (V).
- Do not say "all turbofans": Wikipedia gives bypass air 30 to 70% of thrust across all types, low-bypass military ones included. https://en.wikipedia.org/wiki/Turbofan [R]
- NASA's page says only "some" from each (U), so V is the source for "most".

**4. Flame blow-out, diffuser, liner: TRUE.**
- Up to 150 m/s at the chamber entrance; "any flame obtained in these conditions would be blown away"; the air is first slowed, then a flame tube shares it out (K).
- A second set of notes agrees: 500 ft/s in, about 80 ft/s after slowing, and still too fast without shelter (L).
- "The purpose of the diffuser is to slow the high-speed, highly compressed, air from the compressor" (M). Swirl sends hot gas back toward the entrance to hold the flame (N).
- K, L and M are college notes, a hobby blog and Wikipedia. They agree with each other and with the model. N, a university course, supports the flame-holding part.

## Equations on screen (line 15): both RIGHT, for an engine standing still

- **push = air × speed.** NASA: thrust = (mass flow × speed) out, minus (mass flow × speed) in (F [R]). Standing still, the second part is zero. "Air" is kilograms per second and "speed" is the jet's speed. It ignores the small mass of fuel and any leftover pressure at the nozzle.
- **energy = ½ × air × speed².** Ordinary kinetic energy. With air in kilograms per second, this is energy per second, given to the jet. It is not the fuel burned.
- Why it explains the fan: four times the air at half the speed gives twice the push for the same energy. For the same push, twice the air at half the speed needs half the energy.
- In flight, push = air × (jet speed − flight speed). The conclusion stays the same (T).
- Print the ½ and the ² clearly. "speed²" must apply to speed only.

## Links

- A https://www.thenakedscientists.com/articles/interviews/how-do-you-stop-jet-engine-melting [R]
- B https://www.cam.ac.uk/research/features/engineering-atoms-inside-the-jet-engine-the-great-british-take-off
- C https://www.netl.doe.gov/File%20Library/Research/Coal/energy%20systems/turbines/handbook/4-2-1.pdf [R]
- D https://nasa.gov/aeronautics/aeronautics-stem/bga/turbine-propulsion
- E https://www.nasa.gov/aeronautics/aeronautics-stem/bga/compressor-thermodynamics/
- F https://www.grc.nasa.gov/WWW//K-12/airplane/turbth.html [R, thrust equation]
- G https://www.grc.nasa.gov/www/K-12/airplane/powturb.html [R]
- H https://en.wikipedia.org/wiki/Axial-flow
- I https://www.grc.nasa.gov/WWW/K-12/UEET/StudentSite/engines.html
- J https://ntrs.nasa.gov/api/citations/19820013321/downloads/19820013321.pdf
- K https://dsengg.ac.in/uploads/programmes/B_E_-_Aeronautical_Engineering/library/pdfs/Aero__II_Yr_IV_Sem_II_Unit_Prop_I_1781258509_8208.pdf [R]
- L https://aeromodelbasic.blogspot.com/2011/12/apportioning-airflow-combustion-process.html?m=0 [R]
- M https://en.wikipedia.org/wiki/Combustor [R]
- N https://seitzman.gatech.edu/classes/ae4451/combustors.pdf [R]
- O https://www.tms.org/superalloys/10.7449/2012/Superalloys_2012_301_310.pdf [R]
- P https://ocw.mit.edu/courses/16-50-introduction-to-propulsion-systems-spring-2012/42237291b6fe3a5ec7122058e72e8c97_MIT16_50S12_lec29.pdf [R]
- Q https://ocw.mit.edu/courses/16-50-introduction-to-propulsion-systems-spring-2012/8cc2d8440e0e521a7398b1b0b6533199_MIT16_50S12_lec30.pdf
- R https://products.geappliances.com/appliance/gea-support-search-content?contentId=18501 [R]
- S https://ntrs.nasa.gov/api/citations/20210021068/downloads/ASA_JetNoiseReview_HendersonHuff_NASA_Final2.pdf [R]
- T https://ocw.tudelft.nl/course-readings/3-2-2-optional-the-jet-equation/ [R]
- U https://www.grc.nasa.gov/www/K-12/airplane/aturbf.html [R]
- V https://eaglepubs.erau.edu/introductiontoaerospaceflightvehicles/chapter/introduction-to-propulsion-systems/ [R]
- W https://link.springer.com/article/10.1007/s11663-018-1347-z [R]
