"""Leap Motion insert for the 2P stand-up (DESKTOP-ARCADE).

A block that drops into the felt-lined channel between the screen's back plate and the control panel, centred on the
panel. The original Leap Motion sits face up in a pocket, its top flush with the insert. Its USB plug ("LEAP" boot)
is covered by a roof, and the cable drops out of the insert's underside or out of its end, along the channel.

James's measurements (2026-11-28, via the 2P session; board: Z:\\ArcadeMaster\\board\\jobs\\leap-holder-dimensions.md):
  channel 50 mm wide (back plate -> panel), 25 mm deep; insert 120 mm long; Leap 80 x 31 x 15 mm.
Still to measure: Leap height with calipers (a bare first-generation Leap is about 11.3 mm; 15 may include its
rubber feet), the plug boot's size, the panel-top vs back-plate height.

Print upside down (top face on the bed): no supports. PETG or PLA, 3 walls, 20 % infill.

Run:  python cad\\leap-holder\\leap_insert.py            -> out\\leap_insert.stl, out\\leap_insert.3mf, out\\*.png
"""
from pathlib import Path
import numpy as np
import manifold3d as m3
import trimesh

# ---- sizes (mm); every size the part needs lives here -------------------------------------------------------------
CH_W, CH_D = 47.0, 25.0        # channel: width (back plate -> panel), depth (James 2026-11-29 after the first
                               # print: the channel is 47 wide, not 50)
FIT = 0.6                      # body this much narrower than the channel; the crush ribs take up the slack
SIDE = 36.0                    # holder length on EACH side of the Leap pocket, so the Leap sits in the middle (James
                               # 2026-11-29: "a box with the leap in the center"; 36 = the plug side of the print he
                               # liked, 33.6 inside its end wall). The length L follows from it.
H = CH_D - 3.0                 # insert height: 3 mm under the channel depth - the first print stood 3 mm proud
                               # (James 2026-11-29, photo of the fit on the 2P stand-up)
LEAP = (80.0, 31.0, 12.0)      # Leap length, depth (front-back), pocket height (James 2026-11-29: 12, a bare Leap is ~11.3)
RECESS = 2.0                   # Leap top this far below the insert top: level with the underside of the roof
PLAY = 0.5                     # clearance each side of the Leap
LEAP_R = 4.0                   # Leap corner radius
PLUG_W, PLUG_H = 18.0, 9.0     # plug boot cross-section (photo scaled from the 80 mm Leap: ~16 wide; measure)
PLUG_Z = None                  # plug centre height; None = mid-height of the Leap
ROOF = 2.0                     # top over the plug and cable (James 2026-11-29: "I still want a 1-3mm top", the open
                               # route showed the USB cable). The tunnel under it is as tall as the Leap pocket, so the
                               # plug can't lift the Leap (the first print's 3 mm roof over a 9 mm tunnel did).
                               # 0 = open to the top.
WALL = 2.4                     # side walls of the hollow underside
FLOOR = 2.4                    # pocket floor
CABLE_W, CABLE_H = 7.0, 6.0    # (ROOF 0 only) cable slot through the plug-end wall
EXIT_W = 12.0                  # exit through the plug-end wall, centred, from the bottom up to the roof: the Micro-B
                               # SuperSpeed plug's ~10 mm sheath runs straight out instead of butting on the wall
NOTCH_W, NOTCH_D, NOTCH_L = 18.0, 7.0, 0.0   # finger notch at the Leap's far end; NOTCH_L 0 = none
                               # (James 2026-11-29: "You dont need this slot here")
FAR_TOP = 4.0                  # solid top over the hollow far side
RIB_W, RIB_PROUD, RIBS = 3.0, 0.6, 4   # crush ribs per long side
CHAMFER = 1.2                  # top edges

OUT = Path(__file__).parent / "out"


def box(x0, y0, z0, x1, y1, z1):
    return m3.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def rounded(x0, y0, z0, w, d, h, r):
    cs = m3.CrossSection.square([w - 2 * r, d - 2 * r]).translate([r, r]).offset(r, m3.JoinType.Round, 2.0, 48)
    return m3.Manifold.extrude(cs, h).translate([x0, y0, z0])


L = 2 * SIDE + LEAP[0] + 2 * PLAY   # insert length: Leap pocket centred, SIDE on each side


def build():
    W = CH_W - FIT
    y_mid = W / 2
    # body with chamfered top edges: hull of the full block below the chamfer and an inset slab at the top
    body = m3.Manifold.batch_hull([box(0, 0, 0, L, W, H - CHAMFER),
                                   box(CHAMFER, CHAMFER, H - CHAMFER, L - CHAMFER, W - CHAMFER, H)])
    # crush ribs on both long faces, full height below the chamfer
    for i in range(RIBS):
        x = L * (i + 0.5) / RIBS - RIB_W / 2
        body += box(x, -RIB_PROUD, 0, x + RIB_W, 0, H - CHAMFER - 1)
        body += box(x, W, 0, x + RIB_W, W + RIB_PROUD, H - CHAMFER - 1)

    lx, ld, lh = LEAP
    pw, pd = lx + 2 * PLAY, ld + 2 * PLAY
    px0, py0 = SIDE, y_mid - pd / 2
    pz0 = H - RECESS - lh                          # pocket floor: Leap top RECESS below the insert top
    cut = rounded(px0, py0, pz0, pw, pd, lh + RECESS + 1, LEAP_R + PLAY)

    # finger notch at the Leap's far end, from the top (none when NOTCH_L is 0)
    if NOTCH_L > 0:
        cut += box(px0 - NOTCH_L, y_mid - NOTCH_W / 2, H - NOTCH_D, px0 + 2, y_mid + NOTCH_W / 2, H + 1)

    # plug + cable tunnel: from the pocket's plug end to the far wall, under a roof, open at the bottom
    pz = (pz0 + lh / 2) if PLUG_Z is None else PLUG_Z
    tun_top = (H + 1) if ROOF <= 0 else H - ROOF   # ROOF 0: open through the top; else up to the roof (= Leap top)
    px1 = px0 + pw
    cut += box(px1 - 1, y_mid - PLUG_W / 2, -1, L - WALL, y_mid + PLUG_W / 2, tun_top)
    # cable exit through the plug-end wall, at the bottom (to run along the channel)
    # ROOF 0: a slot down from the top, as deep as the plug tunnel, so the cable leaves level with the top
    if ROOF <= 0:
        cut += box(L - WALL - 1, y_mid - CABLE_W / 2, pz - PLUG_H / 2, L + 1, y_mid + CABLE_W / 2, H + 1)
    else:   # the plug's sheath runs straight out of the end wall, under the roof; the cable can still drop down
        cut += box(L - WALL - 1, y_mid - EXIT_W / 2, -1, L + 1, y_mid + EXIT_W / 2, tun_top)

    # hollow underside under the pocket (saves filament; printed upside down it's open to the top)
    cut += box(WALL, WALL, -1, px1, W - WALL, pz0 - FLOOR)
    # the far side, hollow like the plug side, under a FAR_TOP top (and 2 mm under a finger notch, if any)
    cut += box(WALL, WALL, -1, px0 - 1, W - WALL, (H - NOTCH_D - 2) if NOTCH_L > 0 else H - FAR_TOP)
    # and under the tunnel's sides
    cut += box(px1, WALL, -1, L - WALL, W - WALL, (pz - PLUG_H / 2 - 2) if ROOF <= 0 else tun_top - 4)

    part = body - cut
    return part, dict(W=W, pocket=(pw, pd, lh), pocket_floor=pz0, plug_z=pz, tunnel_top=tun_top)


def to_trimesh(man):
    mesh = man.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)


def render(tm, path, elev, azim, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig = plt.figure(figsize=(8, 5), dpi=120)
    ax = fig.add_subplot(111, projection="3d")
    tri = tm.vertices[tm.faces]
    light = np.array([0.3, -0.5, 0.8]); light /= np.linalg.norm(light)
    shade = 0.35 + 0.65 * np.clip(tm.face_normals @ light, 0, 1)
    ax.add_collection3d(Poly3DCollection(tri, facecolors=np.c_[shade * 0.85, shade * 0.88, shade * 0.95, np.ones_like(shade)],
                                         edgecolor="none"))
    lo, hi = tm.bounds
    c, r = (lo + hi) / 2, (hi - lo).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
    ax.set_title(title)
    fig.savefig(path, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    part, info = build()
    tm = to_trimesh(part)
    print("watertight:", tm.is_watertight, " volume cm3: %.1f" % (tm.volume / 1000), " bounds:", tm.bounds.round(2).tolist())
    print("info:", info)
    tm.export(OUT / "leap_insert.stl")
    render(tm, OUT / "leap_insert_top.png", 35, -60, "top: Leap pocket, roof over the plug")
    render(tm, OUT / "leap_insert_under.png", -35, -60, "underside: hollow, plug tunnel, cable exit")
