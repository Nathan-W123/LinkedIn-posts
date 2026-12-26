# Problem and fix chain

| Link | What works | How it visibly FAILS | The fix part | What now works | On screen |
|---|---|---|---|---|---|
| 1 | A wound spring pushes | Bursts open in a blink | Gear train | The push is spread over many fast, light turns | Coil, then gears joining it |
| 2 | The gears turn | They race, and the spring is empty in seconds | Pallet fork, catching the escape wheel | The runaway is stopped | Blur, coast to a stop, fork catches a tooth |
| 3 | The spring stays wound | Everything is frozen | Balance wheel on a hairspring | Each swing frees one step, at a nearly even beat | Still train, two playground swings, balance lands |
| 4 | It ticks | Swings shrink, then the gears stop | Jewels around the axle | Less friction, so the swing lasts longer | Shrinking swing, ruby lands at the axle tip |
| 5 | It ticks for longer | The swing still shrinks | The push: tooth to fork to balance | The swing stays wide. **The loop, heart of the video** | Slow motion contact, then the glow both ways |
| Payoff | Everything | | Dial and hands | It is a watch | Full speed, then the first frame |

## Decisions

- **Link 3 differs from Starting Ideas.** A Swiss lever with no balance does not let teeth through one by one. The pull of the tooth (draw) holds the fork against its banking, so the train locks. The failure is "frozen", and the engineer's model must show that.
- **Jewels stay, but move before the push** (DESIGN.md has them after it). Wear takes years and cannot be seen. Friction shrinking the swing can. As a fix that is not enough, they also make the push matter more. Two short lines.
- **60:1 and 12:1 are cut from the voice.** Nothing on screen fails without them, and they would follow the climax. The hands still show them correctly.
- **"Step", not "tooth", per tick.** Each tick moves the escape wheel half a tooth space (15 teeth, 2 ticks per tooth).
- **"Nearly the same time"** must stay, for both the playground swing and the balance.
- The rubies are synthetic. The caption should say so, since the voice only says "smooth rubies".
- Escape wheel is not named aloud ("the last gear"), to keep the names to five: mainspring, pallet fork, hairspring, balance wheel, jewels.

## For the engineer to confirm in the model

Bare train runs down in seconds. Fork locks with no balance. Swing decays with no push, and more slowly with lower pivot friction. Push arrives on every tick.
