# Sources (pages actually opened, 26 Dec 2026; quotes come through a page-reading tool, so re-read before printing one word for word)

| Claim | Source |
|---|---|
| The going train passes the mainspring's force to the escapement and steps its slow turn up to faster wheels | https://en.wikipedia.org/wiki/Wheel_train |
| Centre wheel: 1 turn an hour. Fourth wheel: 1 turn a minute (so the ratio between them is 60; the page does not state "60", it follows) | https://en.wikipedia.org/wiki/Wheel_train and https://wornandwound.com/watchmakers-bench-what-makes-it-tick-part-1-the-wheel-train/ |
| Motion work: "12-to-1 reduction gear train" from minute hand to hour hand | https://en.wikipedia.org/wiki/Wheel_train |
| "Without the pallet fork in place, the train would spin freely." | https://wornandwound.com/watchmakers-bench-what-makes-it-tick-part-2-the-escapement/ |
| The escapement is there to control how fast the mainspring's energy is released | https://ciechanow.ski/page/5/ (the "Mechanical Watch" article) |
| A loose mainspring can release suddenly and injure someone | https://en.wikipedia.org/wiki/Mainspring |
| Real barrels: about 1 turn in 8 h, about 5 turns for 40 h (ours: 1 turn in 7 h, 7.2 turns, 50 h) | https://en.wikipedia.org/wiki/Mainspring |
| Tick = three sounds: (1) impulse pin hits the fork, (2) escape tooth hits the impulse face of the stone, (3) loudest, tooth drops onto the locking face | https://www.witschi.com/wp-content/uploads/firmwares/o0kUcAHH/20250717_witschi_testing-methods-for-mechanical-watches_en.pdf |
| "The sound itself is created when the escape wheel tooth smashes into the face of either the entry or exit pallet stone." | https://www.fratellowatches.com/you-asked-us-why-do-watches-tick/ |
| Every beat gives the balance an impulse, two per full swing; escape wheel normally has 15 steel teeth; lock is held by draw; balance swings free most of the time | https://en.wikipedia.org/wiki/Lever_escapement |
| Balance + hairspring: same period whatever the swing, in the ideal case; the escapement is the biggest disturber in practice | https://watchesbysjx.com/2025/12/in-depth-isochronism.html |
| 5 beats a second = 18,000 an hour, the usual rate before the 1970s | https://en.wikipedia.org/wiki/Balance_wheel |
| Swing: about 270 degrees to each side of rest | https://en.wikipedia.org/wiki/Balance_wheel |
| Swing: typically 270-310 degrees fully wound | https://www.witschi.com/wp-content/uploads/firmwares/o0kUcAHH/20250717_witschi_testing-methods-for-mechanical-watches_en.pdf |
| Jewels are synthetic ruby or sapphire (corundum); friction on steel 0.10-0.15 against 0.35 for brass; a fully jewelled simple watch has 17 | https://en.wikipedia.org/wiki/Jewel_bearing |
| Jewels cut friction and hardly wear | https://monochrome-watches.com/technical-perspective-jewel-bearings-watch-movement-rubies/ |

## Common explanations that are wrong or too simple
- "One tick is one click." It is three sounds in about 13 ms (our model: 94.2, 99.2 and 106.8 ms). The last is the loudest.
- "The swing is 285 degrees." That is each side of rest; end to end it is about 570.
- "The fork pushes the balance at the end of its swing." The push comes in the middle, where the balance moves fastest, over about 50 degrees.
- "The hairspring makes every swing take exactly the same time." Nearly. Our model gives 0.003% (about 3 s a day) between 218 and 285 degrees, but it leaves out gravity, temperature and an imperfect spring, so a real watch is worse. Say "almost the same time".
- "18,000 an hour is how watches run." It is the classic rate; many modern ones run at 21,600 or 28,800. Say "this one ticks five times a second".
- "One tick = one tooth." A tooth takes two ticks to pass.
- "Jewels are there for value." They are cheap synthetic bearings.
- "The spring would empty in a blink without the escapement." True of the bare spring (our model 0.03 s). With the train attached it takes tens of seconds (below). No page we opened gives a time for this; the numbers are ours.

## Numbers from our model, not from a source
- Bare spring released: 29 ms (steel strip 0.10 x 1.1 x 330 mm, light damping, inner end held).
- Train with no fork: 28 s to run down; 19-54 s when oil and air drag are changed about 3x each way. Say "in under a minute". The escape wheel tops 70,000 rpm in the model; this depends on the drag guess, so do not quote it.
- Balance with no push: swing falls to half in 24 s, stops in about 80 s. This follows from the quality factor we assumed (about 290), it is not a prediction.
