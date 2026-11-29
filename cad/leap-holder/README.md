# Leap Motion insert (2P stand-up)

A printed block that drops into the felt-lined channel between the screen's back plate and the top of the control
panel, centred. The original Leap Motion sits face up in a pocket with its top flush. The USB plug sits in an open
slot flush with the top, and the cable runs out of the underside or out through the open slot in the plug end, along
the channel.

![sections](out/leap_insert_sections.png)

| | mm |
|---|---|
| Insert | 120 long, 46.4 wide (47.6 over the crush ribs, for the 47 mm channel), 22 high (3 mm under the channel depth: the first print stood 3 mm proud) |
| Leap pocket | 81 x 32, 12 deep (a bare Leap is ~11.3); its floor is 14 below the insert top |
| Leap top | 2 below the insert top, level with the underside of the 2 mm top over the plug |
| Plug tunnel | 18 wide, as tall as the Leap pocket so the plug can never lift the Leap, under a 2 mm top that hides the plug and cable; open underneath |
| Cable slot | 7 x 6 through the bottom of the plug-end wall (spare route along the channel); the main route is down through the drilled hole |

## Fitting it (the cable goes down through a drilled hole)

1. Put the Leap in its pocket. From underneath, lift the plug up into the tunnel and slide it into the Leap.
2. Set the insert in the channel where it will go, Leap centred on the panel. Through the open underside, mark the
   channel floor under the middle of the tunnel: about **62 mm from the Leap's centre, toward the plug end**, centred
   across the channel.
3. Drill there with a **22 mm (7/8") spade or Forstner bit**. The cable's USB-A end (about 16 x 8 mm) has to pass
   through.
4. Feed the USB-A end down through the hole and press the insert in. The crush ribs hold it.

Sizes are from James (2026-11-28) and the two photos on the board
(`Z:\ArcadeMaster\board\jobs\leap-holder-dimensions.md`). All of them sit at the top of `leap_insert.py`.

## Print

- `out/leap_insert.stl`, printed **upside down** (top face on the bed). No supports are needed.
- PETG or PLA, 0.2 mm layers, 3 walls, 20 % infill. About 50 cm³ (roughly 63 g of PETG).

## Check before printing

- Measure the plug boot: the tunnel is 18 x 9 mm (the photo suggests about 16 wide).
- Is the panel top level with the channel's lip? If it's higher, raise `H`.

## Change it

```powershell
python cad\leap-holder\leap_insert.py   # STL + quick renders in out\
python cad\leap-holder\sections.py      # exact cross-sections (out\leap_insert_sections.png)
```

You need Python with `manifold3d`, `trimesh`, `numpy` and `matplotlib`.
