"""Computed engine sounds for the kit (written to a folder outside the repo).  python3 audio/make_engine_sounds.py OUT/own"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from src import sound as s
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
s.write_wav(f'{out}/four.wav', s.synth('four', 2.6, 700))
s.write_wav(f'{out}/shot.wav', s.synth('shot', 1.2))
s.write_wav(f'{out}/one.wav', s.synth('one', 3.6, np.array([330, 430, 330, 430, 330])))
s.write_wav(f'{out}/payoff.wav', s.synth('four', 3.0, np.linspace(650, 1300, 40)))
