# Sources
KTH = Askenfelt & Jansson, "From touch to string vibration", Five lectures on the acoustics of the piano.

## Numbers used
| What | Value | Model | Source |
|---|---|---|---|
| Layout of parts | figs 1, 2 | mirrored, player on the left | https://www.speech.kth.se/music/5_lectures/askenflt/timing.html , US6509517 fig. 1 https://patents.google.com/patent/US6509517 |
| Hammer to string at rest | 45-47 mm | 45.65 | KTH timing.html |
| Let-off distance | 1-3 mm | 1.8 (slow push) | KTH timing.html |
| Key speed, mezzo forte | 0.3-0.5 m/s | 0.43 | https://www.speech.kth.se/music/5_lectures/askenflt/motions.html |
| Hammer travel / key travel | about 5 | 5.4 | KTH motions.html |
| Hammer on string | about 2 ms | 2.5 | https://www.speech.kth.se/music/5_lectures/askenflt/measure.html |
| Jack leaves hammer before the hit | under 1 ms (forte) | 1.0 ms | KTH measure.html |
| Damper lifts before the hit | about 15 ms (forte) | 10.8 ms | KTH measure.html |
| Key let up to re-arm the jack | about a third | 35 % | KTH timing.html |
| Jack spring torque | 0.0042 N m | same | Hirschkorn thesis https://core.ac.uk/download/144141299.pdf |
| Bridge impedance | around 1000 kg/s at 100 Hz (upright) | 1000 flat | https://www.speech.kth.se/music/5_lectures/wogram/inputimp.html |

Assumed, not sourced: outlines, wood and felt masses, contact stiffness and damping, friction, repetition spring, key length (446 mm), radiation efficiency of the board, board modes. They were chosen so the regulation numbers above come out.

## Claims
(a) "Nothing pushes the hammer when it hits": TRUE. KTH timing.html: "The hammer, which now is free, continues towards the string." Wogram: "carried the rest of the way to the string by its momentum" https://www.speech.kth.se/music/5_lectures/wogram/
(b) Hammer about five times faster than the key: TRUE (approximate). KTH motions.html: "about five times higher than the key velocities". Model: 5.4 in travel, 4.2 in peak speed.
(c) Without the check the hammer hits again: TRUE as the reason for the part, SIMPLIFIED as "always". Early Pianos glossary: the check catches the hammer so it does not rebound against the string https://earlypianos.org/references/staticview/glossary . Smithsonian: it "inhibits the hammer ... from bouncing back to bob undesirably on the strings" https://www.govinfo.gov/content/pkg/GOVPUB-SI-PURL-gpo23127/pdf/GOVPUB-SI-PURL-gpo23127.pdf . Technicians on real double strikes https://my.ptg.org/discussion/very-rapid-double-double-strike-after-a-hard-keystroke . Model: a second hit in all 12 variants tried (touch, spring, leather) WITH the repetition lever (its spring throws the hammer back; only a graze at 0.2 m/s with weak springs and lossy leather); none in the 4 touches tried WITHOUT the lever (rebound about 8-13 mm).
(d) Without the repetition lever the key must come almost all the way up: TRUE, "almost" is right. US4879939, about uprights (no repetition lever): "the key must be fully released or very nearly so" https://patents.google.com/patent/US4879939 . Model: without the lever it plays again once the key is up about 70 %; with it, about 35 %.
(e) Bare string nearly silent, soundboard makes it loud: TRUE. "a string moving through air makes almost no sound" https://theorie.ikp.physik.tu-darmstadt.de/qcd/moore/ph224/notes/lecture27.pdf . Model estimate: 39 dB quieter. The board adds no energy; it moves more air.
(f) About 20 tons in total: TRUE. Yamaha: "The total tension on all strings measures around 20 tons" https://usa.yamaha.com/musical-instruments/pianos/explore/musical-instrument-guide/piano/manufacturing/manufacturing003.html . Wikipedia: over 20 tonnes-force for a concert grand https://en.wikipedia.org/wiki/Piano_acoustics

## How the bare-string level is worked out
Each partial is a thin cylinder (radius 0.5 mm) shaken sideways: power per metre = pi^2 rho w^3 a^4 U^2 / (4 c^2), derived from the sound field of an oscillating cylinder, three strings in phase. This is an upper estimate, because C4 string waves run slightly slower than sound. The board side rests on an assumed radiation efficiency (0.12 f/(f+1 kHz)), so read 39 dB as "roughly 30-50 dB".
