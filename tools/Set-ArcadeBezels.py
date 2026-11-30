r"""Per-game bezels for the arcade games RetroArch plays (James 2026-11-29: "Missing bezels for mame games I tested 1941
counter attack" / "Same with 19xx"). Since the Arcade menu takes a game from the list with the most art, 1941, 19XX ...
start from Final Burn (RetroArch + FinalBurn Neo), not from the CoinOPS Arcades list (MAME 0.196 + its artwork) - and
New-DirectLaunchers gives arcade lists no bezel, because ONE frame per system would put a vertical game in a sideways
frame. The CoinOPS builds carry a bezel PER GAME (collections\<list>\medium_artwork\bezel\<set>.png, 800x450 with a
see-through window, drawn for that game's own screen - vertical games get a vertical window).
For every such game RetroArch gets its own override (config\<core>\<set>.cfg - RetroArch loads it by itself for that
game; auto_overrides_enable is on): the bezel as a full-screen overlay. Games without a bezel play as before.
Our overrides carry a first line "# ArcadeMaster bezel"; an override without it (someone's own) is never touched.
Safe to run again. Dry run by default (--apply writes).
  python tools/Set-ArcadeBezels.py --retrofe R:\ArcadeMaster\frontend\LEGENDS-am --manifest R:\ArcadeMaster\manifest
      [--retroarch R:\RetroBat\emulators\retroarch] [--apply]
"""
import argparse
import glob
import os
import re

MARK = "# ArcadeMaster bezel (tools/Set-ArcadeBezels.py) - do not edit"
CORES = ["FinalBurn Neo"]            # RetroArch's names for the arcade cores whose games get them (config\<core>\)
SOURCES = ["Arcades", "ArcadesMini", "Fight", "Final Burn", "Neo Geo", "Arcade"]


def retroarch_from_launcher(retrofe):
    p = os.path.join(retrofe, "launchers.windows", "AM_DL_fbneo.conf")
    if os.path.exists(p):
        m = re.search(r"(?m)^executable\s*=\s*(.+retroarch\.exe)\s*$", open(p, encoding="utf-8-sig").read(), re.I)
        if m:
            return os.path.dirname(m.group(1).strip())
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--retroarch", help="RetroArch folder (default: the one the Final Burn launcher runs)")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ra = a.retroarch or retroarch_from_launcher(a.retrofe)
    if not ra or not os.path.exists(os.path.join(ra, "retroarch.exe")):
        print("arcade bezels: no RetroArch found for the Final Burn list - nothing to do")
        return
    cols = os.path.join(a.retrofe, "collections")
    bezels = {}
    for src in SOURCES:
        for f in glob.glob(os.path.join(cols, src, "medium_artwork", "bezel", "*.png")):
            bezels.setdefault(os.path.splitext(os.path.basename(f))[0].lower(), f)   # first list wins
    odir = os.path.join(a.manifest, "emulators", "bezels", "arcade")
    made = kept = theirs = 0
    for set_l, png in sorted(bezels.items()):
        name = os.path.splitext(os.path.basename(png))[0]
        ov = os.path.join(odir, name + ".cfg")
        ov_text = ("overlays = 1\noverlay0_overlay = \"%s\"\noverlay0_full_screen = true\noverlay0_normalized = true\n"
                   "overlay0_descs = 0\n" % png)
        ovr_text = "\n".join([MARK, 'input_overlay_enable = "true"', 'input_overlay = "%s"' % ov,
                              'input_overlay_opacity = "1.000000"', 'input_overlay_scale_landscape = "1.000000"',
                              'input_overlay_hide_in_menu = "false"', 'input_overlay_show_inputs = "0"']) + "\n"
        for core in CORES:
            p = os.path.join(ra, "config", core, name + ".cfg")
            if os.path.exists(p):
                cur = open(p, encoding="utf-8", errors="replace").read()
                if not cur.startswith(MARK):
                    theirs += 1
                    continue
                if cur == ovr_text:
                    kept += 1
                    continue
            made += 1
            if a.apply:
                os.makedirs(odir, exist_ok=True)
                open(ov, "w", encoding="utf-8").write(ov_text)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w", encoding="utf-8").write(ovr_text)
    print("arcade bezels: %d games have a bezel; %d override(s) %s, %d already set, %d someone's own (left alone) - RetroArch %s"
          % (len(bezels), made, "written" if a.apply else "to write (dry run)", kept, theirs, ra))


if __name__ == "__main__":
    main()
