r"""Cemu's player 1 from every kind of controller plugged in, all at once (James 2026-11-29: "when it opens it should
detect and allow multiple controllers to be p1 as long as they are different families: keyboard + wii mote nunchuck +
wii u controller etc").

controllerProfiles\controller0.xml (in a portable Cemu's portable\ folder, else Cemu's own folder):
  a Wii Remote synced (<manifest>\wii-remotes.json, written by AmPanel)
      -> emulated Wii Remote + Nunchuk, fed by three families:
         the real remote (Cemu's Wiimote API: its buttons, the Nunchuk stick read directly - our Cemu build checks the
         calibration like Dolphin - motion for shakes, rumble on), the panel's P1 keys, and the first XInput pad
  no remote -> emulated Wii U GamePad from the panel's P1 keys + the first XInput pad (as before)
Further remotes are players 2-4 (tools\Set-DolphinControllers.ps1); without one, players 2-4 are Wii U Pro
Controllers on the panel's player 2-4 keys + pads 2-4 (New-DirectLaunchers.py cemu_players, controller1-3.xml). The old file is kept once as controller0.xml.am-bak.
  python tools/Set-CemuPlayer1.py --cemu D:/ArcadeMaster/emulators/cemu-am --manifest D:/ArcadeMaster/manifest [--dry-run]
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("dl", os.path.join(HERE, "New-DirectLaunchers.py"))
dl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dl)

# emulated Wii Remote ids (Cemu src/input/emulated/WiimoteController): A 1, B 2, 1 3, 2 4, Z 5, C 6, + 7, - 8,
# up 9, down 10, left 11, right 12, Nunchuk stick up 13, down 14, left 15, right 16, HOME 17
WIIMOTE_FROM_PAD = {"a": 1, "b": 2, "x": 3, "y": 4, "l": 5, "r": 6, "start": 7, "select": 8}
WIIMOTE_DIRS = {"up": (9, 13), "down": (10, 14), "left": (11, 15), "right": (12, 16)}   # d-pad and Nunchuk stick
# the real remote's own buttons (api/Wiimote): Left 0, Right 1, Down 2, Up 3, + 4, 2 8, 1 9, B 10, A 11, - 12, HOME 15,
# C 16, Z 17; the Nunchuk stick's axes X+ 38, Y+ 39, X- 44, Y- 45
REMOTE = [(1, 11), (2, 10), (3, 9), (4, 8), (5, 17), (6, 16), (7, 4), (8, 12), (9, 3), (10, 2), (11, 0), (12, 1), (17, 15),
          (13, 39), (14, 45), (15, 44), (16, 38)]
# the first XInput pad on the Wii Remote: A / B on the right face buttons, X = 1, Y = 2, LT = Z, LB = C, Start = +,
# Back = -, the d-pad, the left stick = the Nunchuk stick
XINPUT = [(1, 13), (2, 12), (3, 15), (4, 14), (5, 42), (6, 8), (7, 4), (8, 5), (9, 0), (10, 1), (11, 2), (12, 3),
          (13, 39), (14, 45), (15, 44), (16, 38)]


def block(api, uuid, name, pairs, extra=""):
    entries = "".join("\t\t\t<entry>\n\t\t\t\t<mapping>%d</mapping>\n\t\t\t\t<button>%d</button>\n\t\t\t</entry>\n" % m
                      for m in sorted(pairs))
    return ("\t<controller>\n\t\t<api>%s</api>\n\t\t<uuid>%s</uuid>\n\t\t<display_name>%s</display_name>\n%s"
            "\t\t<axis>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</axis>\n"
            "\t\t<rotation>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</rotation>\n"
            "\t\t<trigger>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</trigger>\n"
            "\t\t<mappings>\n%s\t\t</mappings>\n\t</controller>\n") % (api, uuid, name, extra, entries)


# Wii U games that take a Wii Remote (sideways, or with a Nunchuk), by title (system_buttons.title_key, the start of the
# name). Every other game - Breath of the Wild, Xenoblade X, Captain Toad, Bayonetta, Splatoon ... - only knows the
# GamePad / Pro Controller, so player 1 stays the GamePad there even with a remote synced (James 2026-12-06: "if it sees
# one auto select ... if its not seen then default to keyboard").
WIIMOTE_GAMES = ("mario kart 8", "new super mario bros u", "new super luigi u", "super mario 3d world", "super mario 3d",
                 "donkey kong country tropical freeze", "yoshi s woolly world", "super smash bros for wii u",
                 "nintendo land", "mario party 10", "pikmin 3", "rayman legends", "mario sonic at the", "sonic lost world",
                 "wii party u", "wii sports club", "wii fit u", "just dance")


def game_name(game):
    """the game's name from its folder, its code\\*.rpx or its file"""
    p = os.path.normpath(game)
    if p.lower().endswith(".rpx") and os.path.basename(os.path.dirname(p)).lower() == "code":
        p = os.path.dirname(os.path.dirname(p))          # <game>\code\x.rpx -> <game>
    name = os.path.basename(p.rstrip("\\/"))
    if os.path.splitext(name)[1].lower() in (".zip", ".wua", ".wux", ".wud", ".rpx"):
        name = os.path.splitext(name)[0]
    return name


def game_takes_remote(game):
    """True / False for a game named by its folder, .rpx or file name; None when no game was given"""
    if not game:
        return None
    sys.path.insert(0, HERE)
    import system_buttons as SB
    key = SB.title_key(game_name(game))
    return any(key.startswith(t) for t in WIIMOTE_GAMES)


def ampanel_running():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq AmPanel.exe", "/NH"], capture_output=True, text=True, timeout=10).stdout
        return "AmPanel.exe" in out
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def probe_dolphinbar():
    """the DolphinBar slots (1-4) with a Wii Remote that answers right now, or None when this cannot be asked (not
    Windows). A status request goes to each slot; an empty slot refuses it. Used when AmPanel - which keeps
    wii-remotes.json current every 5 s - is not running."""
    if os.name != "nt":
        return None
    import ctypes
    import ctypes.wintypes as W
    setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
    hid = ctypes.WinDLL("hid")
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class GUID(ctypes.Structure):
        _fields_ = [("a", W.DWORD), ("b", W.WORD), ("c", W.WORD), ("d", ctypes.c_ubyte * 8)]

    class IFD(ctypes.Structure):
        _fields_ = [("cb", W.DWORD), ("g", GUID), ("f", W.DWORD), ("r", ctypes.c_void_p)]

    g = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(g))
    setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    k32.CreateFileW.restype = ctypes.c_void_p
    h = setupapi.SetupDiGetClassDevsW(ctypes.byref(g), None, None, 0x12)
    live = []
    i = 0
    while True:
        d = IFD()
        d.cb = ctypes.sizeof(IFD)
        if not setupapi.SetupDiEnumDeviceInterfaces(ctypes.c_void_p(h), None, ctypes.byref(g), i, ctypes.byref(d)):
            break
        i += 1
        n = W.DWORD()
        setupapi.SetupDiGetDeviceInterfaceDetailW(ctypes.c_void_p(h), ctypes.byref(d), None, 0, ctypes.byref(n), None)
        buf = ctypes.create_string_buffer(n.value)
        ctypes.cast(buf, ctypes.POINTER(W.DWORD))[0] = 8
        setupapi.SetupDiGetDeviceInterfaceDetailW(ctypes.c_void_p(h), ctypes.byref(d), buf, n, None, None)
        path = ctypes.wstring_at(ctypes.addressof(buf) + 4).lower()
        if "vid_057e&pid_0306" not in path or "&mi_0" not in path:
            continue
        slot = int(path.split("&mi_0")[1][0]) + 1      # the DolphinBar's interfaces MI_00-MI_03 are slots 1-4
        fh = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0, None)
        if fh in (None, ctypes.c_void_p(-1).value):
            continue
        rep = (ctypes.c_ubyte * 22)(0x15, 0x00)
        if hid.HidD_SetOutputReport(ctypes.c_void_p(fh), rep, 22):
            live.append(slot)
        k32.CloseHandle(ctypes.c_void_p(fh))
    setupapi.SetupDiDestroyDeviceInfoList(ctypes.c_void_p(h))
    return sorted(set(live))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cemu", required=True, help="the Cemu folder (Cemu.exe)")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--game", help="the game about to start (folder, .rpx or file): the Wii Remote only where it takes one")
    ap.add_argument("--live", action="store_true", help="ask the DolphinBar now when AmPanel is not keeping wii-remotes.json")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    exe = os.path.join(a.cemu, "Cemu.exe")
    try:
        panel = json.load(open(os.path.join(a.manifest, "panel.json"), encoding="utf-8-sig"))
    except (OSError, ValueError):
        panel = {}
    try:
        slots = [int(s) for s in json.load(open(os.path.join(a.manifest, "wii-remotes.json"), encoding="utf-8-sig")).get("slots", [])]
    except (OSError, ValueError):
        slots = []
    if a.live and not ampanel_running():
        try:
            probed = probe_dolphinbar()
        except (OSError, ValueError, AttributeError):
            probed = None
        if probed is not None:
            print("Wii Remotes answering now (DolphinBar slots): %s" % (probed or "none"))
            slots = probed
    takes = game_takes_remote(a.game)
    if slots and takes is False:
        print("Cemu player 1: %s takes no Wii Remote - the GamePad (panel + pad) instead" % game_name(a.game))
        slots = []
    def players_2_4():
        # Wii U players 2-4 = Pro Controllers on the panel's player 2-4 keys + pads 2-4 (dl.cemu_players); a real Wii
        # Remote's file (tools/Set-DolphinControllers.ps1) is left to that tool
        for f in dl.cemu_players(exe, panel, dry_run=a.dry_run):
            print("Cemu: %s %s" % ("would write" if a.dry_run else "wrote", f))
    if not slots:
        f = None if a.dry_run else dl.cemu_profile(exe, panel)      # cemu_profile writes players 2-4 too
        print("Cemu player 1: Wii U GamePad = panel + pad (no Wii Remote synced)%s" % (" -> %s" % f if f else ""))
        if a.dry_run:
            players_2_4()
        return
    p1 = next((p for p in (panel.get("players") or []) if p.get("position") == "P1"), None) or {}
    keys = p1.get("keys") or {}
    kb = []
    for pad, mid in WIIMOTE_FROM_PAD.items():
        code = dl.vk(keys.get("P1" + dl.PAD[pad]))
        if code:
            kb.append((mid, code))
    # the remote's HOME (id 17) also on the pedestal's HOME button once panel.json "admin" HOME has its key
    home = dl.vk((panel.get("admin") or {}).get("HOME"))
    if home and dl.admin_does("wiiu", "HOME"):
        kb.append((17, home))
    for dname, ids in WIIMOTE_DIRS.items():
        for mid in ids:
            kb.append((mid, dl.vk(dl.DIRS[1][dname])))
    remote = block("Wiimote", str(slots[0] - 1), "Controller %d" % slots[0], REMOTE,
                   "\t\t<motion>true</motion>\n\t\t<rumble>1</rumble>\n")
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n<!-- ArcadeMaster: player 1 = the Wii Remote + the panel + the first pad '
           '(tools/Set-CemuPlayer1.py) -->\n<emulated_controller>\n\t<type>Wiimote</type>\n'
           + remote + block("Keyboard", "keyboard", "Keyboard", kb) + block("XInput", "0", "Controller 1", XINPUT)
           + "\t<device_type>1</device_type>\n</emulated_controller>\n")
    base = os.path.join(a.cemu, "portable") if os.path.isdir(os.path.join(a.cemu, "portable")) else a.cemu
    d = os.path.join(base, "controllerProfiles")
    f = os.path.join(d, "controller0.xml")
    print("Cemu player 1: Wii Remote + Nunchuk = remote (DolphinBar slot %d, motion, rumble) + panel + pad -> %s" % (slots[0], f))
    if a.dry_run:
        players_2_4()
        return
    os.makedirs(d, exist_ok=True)
    if os.path.exists(f) and not os.path.exists(f + ".am-bak") and "ArcadeMaster" not in open(f, encoding="utf-8", errors="replace").read():
        shutil.copy2(f, f + ".am-bak")
    open(f, "w", encoding="utf-8").write(xml)
    players_2_4()


if __name__ == "__main__":
    main()
