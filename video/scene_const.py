"""Small numbers shared by scene.py and shots.py."""
import math
SW = dict(wide=(-1.75, math.radians(33)), narrow=(4.05, math.radians(9.5)))     # toy swings: x (mm), swing each side (rad)
MARK = math.radians(-60)-2.6                                                    # white rim mark, balance frame (set below)
import geometry as _G
MARK = math.radians(-55)-_G.ESC_ROT                                             # at rest it stands at -55 deg, clear of the bridge
