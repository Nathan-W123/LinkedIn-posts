# Sources: what the narrator may say, and what to avoid

Every URL was opened on 26 Dec 2026. Pages were read through a fetch tool that returns extracts, so quotes are as that tool returned them; re-check a quote on the page before printing it publicly as a quotation. "Model" = our own arithmetic in engine.py, not a source. Nothing here says inventors met these problems in this order.

Strength: A = NASA / university / engineer; B = Wikipedia or college notes, used where A pages are silent.

## 1. Thrust comes from throwing air back
- NASA: every propulsion system accelerates a working fluid, and the reaction pushes on the system (Newton's third law); for a turbine engine most of that fluid is surrounding air. https://nasa.gov/aeronautics/aeronautics-stem/bga/turbine-propulsion (A)
- "Because the exit velocity is greater than the free stream velocity, thrust is created." https://www.grc.nasa.gov/WWW//K-12/airplane/turbth.html (A)
- **SAY:** "Throw air backward, and you get pushed forward."
- **AVOID:** "the exhaust pushes against the air behind it"; "the fire pushes the plane".

## 2. Open tube: fire goes out both ends, no net push
- No page found that says this. It is symmetry plus #1: equal gas out of each end gives equal and opposite pushes. Model: net thrust 0.
- **SAY:** "Light a fire in an open tube, and it blows out of both ends. So the tube goes nowhere."
- **AVOID:** "this is how the first jet engines failed"; "no thrust is possible without a compressor" (ramjets and pulsejets exist). Say it only of THIS tube, standing still.

## 3. The compressor
- "All jet engines have a compressor to increase the pressure of the incoming air." "Air heats up as it passes through the compressor." https://www.nasa.gov/aeronautics/aeronautics-stem/bga/compressor-thermodynamics/ (A)
- "The compressor acts like many rows of airfoils, with each row producing a small jump in pressure." https://www.grc.nasa.gov/WWW//K-12/airplane/turbth.html (A)
- **SAY:** "Spinning blades at the front cram air in." / "Each row squeezes the air a little more." / "That's the compressor."
- **AVOID:** "one row can do it"; any "40 times" claim unless we say it is for an engine like ours. (Model: 40.) "All jet engines need one" is NASA's wording but skips ramjets, so do not repeat it.

## 4. Why the hot gas goes backward: pressure, not a valve
- Burner pressure "remains nearly constant during burning, decreasing by only 1 to 2 per cent". So burning does NOT build pressure above the compressor's delivery pressure. https://www.grc.nasa.gov/WWW/K-12/airplane/burnth.html (A)
- Pressure falls across the turbine: "Since the turbine extracts energy from the flow, the pressure decreases across the turbine." https://www.grc.nasa.gov/www/K-12/airplane/powturb.html (A)
- When a compressor stalls badly, delivery pressure drops, "which can lead to flow reversal". https://en.wikipedia.org/wiki/Axial-flow (B). NASA TM-82792 models flow through the compressor reversing, with burner gas then at the compressor's inlet station. https://ntrs.nasa.gov/api/citations/19820013321/downloads/19820013321.pdf (A)
- **SAY:** "Now the highest pressure is in front of the fire. So the easy way out is the back."
- **AVOID:** "the compressor blocks the front", "a one-way door", "gas can never come forward" (in a surge it does), "the explosion pushes the gas out". The burning is steady, not an explosion.

## 5. Stators
- "The stator removes swirl from the flow", and turns that swirl energy into a higher static pressure; it "cannot add any net energy". The rotor adds the swirl. https://web.mit.edu/16.unified/www/SPRING/propulsion/notes/node92.html (A)
- The fixed rows keep the flow from spiraling around the axis. https://www.grc.nasa.gov/WWW/k-12/airplane/caxial.html (A)
- **SAY:** "The spinning blades leave the air twisting. So between them go blades that stand still. They straighten the air, and turn that twist into pressure."
- **AVOID:** "stators add energy"; "stators push the air back". "Straighten" is fair shorthand; middle rows leave some swirl on purpose, so avoid "perfectly straight".

## 6. Turbine drives the compressor through a shaft
- "The turbines are linked by a shaft to turn the blades in the compressor." https://www.grc.nasa.gov/WWW/K-12/UEET/StudentSite/engines.html (A)
- Turbine rotor works by taking swirl OUT of the flow; the vane in front adds the swirl. https://web.mit.edu/16.unified/www/SPRING/propulsion/notes/node94.html (A)
- **SAY:** "Put a second set of blades in the hot exhaust, joined to the first by a shaft. The exhaust spins them, and they spin the compressor. That's the turbine."
- **AVOID:** "it runs itself for free" / "perpetual" (fuel pays; a starter gets it going); "the exhaust is just waste gas".
- Coast-down with no turbine is from our model (sources agree the turbine is what supplies the power, none gives a time).

## 7. Combustor liner
- Air reaches the combustion chamber at "about 150 meters/sec"; "about 15-20% of air is introduced around the jet of fuel in primary zone"; the flame tube (combustion liner) meters the airflow; swirlers make a low-pressure zone so hot products recirculate; dilution air then cools the gas. https://www.acsce.edu.in/acsce/wp-content/uploads/2020/03/GTT-Module-I.pdf (B, college notes)
- Second set of notes agrees: up to 150 m/s; kerosene burns at a few m/s; about 20% enters by the snout and about another 20% through secondary holes into the primary zone; about a third of the REST is for dilution. https://dsengg.ac.in/uploads/programmes/B_E_-_Aeronautical_Engineering/library/pdfs/Aero__II_Yr_IV_Sem_II_Unit_Prop_I_1781258509_8208.pdf (B)
- "swirl produces low velocity regions and central recirculation of hot gases back towards the entrance." Georgia Tech. https://seitzman.gatech.edu/classes/ae4451/combustors.pdf (A)
- Flame is "stabilized by a recirculating flow generated by a set of jets"; the primary zone is near the ideal fuel mix. MIT. https://ocw.mit.edu/courses/16-50-introduction-to-propulsion-systems-spring-2012/5c689f5ff54de26a8d26d135ae18f05f_MIT16_50S12_lec34.pdf (A)
- "an inner liner ... often perforated". NASA. https://www.grc.nasa.gov/WWW/k-12/BGP/burner.html (A)
- The diffuser slows the compressor's air. https://en.wikipedia.org/wiki/Combustor (B)
- **SAY:** "Now the air comes in so fast it blows the flame out. So put the fire inside a can full of holes. Only some of the air goes in where the fire starts, and it swirls round in a calm pocket." / "The rest slips in further down."
- **AVOID:** "only 20% of the air is used" (all core air ends up in the hot gas or as cooling; about 20 to 40% reaches the primary zone, by source); "no wind inside" (it is turbulent, just slower and turning back on itself); "the can slows ALL the air" (the diffuser does that). NPTEL's "2 to 4 m/s" laminar flame speed seems too high (about 0.4 m/s cold is usual), so say only "far faster than flame can travel".

## 8. Gas hotter than the blade's melting point
- Rolls-Royce engineer Neil D'Souza: gas "at about 1600 degrees as they enter the turbine"; blade alloys' melting point "typically about 12-1400 degrees"; cooling air "about 7-800 degrees"; tiny holes drilled in the blade surface. (Celsius.) https://www.thenakedscientists.com/articles/interviews/how-do-you-stop-jet-engine-melting (A)
- Turbine temperatures "soar to above the melting point of the turbine components"; blades need "a ceramic layer and an air cooling system to prevent them from melting". Cambridge. https://www.cam.ac.uk/research/features/engineering-atoms-inside-the-jet-engine-the-great-british-take-off (A)
- Modern gas turbines "are fired at temperatures in excess of the material melting temperature limits". US DOE/NETL. https://www.netl.doe.gov/File%20Library/Research/Coal/energy%20systems/turbines/handbook/4-2-1.pdf (A)
- Our model at take-off: gas ENTERING the turbine 1900 K = 1627 C; cooling air 618 C. A moving blade feels less than that, because it runs with the swirling gas: about 1300 C on average and 1410 C at the hottest band, still at or above the 1200 to 1400 C melting range. So say it of "the gas coming in", not of the blade's skin.
- **SAY:** "The gas is hotter than the melting point of the metal." With a number: "about sixteen hundred degrees. The blades melt at about thirteen hundred." (add "Celsius" once)
- **AVOID:** "twice the melting point"; "as hot as the sun's surface" (Cambridge says about a THIRD); "every blade" (it is the first turbine rows); "at all times" (it is at high power); "the blades are as hot as the gas". Uncooled metal softens and creeps long before it melts, so "glow and sag" is right, "drip" is not.

## 9. Film cooling, and where the cool air comes from
- "Film cooling is the practice of bleeding internal cooling flows onto the exterior skin"; the air is "a portion of the compressor discharge air"; blades use serpentine passages and trailing-edge ejection; 20 to 30% of compressed air cools the high-pressure turbine (in that land-based chapter; aero engines vary). NETL link in #8. (A)
- Cooling air is put into the boundary layer over the blade, lowering the gas temperature the surface feels; effect fades downstream of each row of holes. MIT. https://ocw.mit.edu/courses/16-50-introduction-to-propulsion-systems-spring-2012/8cc2d8440e0e521a7398b1b0b6533199_MIT16_50S12_lec30.pdf (A)
- "the cooling air temperature is the compressor discharge temperature." MIT. https://ocw.mit.edu/courses/16-50-introduction-to-propulsion-systems-spring-2012/42237291b6fe3a5ec7122058e72e8c97_MIT16_50S12_lec29.pdf (A)
- **SAY:** "So the blades are hollow. Cooler air, taken from the compressor, runs up inside and leaks out through tiny holes. It wraps each blade in a thin film." / fun fact: "And that cooling air is itself hundreds of degrees." (model 618 C, engineer says 700 to 800 C)
- **AVOID:** "cold air" (say "cooler"); "an ice-cold blanket"; "the film alone does it" (inside cooling plus a ceramic coat also matter); "the gas never touches the blade".

## 10. The fan makes most of the thrust
- "In such engines, the fan produces most of the thrust, while the core contributes less." "Modern high-bypass turbofans typically have BPR values of about 8 to 12". Embry-Riddle. https://eaglepubs.erau.edu/introductiontoaerospaceflightvehicles/chapter/introduction-to-propulsion-systems/ (A)
- "The ratio of the air that goes around the engine to the air that goes through the core is called the bypass ratio." https://www.grc.nasa.gov/www/K-12/airplane/aturbf.html (A)
- **SAY:** "Most of the air never goes near the fire." / "Most of the push comes from the fan." / "about ten parts go round for every one through the middle" (this engine; typical 8 to 12)
- **AVOID:** a fixed "80%" or "90%". No good page opened gives one, Wikipedia's Turbofan page says 30 to 70% across ALL turbofans. Our model gives 83% by the air that goes round, for this engine, standing still at take-off power only. Also avoid "the core does nothing": it powers the fan.

## 11. Slow, big jet = less fuel, less noise
- Propulsive efficiency "increases as the velocity increment across the engine decreases". Stanford AA283. https://web.stanford.edu/~cantwell/AA283_Course_Material/AA283_Lectures/AA283_Chapter_05_Turbofan_cycle_Brian_J_Cantwell_2024.pdf (A)
- "a turbofan is very fuel efficient". NASA, aturbf link in #10. (A)
- "The most successful way to reduce jet noise is to reduce the velocity of the jet." NASA review. https://ntrs.nasa.gov/api/citations/20210021068/downloads/ASA_JetNoiseReview_HendersonHuff_NASA_Final2.pdf (A)
- **SAY:** "Push a lot of air gently, instead of a little air hard. Same push, less fuel, less noise."
- **AVOID:** "the fan silences the engine"; "cold air muffles the jet" as the main reason (it is mostly the lower speed); "free thrust".

## 12. Two shafts, one inside the other; the back turbine drives the fan
- "The fan shaft passes through the core shaft". "two spool" engine; "fan and fan turbine ... connected to an additional shaft". NASA aturbf link in #10. (A)
- "Turbofan and turboprop engines usually employ a separate turbine and shaft to power the fan". https://www.grc.nasa.gov/www/K-12/airplane/powturb.html (A)
- The fan sits on the low-pressure spool, which runs slower to keep the big fan's tips within limits. https://en.wikipedia.org/wiki/Turbofan (B)
- **SAY:** "A second turbine, further back, spins a second shaft that runs right through the first. On its front end: a huge fan."
- **AVOID:** "all jet engines have two shafts" (some have three, some use a gearbox); "the shafts spin opposite ways" (true of some; ours turn the same way).

## Caption must admit
Fewer, larger blades and rows than a real engine; motion slowed; housings cut open; generic design, not a product.
