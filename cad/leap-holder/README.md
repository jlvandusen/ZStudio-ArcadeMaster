# Leap Motion insert (2P stand-up)

A printed box that drops into the felt-lined channel between the screen's back plate and the top of the control
panel. The original Leap Motion sits face up **in the middle of the box**, 2 mm below the top. On the plug side, a
2 mm top hides the USB plug and cable. The plug's sheath runs straight out through an opening in the end wall, and the
cable can also drop down through the open underside.

![sections](out/leap_insert_sections.png)

| | mm |
|---|---|
| Insert | 153 long: the Leap pocket in the middle, with 36 on each side (33.6 inside the end walls). 46.4 wide (47.6 over the crush ribs, for the 47 mm channel). 22 high (3 mm under the channel depth: the first print stood 3 mm proud) |
| Leap pocket | 81 x 32, 12 deep (a bare Leap is ~11.3); its floor is 14 below the insert top |
| Leap top | 2 below the insert top, level with the underside of the 2 mm top over the plug |
| Plug tunnel | 18 wide, as tall as the Leap pocket so the plug can never lift the Leap, under a 2 mm top that hides the plug and cable; open underneath |
| Plug exit | 12 wide, centred in the plug-end wall, from the bottom up to the 2 mm top. The Micro-B SuperSpeed plug's sheath (about 10 x 40) runs straight out instead of butting on the wall |
| Far side | the same 36 mm, with a solid top and hollow underneath; the finger notch to lift the Leap out is at the Leap's end |

## Fitting it

1. Put the Leap in its pocket. From underneath, bring the plug up into the tunnel and slide it into the Leap. The sheath
   lies along the tunnel and out through the end-wall opening.
2. The cable then either runs along the channel out of the end opening, or goes down through a hole in the channel
   floor. For a hole: set the insert in place, Leap centred on the panel, and mark the floor through the open underside,
   under the middle of the plug side. That's about **58 mm from the Leap's centre, toward the plug end**, centred across
   the channel.
3. Drill there with a **22 mm (7/8") spade or Forstner bit**, so the cable's USB-A end (about 16 x 8 mm) passes through.
4. Feed the USB-A end down through the hole and press the insert in. The crush ribs hold it.

Sizes are from James (2026-11-28 and 29, after two test prints) and the photos on the board
(`Z:\ArcadeMaster\board\jobs\leap-holder-dimensions.md`). All of them sit at the top of `leap_insert.py`.

## Print

- `out/leap_insert.stl`, printed **upside down** (top face on the bed), **supports off**.
- PETG or PLA, 0.2 mm layers, 3 walls, 20 % infill. About 57 cm³ (roughly 72 g of PETG).

## Change it

```powershell
python cad\leap-holder\leap_insert.py   # STL + quick renders in out\
python cad\leap-holder\sections.py      # exact cross-sections (out\leap_insert_sections.png)
```

You need Python with `manifold3d`, `trimesh`, `numpy` and `matplotlib`.
