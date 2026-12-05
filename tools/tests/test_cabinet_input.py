r"""Automatic control setup (tools/Set-CabinetInput.ps1, tools/lib/am_input.py) without the hardware: recorded device
lists (tools/tests/input-fixtures: the pedestal's real scan, RACE1 / RACE2, the 2P stand-up of docs/20, and made-up
cabinets built from the families' real USB ids) go through detection, the family catalog, the player plan, panel.json
and every emulator writer, into a throw-away root (AM_INPUT_TEST_ROOT, else a temp folder) seeded with small emulator
configs (input-fixtures/emulators). Each scenario checks what panel.json and the emulator files say.
Run by tools/Test-ArcadeMaster.ps1 ('cabinet-input'); exit 1 on a failure.

  python tools/tests/test_cabinet_input.py [--keep]      (AM_INPUT_TEST_ROOT=<scratch root> to keep the output there)
"""
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOLS, "lib"))
sys.path.insert(0, TOOLS)
import am_input  # noqa: E402

FX = os.path.join(HERE, "input-fixtures")
MARK = ".am-input-test"
fails, passed = [], [0]


def check(ok, msg):
    if ok:
        passed[0] += 1
    else:
        fails.append(msg)
        print("FAIL " + msg)


def fixture(name, part=None):
    d = json.load(open(os.path.join(FX, name + ".json"), encoding="utf-8-sig"))
    return d[part] if part else d


def fresh_root(base, name, emulators=True):
    """<base>/<name>, made by this test only (a marker file): an old run's folder is removed, nothing else is"""
    r = os.path.join(base, name)
    if os.path.isdir(r):
        if not os.path.exists(os.path.join(r, MARK)):
            raise SystemExit("%s exists and is not this test's - refusing to touch it" % r)
        shutil.rmtree(r)
    os.makedirs(os.path.join(r, "manifest"))
    open(os.path.join(r, MARK), "w").close()
    if emulators:
        shutil.copytree(os.path.join(FX, "emulators"), os.path.join(r, "emulators"))
    return r


def run(base, name, snap, hint=None, dry=False, existing=None, hints=None, emulators=True):
    root = fresh_root(base, name, emulators)
    man = os.path.join(root, "manifest")
    if existing:
        json.dump(existing, open(os.path.join(man, "panel.json"), "w", encoding="utf-8"))
    if hints:
        json.dump(hints, open(os.path.join(man, "input-hints.json"), "w", encoding="utf-8"))
    panel, rep = am_input.run(snap, root, man, dry=dry, hint_path=hint)
    return root, man, panel, rep


def text(*p):
    try:
        return open(os.path.join(*p), encoding="utf-8-sig").read()
    except OSError:
        return ""


def player(panel, pos):
    return next((p for p in panel.get("players", []) if p.get("position") == pos), {})


def main():
    keep = "--keep" in sys.argv or os.environ.get("AM_INPUT_TEST_ROOT")
    base = os.environ.get("AM_INPUT_TEST_ROOT") or tempfile.mkdtemp(prefix="am-input-test-")
    base = os.path.join(base, "input-auto")
    os.makedirs(base, exist_ok=True)
    cat = am_input.load_catalog()

    # ---- the catalog: every family names a layout that exists, every role is known, no USB id twice in one family
    roles = {"keyboard-encoder", "joystick-encoder", "arcade-stick", "analog-stick", "pad", "wheel", "pedals", "shifter",
             "handbrake", "gun", "trackball", "spinner", "touch", "foot-switch", "restrictor", "wii"}
    for f in cat["families"]:
        check(f["role"] in roles, "catalog: %s has an unknown role %s" % (f["id"], f["role"]))
        check(not f.get("layout") or f["layout"] in cat["layouts"], "catalog: %s names a missing layout %s" % (f["id"], f.get("layout")))
        ids = f.get("match", {}).get("usb", [])
        check(len(ids) == len(set(ids)), "catalog: %s lists a USB id twice" % f["id"])
        check(all(re.match(r"^[0-9A-F]{4}:[0-9A-F]{4}$", u) for u in ids), "catalog: %s has a malformed USB id" % f["id"])
        check(f.get("idsVerified") is not None and f.get("source"), "catalog: %s says nothing about where its ids come from" % f["id"])
    need = ["ipac2", "ipac4", "minipac", "jpac", "xinmo-keyboard", "xinmo-joystick", "xarcade", "zero-delay", "brook", "ultrastik",
            "uhid", "xbox", "ds4", "dualsense", "switch-pro", "8bitdo-xinput", "8bitdo-dinput", "xinput-arcade-stick",
            "logitech-wheel", "thrustmaster-wheel", "fanatec-wheel", "sinden", "gun4ir", "aimtrak", "retro-shooter",
            "ultimarc-spinner", "trackball", "touch"]
    have = {f["id"] for f in cat["families"]}
    check(not [n for n in need if n not in have], "catalog: families missing: %s" % [n for n in need if n not in have])

    # ---- ARCADE-PEDESTAL, the real scan, no learned panel: 4 keyboard players from the two I-PAC Ultimate boards
    hand = json.load(open(os.path.join(TOOLS, "panels", "ARCADE-PEDESTAL.json"), encoding="utf-8"))
    for label, hint in (("detected only", None), ("with the cabinet's hand file", os.path.join(TOOLS, "panels", "ARCADE-PEDESTAL.json"))):
        root, man, panel, rep = run(base, "pedestal-" + ("hint" if hint else "plain"), fixture("pedestal"), hint=hint)
        pl = panel["players"]
        check([p["position"] for p in pl] == ["P1", "P2", "P3", "P4"], "pedestal (%s): players %s" % (label, [p["position"] for p in pl]))
        check(all(p["input"] == "keyboard" and p["device"]["family"] == "ipac-ultimate" for p in pl), "pedestal (%s): not all on the I-PAC" % label)
        for h in hand["players"]:
            p = player(panel, h["position"])
            for k in ("buttons", "rows", "cols", "start", "coin"):
                check(p.get(k) == h[k], "pedestal (%s): %s %s = %s, the hand file says %s" % (label, h["position"], k, p.get(k), h[k]))
        check(panel.get("flightStick", {}).get("count") == hand["flightStick"]["count"], "pedestal (%s): flight sticks %s" % (label, panel.get("flightStick")))
        check("trackball" in panel and "spinner" in panel, "pedestal (%s): trackball / spinner missing" % label)
        check(player(panel, "P1")["keys"]["P1B1"] == "LCONTROL" and player(panel, "P2")["keys"]["P2START"] == "2", "pedestal (%s): P1 / P2 keys" % label)
        pads = {p["usb"]: p["path"] for p in panel.get("pads", [])}
        check(pads.get("0079:0006") == "ampads" and pads.get("0079:0011") == "ampads", "pedestal (%s): the N64 / Genesis pads should stay AmPads pads: %s" % (label, pads))
        ra = text(man, "emulators", "retroarch-am.cfg")
        check('input_player3_b = "backslash"' in ra and 'input_player1_b = "ctrl"' in ra, "pedestal (%s): RetroArch players 1 / 3 keys" % label)
        check("ControlLeft" in text(root, "emulators", "ryujinx", "portable", "Config.json"), "pedestal (%s): Ryujinx keyboard player" % label)
        check("PUSH1=29" in text(root, "emulators", "demul", "padDemul.ini"), "pedestal (%s): Demul PUSH1 = LCONTROL" % label)
        check("a:lctrl" in text(root, "emulators", "redream", "redream.cfg"), "pedestal (%s): Redream player 1" % label)
        check("DInput/0/Keyboard Mouse" in text(root, "emulators", "dolphin-emu", "User", "Config", "GCPadNew.ini"), "pedestal (%s): Set-EmulatorPanelKeys ran (Dolphin)" % label)
        check(os.path.exists(os.path.join(man, "input-setup.json")), "pedestal (%s): no report" % label)
    # the hand file's extras come through only with it
    check(panel.get("twinStick") == hand["twinStick"], "pedestal: twinStick from the hand file")
    # learned keys stay (the live panel learned P1 B8 = T from LEDBlinky)
    _, man, panel, _ = run(base, "pedestal-learned", fixture("pedestal"),
                           existing={"players": [{"position": "P1", "buttons": 8, "keys": {"P1B8": "T"}, "pos": {"P1B1": [1, 2]}}], "admin": {"EXIT": "ESC"}})
    p1 = player(panel, "P1")
    check(p1["keys"]["P1B8"] == "T" and p1["keys"]["P1B1"] == "LCONTROL" and p1.get("pos") == {"P1B1": [1, 2]}, "pedestal learned: P1 keys %s" % p1["keys"])
    check(panel.get("admin") == {"EXIT": "ESC"}, "pedestal learned: hand-made sections kept")
    # a dry run writes nothing
    root, man, panel, rep = run(base, "pedestal-dry", fixture("pedestal"), dry=True)
    check(not os.listdir(man), "dry run wrote into the manifest: %s" % os.listdir(man))
    check(text(root, "emulators", "demul", "padDemul.ini") == text(FX, "emulators", "demul", "padDemul.ini"), "dry run changed padDemul.ini")
    check(any(f["action"] == "would write" for f in rep["files"]), "dry run lists nothing it would write")

    # ---- RACE1 / RACE2: the G29 and the handbrake, no panel players
    for name in ("race1", "race2"):
        root, man, panel, rep = run(base, name, fixture(name))
        w = panel.get("wheel") or {}
        check(w.get("family") == "logitech-wheel" and w.get("axes", {}).get("gas") == "Y" and w["axes"].get("brake") == "RotationZ"
              and w["axes"].get("clutch") == "Sliders0", "%s: wheel %s" % (name, w))
        check([e["role"] for e in w.get("extras", [])] == ["handbrake"], "%s: handbrake %s" % (name, w.get("extras")))
        check(not panel.get("players"), "%s: a wheel cabinet has no panel players" % name)

    # ---- DESKTOP-ARCADE: Mini-PAC, trackball on its mouse channel, the separate spinner, two AimTraks, the Xinmotek
    hint2 = os.path.join(base, "standup2p-hint.json")
    json.dump({"players": [{"position": "P1", "buttons": 6, "rows": 2, "cols": 3}, {"position": "P2", "buttons": 6, "rows": 2, "cols": 3}]},
              open(hint2, "w", encoding="utf-8"))
    root, man, panel, rep = run(base, "standup2p", fixture("standup2p"), hint=hint2)
    check([(p["position"], p["device"]["family"]) for p in panel["players"]] == [("P1", "minipac"), ("P2", "minipac")], "2P: players %s" % panel["players"])
    check("P1B7" not in player(panel, "P1")["keys"] and player(panel, "P2")["keys"].get("P2B6") == "K", "2P: 6-button players %s" % player(panel, "P2")["keys"])
    check(panel.get("trackball", {}).get("usb") == "D209:0440" and panel.get("spinner", {}).get("usb") == "D209:15A2", "2P: trackball %s spinner %s" % (panel.get("trackball"), panel.get("spinner")))
    g = {x["player"]: x for x in panel.get("guns", [])}
    check(g.get(1, {}).get("usb") == "D209:1601" and g.get(2, {}).get("usb") == "D209:1602", "2P: guns %s" % panel.get("guns"))
    sm = text(root, "emulators", "supermodel", "Config", "Supermodel.ini")
    check('InputGunX = "MOUSE3_XAXIS"' in sm and 'InputTrigger2 = "MOUSE4_LEFT_BUTTON"' in sm and "InputSystem = rawinput" in sm, "2P: Supermodel guns\n" + sm)
    mame_cfg = text(root, "emulators", "mame", "ctrlr", "arcademaster.cfg")
    check("MOUSECODE_2_XAXIS" in mame_cfg and 'type="P1_DIAL"' in mame_cfg and 'type="P1_TRACKBALL_X"' in mame_cfg, "2P: MAME trackball / spinner split\n" + mame_cfg)
    check("&amp;PID_15A2" in mame_cfg, "2P: MAME mouse ids escaped")
    ini = text(root, "emulators", "mame", "mame.ini")
    check(re.search(r"(?m)^multimouse\s+1$", ini) and re.search(r"(?m)^ctrlr\s+arcademaster$", ini), "2P: mame.ini multimouse / ctrlr\n" + ini)
    roles = {d["usb"]: d["role"] for d in rep["devices"]}
    check(roles.get("1A86:E026") == "foot-switch" and roles.get("057E:0306") == "wii" and roles.get("16C0:05E1") == "joystick-encoder", "2P: roles %s" % roles)
    check(any("extra controls" in n for n in rep["notes"]), "2P: the Xinmotek is named as an extra control")

    # ---- a Zero Delay cabinet: two joystick-encoder players, RetroArch autoconfig + pinning, MAME ctrlr
    root, man, panel, rep = run(base, "zerodelay", fixture("synthetic", "zerodelay2p"))
    p1, p2 = player(panel, "P1"), player(panel, "P2")
    check(p1.get("input") == "joystick" and p1["joy"]["P1B1"] == 1 and p1["joy"]["P1START"] == 10 and p2["device"]["joy"] == 2, "zero delay: players %s %s" % (p1, p2))
    check(p1["keys"] == {}, "zero delay: a joystick player carries no keyboard keys")
    ra = text(man, "emulators", "retroarch-am.cfg")
    check('input_player1_reserved_device = "0079:0006 Generic   USB  Joystick"' in ra and 'input_player2_b_btn = "0"' in ra and 'input_player1_up_axis = "-1"' in ra, "zero delay: retroarch-am.cfg\n" + ra)
    ac = os.path.join(root, "emulators", "retroarch", "autoconfig", "dinput", "AM zero-delay 0079-0006.cfg")
    check('input_vendor_id = "121"' in text(ac) and 'input_start_btn = "9"' in text(ac), "zero delay: autoconfig " + ac)
    mc = text(root, "emulators", "mame", "ctrlr", "arcademaster.cfg")
    check("instance_a0000002-0000-11ee-8001-444553540000" in mc and "product_00060079-0000-0000-0000-504944564944" in mc
          and re.search(r'type="P2_BUTTON1">\s*<newseq type="standard">JOYCODE_2_BUTTON1<', mc), "zero delay: MAME ctrlr\n" + mc)
    # ... the same id read as pads when the cabinet says so
    _, _, panel, _ = run(base, "zerodelay-pads", fixture("synthetic", "zerodelay2p"), hints={"0079:0006": "pad"}, emulators=False)
    check(not panel.get("players") or all(p.get("input") != "joystick" for p in panel["players"]), "zero delay as pads: %s" % panel.get("players"))

    # ---- a Xin-Mo dual board: two players on one device
    root, man, panel, rep = run(base, "xinmo", fixture("synthetic", "xinmo"))
    p2 = player(panel, "P2")
    check(p2.get("joy", {}).get("P2B1") == 11 and p2["device"].get("shared"), "xin-mo: player 2 %s" % p2)
    ra = text(man, "emulators", "retroarch-am.cfg")
    check('input_player2_b_btn = "10"' in ra and 'input_player2_joypad_index = "0"' in ra and "reserved_device" not in ra, "xin-mo: retroarch\n" + ra)

    # ---- an Xbox-mode stick with pads beside it: the stick is player 1, TeknoParrot gets XInput binds
    root, man, panel, rep = run(base, "sticks", fixture("synthetic", "sticks-and-pads"))
    p1 = player(panel, "P1")
    check(p1.get("device", {}).get("family") == "xinput-arcade-stick" and p1.get("input") == "xinput" and p1["xinput"]["P1B1"] == "X", "sticks: P1 %s" % p1)
    pads = {p["usb"]: (p["family"], p["path"]) for p in panel.get("pads", [])}
    check(pads.get("054C:09CC") == ("ds4", "native-sdl") and pads.get("057E:2009") == ("switch-pro", "native-sdl")
          and pads.get("2DC8:6003", ("",))[0] == "8bitdo-dinput" and pads.get("045E:0B12") == ("xbox", "xinput"), "sticks: pads %s" % pads)
    tp = text(root, "emulators", "teknoparrot", "UserProfiles", "TestGame.xml")
    check(re.search(r"<InputMapping>P1Button1</InputMapping>", tp) and "<BindNameXi>Input Device 0 X</BindNameXi>" in tp
          and "<ButtonCode>16384</ButtonCode>" in tp and "<FieldValue>XInput</FieldValue>" in tp and "Input Device 0 Back" in tp, "sticks: TeknoParrot\n" + tp)
    check("<InputMapping>Analog0</InputMapping>\n      <AnalogType>Wheel</AnalogType>" in tp, "sticks: TeknoParrot analog left alone")
    ra = text(man, "emulators", "retroarch-am.cfg")
    check('input_player1_b_btn = "2"' in ra, "sticks: RetroArch P1 B1 = Xbox X (2)\n" + ra)

    # ---- no panel at all: the pads are the players
    _, _, panel, rep = run(base, "padonly", fixture("synthetic", "padonly"), emulators=False)
    check([(p["position"], p["input"], p["device"]["family"]) for p in panel.get("players", [])] == [("P1", "xinput", "xbox"), ("P2", "sdl", "dualsense")],
          "pads only: %s" % [(p["position"], p["input"]) for p in panel.get("players", [])])

    # ---- other wheels: Thrustmaster / Fanatec found, axes from their names, a shifter beside them
    _, _, panel, rep = run(base, "wheels", fixture("synthetic", "wheels"), emulators=False)
    w = panel.get("wheel") or {}
    check(w.get("family") == "thrustmaster-wheel" and w.get("axes", {}).get("steering") == "X", "wheels: %s" % w)
    roles = {d["usb"]: (d["family"], d["role"]) for d in rep["devices"]}
    check(roles.get("0EB7:0020") == ("fanatec-wheel", "wheel") and roles.get("044F:FFFE", ("", ""))[1] == "shifter", "wheels: %s" % roles)

    # ---- Sinden guns by their own P1 / P2 ids, whatever order Windows lists them
    _, _, panel, _ = run(base, "guns", fixture("synthetic", "guns"), emulators=False)
    g = {x["player"]: x for x in panel.get("guns", [])}
    check(g.get(1, {}).get("usb") == "16C0:0F01" and g[1]["rawIndex"] == 1 and g.get(2, {}).get("rawIndex") == 0, "guns: %s" % panel.get("guns"))

    # ---- X-Arcade by name, with its own key chart
    _, _, panel, _ = run(base, "xarcade", fixture("synthetic", "xarcade"), emulators=False)
    p1 = player(panel, "P1")
    check(p1.get("device", {}).get("family") == "xarcade" and p1["keys"].get("P1COIN") == "3" and p1.get("stick", {}).get("UP") == "KEYPAD8", "x-arcade: %s" % p1)

    # ---- an unknown board is named, with the guided capture
    _, _, panel, rep = run(base, "unknown", fixture("synthetic", "unknown"), emulators=False)
    check(any("1234:5678" in u and "Panel Test" in u for u in rep["unrecognised"]), "unknown: %s" % rep["unrecognised"])

    # ---- the live install is refused
    live = tempfile.mkdtemp(prefix="am-live-")
    try:
        os.makedirs(os.path.join(live, "manifest"))
        open(os.path.join(live, "ArcadeMaster.config.json"), "w").write("{}")
        check(am_input.refuse_live(os.path.join(live, "emulators"), os.path.join(live, "manifest")), "the live install was not refused")
        check(not am_input.refuse_live(os.path.join(base, "x"), os.path.join(base, "x", "manifest")), "a scratch root was refused")
    finally:
        shutil.rmtree(live, ignore_errors=True)

    if not keep:
        shutil.rmtree(os.path.dirname(base), ignore_errors=True)
    print("cabinet input: %d checks passed, %d failed%s" % (passed[0], len(fails), "" if not keep else " (output kept in %s)" % base))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
