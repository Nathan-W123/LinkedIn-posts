# Sources, line by line (opened 26 Dec 2026)

Web pages were read through a text extractor, so rely on the facts, not the wording. The manual [J] was downloaded and its text read directly.
"Inference" = follows from the sources, but no page says it outright.

- [H] https://home.howstuffworks.com/sewing-machine.htm
- [W] https://weallsew.com/troubleshooting-for-skipping-stitches/
- [S] https://sewingmachineman.substack.com/p/how-does-a-sewing-machine-make-a
- [T] https://sewingmachineman.substack.com/p/sewing-machine-timing
- [J] https://www.juki.co.jp/industrial_j/download_j/manual_j/ddl8700a7/menu/pdf/instruction_eg.pdf (spec table; section 23, page 16)
- [B] https://www.manualslib.com/manual/915433/Brother-S-710a.html?page=75
- [B2] https://www.manualslib.com/manual/915433/Brother-S-710a.html?page=55
- [P1] https://patents.google.com/patent/US2830550A/en
- [P2] https://patents.google.com/patent/US6047653
- [L] https://en.wikipedia.org/wiki/Lockstitch
- [F] https://en.wikipedia.org/wiki/Feed_dog
- [D] https://sewguide.com/fabric-not-moving-adjust-feed-dogs/
- [C] https://sailrite.com/Comparing-Sewing-Machine-Feeding-Mechanisms
- [O] https://en.wikipedia.org/wiki/Bobbin_driver

## Script

| Line | Claim | Number | Source | Confidence |
|---|---|---|---|---|
| 1 | The needle goes down and back up; the thread stays in the cloth | - | [H] [L] | high |
| 2 | By hand, the whole needle goes through with its thread | - | [H] | high |
| 3 | A machine needle only goes partway through, so a hole at the back end never gets through | - | [H] for partway; the rest is inference | high |
| 4 | A machine needle's hole is at the tip | just behind the point | [H] | high |
| 5 | With nothing to catch it, the thread comes back out | - | Inference; [J] says a hook too far from the needle skips stitches | medium-high |
| 6 | As the needle starts to rise, the cloth holds the thread back and a loop bulges | hook set at 1.8 mm of rise (2.2 mm on one version) | [W]: thread is caught between needle and fabric on the hook side. [S] [P1]: loop forms as the needle starts up. [B]: number | high |
| 7 | A spinning hook grabs the loop | - | [P1] [S] [L] | high for rotary hooks; some machines swing the hook back and forth [O] |
| 8 | Let go with nothing in the loop, it slips out | - | Inference | medium-high. A chain-stitch machine avoids it by holding the loop for the next stitch, but this line is about letting go |
| 9 | A second thread, on a spool called the bobbin | - | [H] [L] [S] | high |
| 10 | The hook takes the loop right around the bobbin | once per stitch | [P1]: one side of the loop goes over the bobbin case, the other under. [P2]: the loop encircles the holder. [S] [L] | high. It goes around the case with the bobbin inside |
| 10 | "The threads are linked" | - | [L] [S] | high: linked here, pulled tight in line 12 |
| 10 | The bobbin isn't bolted down, so the loop slips past | - | [P1]: the case is held by a stop on the frame, with room for the thread to pass; [B2] sets that gap | high for rotary hooks |
| 11 | The big loop leaves slack | - | [L]: the take-up pulls back the excess thread | high; "everywhere" is loose speech |
| 12 | The take-up lever snaps up and pulls it tight | up about 2x as fast as down, on the usual design | [P2] speed; [S] [L] [W] tightening | high |
| 13 | If the cloth does not move, the next stitch lands in the same place | - | [D] | high. The knot in the picture is our illustration; [D] does not mention one |
| 14 | Metal teeth called feed dogs push the cloth along | one stitch length per stitch | [F] [H] [L] | high |
| 15 | Push while the needle is down, and it bends | - | [T]: the needle will bend and/or break. [J] warns of breakage if feed timing is moved too far | high for this kind of machine. Needle-feed machines move the needle with the cloth on purpose [C] |
| 16 | One shaft times it all | - | [H]: one motor and linked shafts keep needle, hook and teeth in step | high for the main shaft; real machines link it to a lower shaft. Some newer machines may use separate motors (not checked) |
| 16 | "Here, the cloth only moves while the needle is up" | - | [T] [C]: true of ordinary drop feed; true of our model by computer check | high with "Here". On some machines the tip is just entering as the teeth finish [J] |
| 17 | A factory machine can do 5,000 stitches a minute | 5,000 maximum; shipped preset to 4,000 | [J] spec table | high ("can") |
| 18 | "You made a sewing machine" | - | - | figure of speech, no claim |

## Caption

| Claim | Source | Confidence |
|---|---|---|
| The machine never lets go of its needle while sewing | [H], as line 3 | high |
| A loop of top thread goes all the way around the bobbin on every stitch | [P1] [P2] [S] [L], as line 10 | high |
| "In a machine like this one" the hook spins twice per stitch | [P1] [P2] | high for this type; not every machine, so keep those words |
| Slowed, opened up, original design, own linkage sizes, computer voice | our model and brief | from the project, no outside source |
| Thread drawn thicker than real | told to us by the director | confirm against the final render |

## Flagged lines

Lines 10 and 16 were reworded after this check ("linked", "Here, ... while the needle is up"). No script line was found false.
