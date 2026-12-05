r"""Set up every control on this cabinet by itself: the engine behind tools/Set-CabinetInput.ps1 (which takes the
snapshot of what is plugged in). See tools/lib/am_input.py and docs/06-input-mapping.md, "Automatic setup on a new
cabinet".

  python tools/Set-CabinetInput.py --snapshot <input-devices.json> --root <root> --manifest <dir> [--dry-run]
         [--hint tools/panels/<PC>.json] [--switch auto|ryujinx|yuzu-family] [--only retroarch,mame] [--live] [--json]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
import am_input  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--hint", help="the cabinet's hand-made panel file (buttons per player, named extras)")
    ap.add_argument("--switch", default="auto", choices=["auto"] + list(am_input.SWITCH_WRITERS))
    ap.add_argument("--only", help="comma list of writers: panel keys, retroarch, mame, switch, demul, redream, teknoparrot, supermodel")
    ap.add_argument("--live", action="store_true", help="allow a root / manifest that is the configured live install")
    ap.add_argument("--fresh", action="store_true", help="ignore an existing panel.json (do not keep learned keys)")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    a = ap.parse_args(argv)
    if not a.dry_run and not a.live:
        for p in (a.root, a.manifest):
            hit = am_input.refuse_live(p, a.manifest)
            if hit:
                print("REFUSED: %s is the live install (%s). Pass -Live only when this IS the install being set up." % (p, hit))
                return 2
    snap = json.load(open(a.snapshot, encoding="utf-8-sig"))
    only = {x.strip().lower() for x in a.only.split(",")} if a.only else None
    panel, rep = am_input.run(snap, a.root, a.manifest, dry=a.dry_run, hint_path=a.hint, switch=a.switch, only=only,
                              use_existing=not a.fresh)
    if a.json:
        print(json.dumps(rep, indent=1))
        return 0
    print("Cabinet input setup%s - %s" % (" (DRY RUN: nothing written)" if a.dry_run else "", rep.get("machine") or ""))
    print("\nDevices:")
    for d in rep["devices"]:
        if d["role"] in ("pc-keyboard", "pc-mouse", "other") and not d.get("family"):
            continue
        print("  %-9s %-10s %-18s %-26s %s" % (d["kind"], d.get("usb") or "-", d["role"], d.get("family") or "-",
                                            (d.get("name") or d.get("usbName") or "")[:40] + ("  [%s]" % d["matchedBy"] if d.get("matchedBy") else "")))
    print("\nPlayers:")
    for p in rep["players"]:
        what = p.get("keys") or p.get("joy") or p.get("xinput") or p.get("sdl") or {}
        print("  %s  %-8s %-40s %s" % (p["position"], p.get("input") or "keyboard", p.get("device") or "(kept from panel.json)",
                                      " ".join("%s=%s" % (k, v) for k, v in what.items() if k != "STICK")[:110]))
    for k in ("flightStick", "trackball", "spinner", "wheel"):
        if isinstance(panel.get(k), dict):
            v = panel[k]
            print("  %-11s %s" % (k, v.get("detected") or v.get("name") or v.get("usb") or ""))
    for g in panel.get("guns") or []:
        print("  gun P%d     %s %s (raw mouse %s)" % (g["player"], g["label"], g["usb"], g["rawIndex"]))
    for pd in panel.get("pads") or []:
        print("  pad         %s %s -> %s" % (pd.get("usb"), pd.get("name"), pd.get("path")))
    if rep["unrecognised"]:
        print("\nNot recognised:")
        for u in rep["unrecognised"]:
            print("  " + u)
    print("\nFiles:")
    for f in rep["files"]:
        print("  %-12s %-12s %s" % (f["writer"], f["action"], f["path"]))
    if rep["notes"]:
        print("\nNotes:")
        for n in rep["notes"]:
            print("  " + n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
