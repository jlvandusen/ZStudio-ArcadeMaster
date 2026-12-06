"""The controls card and the emulator configs read ONE button table (tools/system_buttons.py).

James 2026-11-30, Nintendo > Wii U: "the controls are missing their correct buttons" - every console game's card said
"8-WAY STICK / NO BUTTONS" while Cemu had all eight panel buttons on the Wii U pad. These checks keep the card, the
emulator writers and the table from drifting apart again:
  1. each emulator's button map (system_buttons.emu_fields) puts on the panel every console button NATIVE places there
  2. Cemu's ids in New-DirectLaunchers.py come from the same table
  3. a console card (New-PanelControlsArt.pad_sig) labels each panel button with the console button that emulator
     really gets, and lists the pad controls the panel lacks; it renders without error
Run by tools/Test-ArcadeMaster.ps1 ('buttons'); exit 1 on a failure.
"""
import importlib.util
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
import system_buttons as SB  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(TOOLS, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# 1. every console button NATIVE puts on the panel reaches the emulator (start / select are written from START / COIN
#    by some writers; the Wii's SHAKE is a motion, written as Shake/X-Y-Z)
SEPARATE = {"START", "SELECT", "PLUS", "MINUS", "SHAKE", "BACK"}
for emu, (system, names) in SB.EMU_NAMES.items():
    f = SB.emu_fields(emu)
    placed = {v for k, v in SB.NATIVE[system].items() if k in SB.PAD}
    for native in placed - SEPARATE:
        if emu.startswith("mesen-") and native not in names:
            continue                      # Mesen's field set per console family (basic = A / B)
        check(native in names, "%s: %s button %s is on the panel (NATIVE) but the emulator map has no field for it" % (emu, system, native))
    for field, pad in f.items():
        check(pad in SB.PAD, "%s: field %s maps to retropad %s, which no panel button carries" % (emu, field, pad))

# 2. Cemu
dl = load("am_direct_launchers", "New-DirectLaunchers.py")
for pad, mid in dl.CEMU_IDS.items():
    want = {v: k for k, v in SB.EMU_NAMES["cemu"][1].items()}[mid]
    check(SB.NATIVE["wiiu"].get(pad) == want, "Cemu id %d on retropad %s is %s, NATIVE says %s" % (mid, pad, want, SB.NATIVE["wiiu"].get(pad)))

# 3. the card
art = load("am_panel_controls", "New-PanelControlsArt.py")
art.PANEL["players"] = [{"buttons": 8, "rows": 2, "cols": 4}, {"buttons": 8, "rows": 2, "cols": 4}]
by_button = {int(b[1:]) - 1: pad for pad, b in SB.PAD.items() if b.startswith("B")}
for system in ("wiiu", "gamecube", "ps2", "snes", "megadrive", "xbox360", "switch", "3ds", "psp", "xbox", "dreamcast", "wii"):
    s = art.pad_sig(system)
    for i in range(8):
        want = SB.NATIVE[system].get(by_button.get(i), "")
        got = s.labels[i] if i < len(s.labels) else ""
        check(got == want, "%s card: panel button %d says %r, the emulator gets %r" % (system, i + 1, got, want))
    check(s.buttons > 0, "%s card: no buttons" % system)
    art.render_card(s, 2, 4)
w = art.pad_sig("wiiu")
check("L3" in w.pad[3] and "HOME" in w.pad[3], "Wii U card does not list L3 / HOME as not on the panel: %r" % (w.pad[3],))
check("ZL" not in w.pad[3], "Wii U card lists ZL as missing, but it is on panel button 8")
g = art.pad_sig("gamecube")
check("C-STICK" in g.pad[3], "GameCube card with a player 2: the C-stick is player 2's keys, so it is not on the panel")
fb = art.pad_sig("fbneo", game_buttons=3)
check(fb.labels[:5] == ("FIRE 1", "FIRE 2", "", "", "FIRE 3"), "FBNeo card: button 3 is on panel button 5 (retropad Y): %r" % (fb.labels,))
art.render_card(fb, 2, 4)

# ---- the cabinet's own buttons (system_buttons.ADMIN, James 2026-12-05): the writers bind them only where the table
# says so, the card lists them, and the Help pages (tools/New-ControlsHelp.py) are the table's (regenerate = no change)
for system, does in SB.ADMIN.items():
    check(system in SB.NATIVE, "ADMIN names %s, which has no NATIVE layout" % system)
    for name in does:
        check(name in SB.ADMIN_BUTTON, "ADMIN %s: no button name for %s" % (system, name))
        src = "".join(open(os.path.join(TOOLS, f), encoding="utf-8").read() for f in
                      ("Set-EmulatorPanelKeys.py", "New-DirectLaunchers.py", "Set-CemuPlayer1.py"))
        check('admin_does("%s", "%s")' % (system, name) in src,
              "ADMIN says %s's %s works, but no emulator writer asks admin_does(%r, %r)" % (system, name, system, name))
art.PANEL["admin"] = {"EXIT": "ESC", "SETUP": "TAB", "TEST": "TAB"}
w = art.pad_sig("wiiu")
check("HOME" in w.pad[3] and not w.pad[8], "Wii U card without a learned HOME key must list HOME as not on the panel")
art.PANEL["admin"]["HOME"] = "HOME"
w = art.pad_sig("wiiu")
check("HOME" not in w.pad[3] and ("HOME", "HOME") in w.pad[8], "Wii U card with the HOME button learned: %r / %r" % (w.pad[3], w.pad[8]))
art.render_card(w, 2, 4)
p2 = art.pad_sig("ps2")
check(("SETUP", "PAUSE MENU") in p2.pad[8], "PS2 card does not show the menu button = pause menu: %r" % (p2.pad[8],))
check(SB.admin_button("HOME", {"adminPrinted": {"HOME": "TEST"}}) == "TEST BUTTON" and SB.admin_button("HOME") == "HOME BUTTON",
      "adminPrinted: the pedestal's HOME is named by its printed label")
check(SB.exit_hold("c64") and not SB.exit_hold("wiiu"), "exit-rules.json: C64 must need Exit held, Wii U not")
# the panel's lights follow the card: the card's chip colour on each console button, the admin line's green on EXIT,
# the menu button and HOME where they work (New-LedColorsAuto.system_lights)
green = [round(v * 48 / 255) for v in art.GREEN]
for pb in ("B1", "B4", "START", "COIN"):
    check(SB.led_rgb(pb) == [round(int(SB.CHIP[pb][i:i + 2], 16) * 48 / 255) for i in (0, 2, 4)], "led_rgb(%s) is not its chip" % pb)
lw = SB.admin_lights("wiiu", art.PANEL)
check(lw.get("EXIT") == green and lw.get("HOME") == green, "Wii U lights: EXIT and HOME in the card's green: %r" % lw)
lp = SB.admin_lights("ps2", art.PANEL)
check(lp.get("TEST") == green and "HOME" not in lp, "PS2 lights: the menu button (TEST) green, no HOME: %r" % lp)
art.PANEL["adminNames"] = {"LED": "HOME"}
check(SB.admin_lights("wiiu", art.PANEL).get("LED") == green, "adminNames LED = HOME: the LED port lights as HOME")
del art.PANEL["adminNames"]
art.PANEL["admin"]["TEST"] = "0"
check("TEST" not in SB.admin_lights("ps2", art.PANEL) and "SETUP" in SB.admin_lights("ps2", art.PANEL),
      "TEST moved off Tab: the PS2 menu button lights SETUP only")
art.PANEL["admin"]["TEST"] = "TAB"
del art.PANEL["admin"]["HOME"]
check("HOME" not in SB.admin_lights("wiiu", art.PANEL), "Wii U lights HOME before its key is learned")
del art.PANEL["admin"]
helpgen = os.path.join(TOOLS, "New-ControlsHelp.py")
r = subprocess.run([sys.executable, "-u", helpgen, "--check"], capture_output=True, text=True)
check(r.returncode == 0, "Help pages differ from the table: " + (r.stdout.strip() or r.stderr.strip()))
topics = json.load(open(os.path.join(TOOLS, "controls-topics.json"), encoding="utf-8"))["topics"]
for s in ("wiiu", "switch", "3ds", "ps2", "psp", "xbox", "xbox360", "gamecube", "wii", "snes", "megadrive"):
    check(s in topics, "controls-topics.json: no Help page for %s" % s)

for f in fails:
    print("FAIL " + f)
print("buttons: %d checks failed" % len(fails) if fails else "buttons: card, Cemu and every emulator map agree with system_buttons")
sys.exit(1 if fails else 0)
