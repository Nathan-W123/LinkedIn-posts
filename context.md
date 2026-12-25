# tacoma-flutter
Why steady wind twisted the 1940 Tacoma Narrows Bridge: a deck model with measured, motion-dependent wind forces, carried along the full main span.

| Folder | Holds |
|---|---|
| src/ | C++ physics core and the separate 2D flow picture |
| data/ | bridge constants, flutter derivatives, sources |
| experiments/ | validation, flow and render scripts |
| tests/ | targeted checks |
| results/ | small outputs |
| video/ | Blender render, text, edit |
| post/ | caption, first comment, number trace |

Rebuild everything: `pip install -r requirements.txt && make all` (about 2.5 h, nearly all rendering).
Physics only: `make && python3 experiments/validate.py` (seconds). File format between folders: INTERFACE.md.

Limits
- Twist growth starts at 23.5 mph here; the 1940 twist appeared near 42. Published inputs give 21 to 38 mph.
- Wind forces are linear and were measured at 8 deg. Larger twists are an extrapolation, and nothing in the model stops them.
- Only the observed twist shape (one still point mid-span) is included, so the model does not explain why that shape won.
- The twist frequency is an input. Vertical frequencies are computed. Side spans do not move. No breakup.
