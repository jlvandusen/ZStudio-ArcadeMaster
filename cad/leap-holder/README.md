# Leap Motion insert (2P stand-up)

A printed block that drops into the felt-lined channel between the screen's back plate and the top of the control
panel, centred. The original Leap Motion sits face up in a pocket with its top flush. The USB plug is covered, and
the cable runs out of the underside or out through a slot at the bottom of the plug end, along the channel.

![sections](out/leap_insert_sections.png)

| | mm |
|---|---|
| Insert | 120 long, 49.4 wide (50.6 over the crush ribs, for the 50 mm channel), 25 high |
| Leap pocket | 81 x 32, 15 deep (Leap 80 x 31 x 15 plus 0.5 each side) |
| Plug tunnel | 18 wide, roof 3 mm, open underneath |
| Cable slot | 7 x 6 through the plug-end wall |

Sizes are from James (2026-11-28) and the two photos on the board
(`Z:\ArcadeMaster\board\jobs\leap-holder-dimensions.md`). All of them sit at the top of `leap_insert.py`.

## Print

- `out/leap_insert.stl`, printed **upside down** (top face on the bed). No supports are needed.
- PETG or PLA, 0.2 mm layers, 3 walls, 20 % infill. About 52 cm³ (roughly 65 g of PETG).

## Check before printing

- Measure the Leap's height with calipers. A bare first-generation Leap is about 11.3 mm. If yours is under 15, set
  `LEAP` to the real height so the glass sits flush.
- Measure the plug boot. The photo suggests about 16 mm wide.
- Is the panel top level with the channel's lip? If it's higher, raise `H`.

## Change it

```powershell
python cad\leap-holder\leap_insert.py   # STL + quick renders in out\
python cad\leap-holder\sections.py      # exact cross-sections (out\leap_insert_sections.png)
```

You need Python with `manifold3d`, `trimesh`, `numpy` and `matplotlib`.
