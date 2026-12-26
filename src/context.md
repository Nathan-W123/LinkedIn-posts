# src: the jet engine itself

A generic (not any product) two-spool turbofan, bypass ratio 10, sea-level take-off: cycle, blade shapes, casings, combustor, cooled blade and air flow.

| File | What |
|---|---|
| engine.py | the model; writes engine.json. Also a library: `load`, `blade_mesh`, `place`, `sample` |
| engine.json | generated, commit it; the `docs` block explains every key |
| check.py | 28 geometry and physics checks, exits 1 on failure |
| sources.md | each claim: link, words the narrator may say, words to avoid |

Run: `python3 src/engine.py && python3 src/check.py` (seconds; numpy + scipy). Do not edit engine.json by hand.

Use in a renderer:

    import engine as E
    d = E.load(); row = d["rows"][0]
    V, F = E.blade_mesh(row, 17, 9)                  # one blade
    P = E.place(V, row, k, angle)                    # blade k, spool turned by angle (rad, + = clockwise from the front)
    v = E.sample(d["flow"]["core"], "v_axial", x)    # also v_theta, T, r_hub, r_tip

Frame: x aft, y = r cos th, z = r sin th. Both spools turn toward +th. LP:HP speed is 1 : 3.68.
Used by: video/ (meshes, markers, colours), story/ and post/ (sources.md).
Limits are listed in engine.json under `simplifications`.
