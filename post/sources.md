# Sources, line by line
All URLs were opened on 2026-12-26 through a page-reading tool (some from its stored copy). The script describes a grand piano; most uprights have no repetition lever.
"Model" = this project's simulation, see `src/sources.md`. It supports a claim but is not an outside source.

| # | Script line | Verdict | Evidence |
|---|---|---|---|
| 1 | At the moment a piano hammer hits its string, nothing is pushing it. | TRUE | "Just before (less than 1 ms) the impact on the string, the jack loses contact with the roller, and the hammer swings freely." https://www.speech.kth.se/music/5_lectures/askenflt/measure.html |
| 2 | If anything was, the note would die. | TRUE | A hammer left resting on the string "would damp the vibration away again". https://theorie.ikp.physik.tu-darmstadt.de/qcd/moore/ph224/notes/lecture27.pdf |
| 3 | Start with just a string. It slices through the air, so you barely hear it. | TRUE | Strings are "thin and slip easily through the air" and "make hardly any noise". https://www.phys.unsw.edu.au/jw/violintro.html (about violins, same physics); piano: https://theorie.ikp.physik.tu-darmstadt.de/qcd/moore/ph224/notes/lecture27.pdf |
| 4 | So let it shake a big sheet of wood: the soundboard. | TRUE | "It is the vibration of the soundboard which produces the sound." Same Darmstadt PDF. Wood (spruce) and the bridge: https://en.wikipedia.org/wiki/Piano |
| 5 | But your finger's too slow. All you get is a thud. | LOOSE | No source found for a finger tap. Slowness is only part of it: a fingertip is also soft and stays on the string, which damps it (Darmstadt PDF, on a hammer). A finger can also pluck a string and make a note. |
| 6 | So the key's a seesaw, throwing a hammer about five times faster than your finger. | TRUE, slightly simplified | "the hammer velocities are about five times higher than the key velocities" https://www.speech.kth.se/music/5_lectures/askenflt/motions.html . Key "comparable to a seesaw": https://en.wikipedia.org/wiki/Action_(piano) . The five times comes from all the levers together, not the key alone. |
| 7 | But the key keeps shoving. The hammer jams on the string and chokes it. | TRUE | With too little let-off, notes sound "pinched" or "even block". https://en.wikipedia.org/wiki/Piano_maintenance . Contact that continues damps the sound: https://en.wikipedia.org/wiki/Piano |
| 8 | So push it with an L-shaped piece, the jack. | TRUE | "the L-shaped jack" https://en.wikipedia.org/wiki/Action_(piano) . It "pushes the roller and accelerates the hammer" https://www.speech.kth.se/music/5_lectures/askenflt/timing.html |
| 9 | Just before the string, it hits a stop and slips out. | TRUE | The jack's arm meets the let-off button, "forcing jack 11 away of the knuckle 3". https://patents.google.com/patent/US6509517 . "It" is the jack; the stop is the let-off button. |
| 10 | The hammer flies the last millimeter or two alone, and the note rings. | TRUE | "The let-off distance is typically set between 1 and 3 mm"; the hammer "now is free". https://www.speech.kth.se/music/5_lectures/askenflt/timing.html . Model: 1.8 mm. |
| 11 | But press again quickly, and nothing. The jack's still out of place. | TRUE at this step | Without a repetition lever the key "must be fully released or very nearly so" before the jack drops back. https://patents.google.com/patent/US4879939 (about uprights). A finished grand does repeat quickly. |
| 12 | So a springy lever holds the hammer up, and the jack slips back under. | TRUE | The hammer rests on "the spring-supported repetition lever" https://www.speech.kth.se/music/5_lectures/askenflt/timing.html . The lever lifts the shank enough to "reset the long end of the jack back under the hammer knuckle" https://en.wikipedia.org/wiki/Action_(piano) |
| 13 | But that spring can kick the hammer back up, so it hits twice. | TRUE because of "can" | Technicians on a real double strike: "repetition spring may be too strong"; they also name the back check and low friction. https://my.ptg.org/discussion/very-rapid-double-double-strike-after-a-hard-keystroke (forum). Model agrees. |
| 14 | So a padded block catches it: the back check. | TRUE | It "prevents the hammer from flying up to strike the string again" https://mechse.illinois.edu/news/blogs/how-piano-works . Leather, "to catch the hammer": https://earlypianos.org/references/staticview/glossary |
| 15 | But let go, and the note won't stop. | TRUE at this step | True until a damper is added; the note would still fade by itself. In a real piano the top notes have no dampers and do ring on: https://markgoodwinpianos.co.uk/yamaha/top-register-no-dampers |
| 16 | So a felt damper drops on the string. | TRUE | "the damper will fall back onto the string, stop the vibration, and end the note" https://mechse.illinois.edu/news/blogs/how-piano-works . "a felt block called the damper" https://en.wikipedia.org/wiki/Action_(piano) |
| 17 | One press: throw, let go, catch, reset, hush. | TRUE | Order matches https://www.speech.kth.se/music/5_lectures/askenflt/timing.html . Reset and hush happen as the key comes back up. |
| 18 | What should we invent next? | No claim | |

## Suggested rewording
Line 5 (11 words, same as now): "But your finger's slow and soft. You only get a thud."

## Caption
Let-off distance: line 10. Two or three strings on most notes: https://en.wikipedia.org/wiki/Piano . Chosen shapes and weights: `src/sources.md`.
