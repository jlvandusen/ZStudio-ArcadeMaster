r"""Cemu's controllers from what is plugged in right now (James 2026-12-06: "detect and auto configure this stuff when
its plugged in and online, if its not seen then default to keyboard"). Run before every Wii U game (tools\cemu\am-wiiu.bat)
and whenever a Wii Remote comes or goes (tools\Set-DolphinControllers.ps1).

controllerProfiles\ (in a portable Cemu's portable\ folder, else Cemu's own folder):
  controller0.xml    always the Wii U GamePad on the panel's P1 keys + the first XInput pad (New-DirectLaunchers.py
                     cemu_profile). Most Wii U games need a GamePad - with a Wii Remote in its place Mario Kart 8 took
                     no button at all (2026-12-06); a game that takes no remote simply ignores the remotes.
  controller1-3.xml  one per Wii Remote that is on, in DolphinBar slot order: the real remote on Cemu's Wiimote API, its
                     Nunchuk stick read directly (our Cemu build checks the calibration like Dolphin and follows the
                     attachment really plugged in). Cemu counts Wii Remotes apart from GamePads, so the first is the
                     game's Wii Remote 1. Without a remote: the Pro Controller on the panel's player 2-4 keys + pad
                     (cemu_players), or what that controller had before (kept in ArcadeMaster-before).
Which remotes are on: <manifest>\wii-remotes.json (AmPanel checks the DolphinBar every 5 s); --live asks the
DolphinBar itself when AmPanel is not running.
Pads (2026-12-06): each player reads an XInput slot that has a pad right now, first (New-DirectLaunchers.cemu_pad_order),
so a lone pad Windows put in slot 1 or 2 is still player 1's.
Light guns (2026-12-06): with a gun plugged in (<manifest>\guns.json), no real remote on, and a game that uses the Wii
Remote's pointer (tools\wiiu-pointer-games.json), controller1.xml is Wii Remote 1 aimed by the gun, and am-wiiu.env
says AM_WIIMOTE_MOUSE=1, which am-wiiu.bat puts in Cemu's environment: our Cemu (jlvandusen/Cemu) then reads the gun as
the remote's pointer, trigger = B, side button = A. A real Wii Remote always wins.
  python tools/Set-CemuPlayer1.py --cemu D:/ArcadeMaster/emulators/cemu-am --manifest D:/ArcadeMaster/manifest [--live] [--dry-run]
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
# the real remote's own buttons (api/Wiimote): Left 0, Right 1, Down 2, Up 3, + 4, 2 8, 1 9, B 10, A 11, - 12, HOME 15,
# C 16, Z 17; the Nunchuk stick's axes X+ 38, Y+ 39, X- 44, Y- 45
REMOTE = [(1, 11), (2, 10), (3, 9), (4, 8), (5, 17), (6, 16), (7, 4), (8, 12), (9, 3), (10, 2), (11, 0), (12, 1), (17, 15),
          (13, 39), (14, 45), (15, 44), (16, 38)]
AM_REMOTE = "ArcadeMaster Wii Remote"     # the profile name that marks a remote's file as ours (as Set-DolphinControllers had)


def block(api, uuid, name, pairs, extra=""):
    entries = "".join("\t\t\t<entry>\n\t\t\t\t<mapping>%d</mapping>\n\t\t\t\t<button>%d</button>\n\t\t\t</entry>\n" % m
                      for m in sorted(pairs))
    return ("\t<controller>\n\t\t<api>%s</api>\n\t\t<uuid>%s</uuid>\n\t\t<display_name>%s</display_name>\n%s"
            "\t\t<axis>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</axis>\n"
            "\t\t<rotation>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</rotation>\n"
            "\t\t<trigger>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</trigger>\n"
            "\t\t<mappings>\n%s\t\t</mappings>\n\t</controller>\n") % (api, uuid, name, extra, entries)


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


def xinput_connected():
    """the XInput slots (0-3) with a pad plugged in right now - an Xbox pad, a PS3 / PS4 pad through its driver, or a plain
    USB pad through AmPads - or None when this cannot be asked (not Windows, no XInput DLL)."""
    if os.name != "nt":
        return None
    import ctypes
    for dll in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
        try:
            x = ctypes.WinDLL(dll)
            break
        except OSError:
            continue
    else:
        return None
    state = (ctypes.c_ubyte * 16)()          # XINPUT_STATE: packet number + XINPUT_GAMEPAD (16 bytes)
    return [i for i in range(4) if x.XInputGetState(i, ctypes.byref(state)) == 0]


AM_GUN = "ArcadeMaster Light Gun Wii Remote"     # the profile name that marks a gun's Wii Remote file as ours


def gun_game(game, spec_file=os.path.join(HERE, "wiiu-pointer-games.json")):
    """True when the Wii U game about to start uses the Wii Remote's pointer (tools/wiiu-pointer-games.json): only those
    get the light gun as Wii Remote 1 - the rest keep the panel's Pro Controller for player 2."""
    if not game:
        return False
    try:
        spec = json.load(open(spec_file, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    import re
    g = game.replace("\\", "/")
    return any(re.search(e["match"], g) for e in spec.get("games", []) if e.get("match"))


def gun_remote_xml(panel):
    """controller1.xml for a light gun: an emulated Wii Remote on the keyboard whose pointer is the gun (our Cemu reads
    the mouse for it when AM_WIIMOTE_MOUSE=1: trigger = B, side button = A). Player 1's panel keys give the rest: stick =
    d-pad, START = +, COIN = -, buttons 1 / 2 = 1 / 2."""
    p1 = next((p for p in (panel.get("players") or []) if p.get("position") == "P1"), None) or {}
    keys = p1.get("keys") or {}
    maps = []
    for mid, name in ((7, "P1START"), (8, "P1COIN"), (3, "P1B1"), (4, "P1B2")):
        code = dl.vk(keys.get(name))
        if code:
            maps.append((mid, code))
    for mid, d in ((9, "up"), (10, "down"), (11, "left"), (12, "right")):
        code = dl.vk(dl.DIRS[1][d])
        if code:
            maps.append((mid, code))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- ArcadeMaster: a light gun as Wii Remote 1 - the pointer and trigger '
            'come from the gun (AM_WIIMOTE_MOUSE=1), the rest from player 1\'s panel keys (tools/Set-CemuPlayer1.py) -->\n'
            '<emulated_controller>\n\t<type>Wiimote</type>\n\t<profile>%s</profile>\n' % AM_GUN
            + block("Keyboard", "keyboard", "Keyboard", maps) + "\t<device_type>0</device_type>\n</emulated_controller>\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cemu", required=True, help="the Cemu folder (Cemu.exe)")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--game", help="the game about to start (shown in the log only)")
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
    base = os.path.join(a.cemu, "portable") if os.path.isdir(os.path.join(a.cemu, "portable")) else a.cemu
    d = os.path.join(base, "controllerProfiles")
    bak = os.path.join(d, "ArcadeMaster-before")
    # Controllers 2-4: one per Wii Remote that is on, in DolphinBar slot order. Cemu counts Wii Remotes apart from the
    # GamePad, so the first of them is the game's Wii Remote 1 whichever controller number holds it. A controller whose
    # remote went gets back what it had (kept in ArcadeMaster-before), else the panel's Pro Controller below.
    done = []
    # A light gun (guns.json, kept by Set-GunControls.py on every plug-in) aims Wii Remote 1 in a game that uses the
    # pointer, when no real remote is on: a real remote always wins. Our Cemu reads the gun for the pointer only with
    # AM_WIIMOTE_MOUSE=1, which am-wiiu.bat takes from am-wiiu.env.
    try:
        guns = json.load(open(os.path.join(a.manifest, "guns.json"), encoding="utf-8-sig")).get("guns") or []
    except (OSError, ValueError):
        guns = []
    gun = bool(guns) and not slots and gun_game(a.game)
    for i in range(3):
        f = os.path.join(d, "controller%d.xml" % (i + 1))
        cur = open(f, encoding="utf-8", errors="replace").read() if os.path.exists(f) else ""
        ours = "<profile>%s</profile>" % AM_REMOTE in cur or "<profile>%s</profile>" % AM_GUN in cur
        if i == 0 and gun:
            xml = gun_remote_xml(panel)
            if cur != xml:
                done.append("Controller 2 = Wii Remote 1 aimed by the light gun (%d gun(s) plugged in)" % len(guns))
                if not a.dry_run:
                    os.makedirs(bak, exist_ok=True)
                    if cur.strip() and not ours and not os.path.exists(os.path.join(bak, os.path.basename(f))):
                        shutil.copy2(f, os.path.join(bak, os.path.basename(f)))
                    open(f, "w", encoding="utf-8", newline="\n").write(xml)
        elif i < len(slots):
            slot = slots[i]
            xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- ArcadeMaster: the real Wii Remote in DolphinBar slot %d + its '
                   'Nunchuk (tools/Set-CemuPlayer1.py) -->\n<emulated_controller>\n\t<type>Wiimote</type>\n'
                   '\t<profile>%s</profile>\n' % (slot, AM_REMOTE)
                   + block("Wiimote", str(slot - 1), "Controller %d" % slot, REMOTE,
                           "\t\t<motion>true</motion>\n\t\t<rumble>1</rumble>\n")
                   + "\t<device_type>1</device_type>\n</emulated_controller>\n")
            if cur != xml:
                done.append("Controller %d = Wii Remote + Nunchuk in DolphinBar slot %d" % (i + 2, slot))
                if not a.dry_run:
                    os.makedirs(bak, exist_ok=True)
                    if cur.strip() and not ours and not os.path.exists(os.path.join(bak, os.path.basename(f))):
                        shutil.copy2(f, os.path.join(bak, os.path.basename(f)))
                    open(f, "w", encoding="utf-8", newline="\n").write(xml)
        elif ours:
            b = os.path.join(bak, os.path.basename(f))
            done.append("Controller %d %s (no remote)" % (i + 2, "back to what it had" if os.path.exists(b) else "to the panel"))
            if not a.dry_run:
                if os.path.exists(b):
                    shutil.move(b, f)
                else:
                    os.remove(f)
    # Controller 1: always the Wii U GamePad on the panel's P1 keys + the first pad - most Wii U games (Mario Kart 8
    # first of all) need a GamePad, and one that takes no Wii Remote just ignores the remotes. Players 2-4 without a
    # remote: Pro Controllers on the panel (cemu_profile writes those too and leaves the remotes' files alone).
    # pads: each player gets a pad that is really plugged in (cemu_pad_order), not always XInput slot 0 / 1 / 2 / 3
    pads = xinput_connected()
    order = dl.cemu_pad_order(pads)
    if a.dry_run:
        print("Cemu controller 1: Wii U GamePad = panel + pad (would write)")
        for f in dl.cemu_players(exe, panel, dry_run=True, pad_order=order):
            print("Cemu: would write %s" % f)
    else:
        f = dl.cemu_profile(exe, panel, pad_order=order)
        print("Cemu controller 1: Wii U GamePad = panel + pad%s" % (" -> %s" % f if f else ""))
        # what am-wiiu.bat puts in Cemu's environment for this game
        with open(os.path.join(a.cemu, "am-wiiu.env"), "w", encoding="ascii", newline="\r\n") as fh:
            fh.write("AM_WIIMOTE_MOUSE=%d\n" % (1 if gun else 0))
    print("Cemu pads: %s" % ("XInput slot(s) %s plugged in; players 1-4 read slots %s"
                             % (", ".join(map(str, pads)), ", ".join(map(str, order))) if pads
                             else "none plugged in" if pads is not None else "not known here (slots 0-3 in order)"))
    print("Cemu Wii Remotes: %s" % ("%d (slot %s)" % (len(slots), ", ".join(map(str, slots))) if slots else "none on"))
    print("Cemu light gun: %s" % ("aims Wii Remote 1 (AM_WIIMOTE_MOUSE=1)" if gun
                                  else "not used (%s)" % ("a real Wii Remote is on" if guns and slots else
                                                         "this game does not use the pointer" if guns else "no gun plugged in")))
    for x in done:
        print("  " + x)

if __name__ == "__main__":
    main()
