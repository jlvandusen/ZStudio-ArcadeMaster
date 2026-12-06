r"""Repo test: Cemu's controllers follow what is plugged in (James 2026-12-06: "auto detection etc for light guns,
wiimotes+nunchucks and other usb pads"). Run by tools\Test-ArcadeMaster.ps1 or alone:
python -u tools/tests/test_cemu_controls.py

Everything runs on a throw-away Cemu folder and manifest; nothing on the PC is touched. The live checks
(DolphinBar, XInput) are replaced by fixed answers.
1. pads: players 1-4 read the XInput slots that have a pad first (a lone pad in slot 2 is player 1's), then the
   empty ones; not known -> 0, 1, 2, 3 as before
2. a light gun + a game that uses the pointer + no real remote -> controller1.xml is the gun's Wii Remote and
   am-wiiu.env says AM_WIIMOTE_MOUSE=1
3. the same gun with a game that does not use the pointer -> the panel's Pro Controller, AM_WIIMOTE_MOUSE=0
4. a real Wii Remote on -> the remote wins over the gun
5. the gun goes -> controller1.xml back to the panel's Pro Controller; a file someone else made is kept aside and put back
Exit 0 = all passed; 1 = the failures are printed.
"""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
spec = importlib.util.spec_from_file_location("cemu1", os.path.join(TOOLS, "Set-CemuPlayer1.py"))
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
dl = C.dl

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)


PANEL = {"players": [
    {"position": "P1", "keys": {"P1B1": "LCONTROL", "P1B2": "LALT", "P1START": "1", "P1COIN": "5"}},
    {"position": "P2", "keys": {"P2B1": "A", "P2B2": "S", "P2START": "2", "P2COIN": "6"}}]}

# 1. pad order
check(dl.cemu_pad_order(None) == [0, 1, 2, 3], "pads unknown: order 0-3, got %s" % dl.cemu_pad_order(None))
check(dl.cemu_pad_order([]) == [0, 1, 2, 3], "no pads: order 0-3")
check(dl.cemu_pad_order([2]) == [2, 0, 1, 3], "lone pad in slot 2 is player 1's, got %s" % dl.cemu_pad_order([2]))
check(dl.cemu_pad_order([3, 1]) == [1, 3, 0, 2], "pads in 1 and 3 are players 1 and 2, got %s" % dl.cemu_pad_order([3, 1]))


def run(tmp, game, remotes=(), guns=0, pads=None):
    cemu = os.path.join(tmp, "cemu")
    man = os.path.join(tmp, "manifest")
    os.makedirs(os.path.join(cemu, "portable"), exist_ok=True)
    os.makedirs(man, exist_ok=True)
    open(os.path.join(cemu, "Cemu.exe"), "w").close()
    json.dump(PANEL, open(os.path.join(man, "panel.json"), "w"))
    json.dump({"slots": list(remotes)}, open(os.path.join(man, "wii-remotes.json"), "w"))
    json.dump({"guns": [{"kind": "Ultimarc AimTrak", "player": i + 1} for i in range(guns)]}, open(os.path.join(man, "guns.json"), "w"))
    C.xinput_connected = lambda: pads
    sys.argv = ["Set-CemuPlayer1.py", "--cemu", cemu, "--manifest", man, "--game", game]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        C.main()
    prof = os.path.join(cemu, "portable", "controllerProfiles")
    read = lambda n: open(os.path.join(prof, n), encoding="utf-8").read() if os.path.exists(os.path.join(prof, n)) else ""
    env = open(os.path.join(cemu, "am-wiiu.env"), encoding="ascii").read() if os.path.exists(os.path.join(cemu, "am-wiiu.env")) else ""
    return read("controller0.xml"), read("controller1.xml"), env, out.getvalue(), prof


POINTER = os.path.join("wiiu", "Wii Sports Club", "code", "WiiSportsClub.rpx")
OTHER = os.path.join("wiiu", "Mario Kart 8", "code", "Turbo.rpx")

with tempfile.TemporaryDirectory() as tmp:
    # 1b. a lone pad in slot 2 reaches player 1 (the GamePad)
    c0, c1, env, out, prof = run(tmp, OTHER, pads=[2])
    check("<api>XInput</api>\n\t\t<uuid>2</uuid>" in c0, "lone pad in slot 2: the GamePad should read XInput 2")
    check("<uuid>0</uuid>" in c1 and "Wii U Pro Controller" in c1, "lone pad in slot 2: player 2 falls back to slot 0")
    # 2. gun + pointer game + no remote
    c0, c1, env, out, prof = run(tmp, POINTER, guns=2)
    check("<profile>%s</profile>" % C.AM_GUN in c1, "gun + pointer game: controller1 should be the gun's Wii Remote")
    check("<type>Wiimote</type>" in c1 and "<api>Keyboard</api>" in c1, "gun remote: an emulated Wii Remote on the keyboard")
    check("<mapping>7</mapping>\n\t\t\t\t<button>49</button>" in c1, "gun remote: + is player 1's START key ('1' = 49)")
    check("AM_WIIMOTE_MOUSE=1" in env, "gun + pointer game: am-wiiu.env should switch the gun pointer on, got %r" % env)
    check("Wii U GamePad" in c0, "gun mode keeps the GamePad as controller 0")
    # 3. same gun, a game without the pointer -> Pro Controller back, pointer off
    c0, c1, env, out, prof = run(tmp, OTHER, guns=2)
    check("Wii U Pro Controller" in c1 and C.AM_GUN not in c1, "gun + other game: controller1 back to the panel's Pro Controller")
    check("AM_WIIMOTE_MOUSE=0" in env, "gun + other game: pointer off, got %r" % env)
    # 4. a real remote wins over the gun
    c0, c1, env, out, prof = run(tmp, POINTER, guns=1, remotes=[1])
    check("<profile>%s</profile>" % C.AM_REMOTE in c1, "real remote + gun: the real remote should be controller1")
    check("AM_WIIMOTE_MOUSE=0" in env, "real remote + gun: the gun pointer stays off")
    check("a real Wii Remote is on" in out, "real remote + gun: the log should say why the gun is not used")

with tempfile.TemporaryDirectory() as tmp:
    # 5. someone's own controller1 is kept aside for the gun and put back when the gun goes
    run(tmp, OTHER)          # make the folders
    prof = os.path.join(tmp, "cemu", "portable", "controllerProfiles")
    own = '<?xml version="1.0"?>\n<emulated_controller><type>Wii U Pro Controller</type><profile>mine</profile></emulated_controller>\n'
    open(os.path.join(prof, "controller1.xml"), "w", encoding="utf-8").write(own)
    c0, c1, env, out, _ = run(tmp, POINTER, guns=1)
    check(C.AM_GUN in c1, "own file: the gun's remote should take controller1")
    check(os.path.exists(os.path.join(prof, "ArcadeMaster-before", "controller1.xml")), "own file: kept in ArcadeMaster-before")
    c0, c1, env, out, _ = run(tmp, POINTER, guns=0)
    check(c1 == own, "own file: put back when the gun is unplugged")

for f in fails:
    print("FAIL " + f)
print("cemu controls: %s" % ("all passed" if not fails else "%d failed" % len(fails)))
sys.exit(1 if fails else 0)
