"""Writes audio/story.json, the input of the shared sound kit (reelkit.py, not in this repo)."""
import json, os
V = 'own/'  # computed engine sounds, written by audio/make_engine_sounds.py
L = [  # say, visual, pause after
 ("A car engine is a fire in a tube.", "finished engine running, cut open", .3),
 ("On its own, that works exactly once.", "everything lifts away until one tube is left", .4),
 ("Take a tube, a plug, and some fuel. Light it.", "tube aimed up like a cannon, plug slides in, fuel, fire", .8),
 ("Congratulations. That's a cannon.", "plug flies out", .4),
 ("So let the plug, called a piston, push a crankshaft. Like a leg on a bike pedal.", "tube swings upright, rod and crank join, one push", .4),
 ("But at the bottom, the push runs out.", "crank swings past the bottom, falls back, stops", .65),
 ("So add a flywheel. It's heavy, and it hates stopping.", "flywheel locks on, crank carries over the top", .4),
 ("But spark again, and nothing. It's full of burnt gas.", "spark in grey gas, no fire", .6),
 ("So cut two doors, called valves. Burnt gas out, fresh air and fuel in.", "valves drop in, grey leaves, blue enters", .4),
 ("But open one too early, and the fire walks out.", "exhaust valve opens in the power stroke, flame leaves", .65),
 ("So bumps on a camshaft push each door open on time.", "camshaft joins, lobes press the valves", .4),
 ("In.", "intake stroke", .3), ("Squeeze.", "compression stroke", .25), ("Burn.", "power stroke", .3), ("Out.", "exhaust stroke", .45),
 ("That takes two turns, so a belt runs the camshaft at half speed.", "belt and two wheels, one turning twice as fast", .75),
 ("But only one stroke in four pushes. It lurches, like a first driving lesson.", "single cylinder shakes", .65),
 ("So use four tubes, taking turns. As one push fades, the next one fires.", "three more cylinders arrive, 1-3-4-2", .4),
 ("But that fire is hot enough to melt the metal around it.", "heat spreads into the walls, metal glows", .4),
 ("So water in the walls carries the heat away.", "water flows through the passages, glow fades", .4),
 ("Every part is there to get you to the next fire.", "whole engine running", 2.4),
 ("And that's it. You made an engine.", "back to the first picture", .6),
]
# the three engine tracks start on the first fire seen in their shot (times printed by make_engine_sounds.py)
C = [dict(line=0, at='start', offset=.247, sound=V+'four.wav', gain=-14, len=2.7),
     dict(line=2, at='end', offset=.05, sound=V+'shot.wav', gain=-9),
     dict(line=6, at='start', offset=.75, sound='thud', gain=-11),
     dict(line=8, at='start', offset=1.35, sound='pop', gain=-14),
     dict(line=9, at='start', offset=1.0, sound='whoosh', gain=-13),
     dict(line=16, at='start', offset=.6, sound=V+'one.wav', gain=-11, len=4.4),
     dict(line=19, at='start', offset=.1, sound='swoosh', gain=-14),
     dict(line=20, at='end', offset=-.356, sound=V+'payoff.wav', gain=-9, len=5.0)]
json.dump(dict(video='car engine', headline='Why is an engine so complicated?', min_length=60, lock='beats.json',
   lines=[dict(say=a, visual=b, pause=p) for a, b, p in L], cues=C),
   open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'story.json'), 'w'), indent=1)
print(sum(len(a.split()) for a, _, _ in L), 'words')
