r"""Direct launchers: the frontend starts the emulator itself. RetroBat's emulatorLauncher.exe is never used (James
2026-11-30: "WE DO NOT WANT TO USE RETROBAT"); a RetroBat folder is at most where emulator and game files came from.

James 2026-11-27: "not require retrobat and use their default emulators, retrobat is just a frontend not the emulator".
For every collection that still names a RetroBat launcher (launcher = AM_RB_<system>, an old import), or that carries
the "# direct launcher for <system>" marker (made by Import-RetroBatSystems.py / New-ListsFromDiscovery.py), and a
system this tool knows, it writes launchers.windows\AM_DL_<system>.conf that runs the emulator directly, keeps the
game hooks (pre/post lines) of the list's current launcher, and points the collection at it. A list in
<manifest>\launchers-lock.json keeps its launcher unless --relock (tools/lib/am_launchers.py). Lists whose launcher is
anything else (a hand-made AM_DL_*, the build's own) are never touched. --revert is refused.

Standalone first (James 2026-11-30: "Reduce need for RetroArch"): a system with a standalone emulator found on this PC
runs it (STANDALONE: Mesen 2 for NES / SNES / Game Boy / GBA / PC Engine / Master System / Game Gear / SG-1000 /
ColecoVision / WonderSwan, DuckStation for PlayStation, Flycast for Dreamcast / Naomi / Atomiswave, ...); RetroArch +
a core only when none is found, or the emulator cannot open the list's game files, or the cabinet says so in
<manifest>\systems-cabinet.json:  {"saturn": {"prefer": "retroarch"}}  ("prefer" = "retroarch", "standalone" - the
default - or an emulator name such as "duckstation"; "core" = the RetroArch core to use). Never an emulator inside a
RetroBat folder. Standalone emulators get the panel's keys from tools/Set-EmulatorPanelKeys.py (run at the end).

RetroArch: ArcadeMaster's own <root>\emulators\retroarch (root = two levels above the frontend folder) whenever it has
the core - executable, -L core and currentDirectory all from there; only otherwise another install, and never one
inside a RetroBat folder while ArcadeMaster's exists. Our settings go in <manifest>\emulators\retroarch-am.cfg,
appended with --appendconfig (the install's retroarch.cfg is not touched): borderless full screen, the panel's keys from
<manifest>\panel.json for players 1-4 in the "bottom row" layout, and RetroArch's hotkeys locked behind F12 (its
defaults sit on panel keys: F5-F7 are player 3's buttons, R / F player 2's stick, Space player 1's B3, H player 4's B3).
Leaving a game stays with AmPanel's exit guard (hold Esc). The functions load() / direct_conf() / ports_launchers()
are shared with the list makers, so a new list gets its direct launcher when it is made.
  python -u tools/New-DirectLaunchers.py --retrofe <root>/frontend/<build> --manifest <root>/manifest
         [--systems snes,nes] [--dry-run] [--relock]
"""
import argparse
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
import am_launchers  # noqa: E402  the launcher lock + guard rails (tools/lib/am_launchers.py)
import am_folder_games  # noqa: E402  systems whose games are folders (PlayStation 3), listed through include.txt

# system -> RetroArch cores in order of preference (the first one installed is used)
CORES = {
    "nes": ["mesen", "nestopia", "fceumm"], "snes": ["snes9x", "bsnes"], "gb": ["gambatte", "sameboy", "mgba"],
    "gbc": ["gambatte", "sameboy", "mgba"], "gba": ["mgba"], "megadrive": ["genesis_plus_gx", "picodrive"],
    "mastersystem": ["genesis_plus_gx", "picodrive"], "gamegear": ["genesis_plus_gx"], "sg-1000": ["genesis_plus_gx"],
    "sega32x": ["picodrive"], "segacd": ["genesis_plus_gx", "picodrive"], "pcengine": ["mednafen_pce_fast", "mednafen_pce"],
    "pcenginecd": ["mednafen_pce_fast", "mednafen_pce"], "supergrafx": ["mednafen_pce"], "atari2600": ["stella"],
    "atari7800": ["prosystem"], "atarilynx": ["handy"], "jaguar": ["virtualjaguar"], "ngp": ["mednafen_ngp"],
    "ngpc": ["mednafen_ngp"], "psx": ["swanstation", "mednafen_psx_hw", "pcsx_rearmed"], "n64": ["mupen64plus_next", "parallel_n64"],
    "nds": ["melonds", "desmume"], "wswan": ["mednafen_wswan"], "wswanc": ["mednafen_wswan"], "c64": ["vice_x64sc", "vice_x64"],
    "amiga500": ["puae"], "amiga1200": ["puae"], "amigacd32": ["puae"], "msx1": ["bluemsx"], "msx2": ["bluemsx"],
    "zxspectrum": ["fuse"], "amstradcpc": ["cap32"], "colecovision": ["gearcoleco", "bluemsx"], "intellivision": ["freeintv"],
    "vectrex": ["vecx"], "3do": ["opera"], "virtualboy": ["mednafen_vb"], "saturn": ["mednafen_saturn", "kronos", "yabasanshiro"],
    # RetroBat's own names for the same systems
    "lynx": ["handy"], "sg1000": ["genesis_plus_gx"], "neogeo": ["fbneo"], "amiga": ["puae"], "msx": ["bluemsx"],
    "fbneo": ["fbneo"], "dreamcast": ["flycast"], "naomi": ["flycast"], "atomiswave": ["flycast"],
    "atari5200": ["a5200", "atari800"], "atari800": ["atari800"], "neogeocd": ["neocd"], "atarist": ["hatari"],
    # arcade boards LaunchBox keeps apart (tools/Import-Folder.py), all FinalBurn Neo sets; Naomi 2 on Flycast
    "cps1": ["fbneo"], "cps2": ["fbneo"], "cave": ["fbneo"], "toaplan": ["fbneo"], "kaneko": ["fbneo"],
    "seibu": ["fbneo"], "videosystem": ["fbneo"], "technos": ["fbneo"], "irem": ["fbneo"], "segasys16": ["fbneo"],
    "segaxboard": ["fbneo"], "segayboard": ["fbneo"],
}
# standalone emulators. system -> [(emulator in discovery.json, exe file name, arguments[, options])], the first one
# found wins (ArcadeMaster's own emulators folder first; never one inside a RetroBat folder or an am-update-backup).
# {rom} = the game file, {name} = its name without the extension, {dir} = the game's folder, {w} {h} = the main
# screen's size. Each emulator's own command-line options for a full-screen batch start.
# options: {"exts": [...]} = the game files the emulator can open; a list whose folder holds games but none of these
# falls back to RetroArch (Mesen 2.1.1 opens PC Engine CD .cue only - the pedestal's PC Engine CD games are .chd).
# James 2026-11-30: "Reduce need for RetroArch" - a system with a standalone emulator runs it; RetroArch + a core only
# when none is found, or when <manifest>\systems-cabinet.json says {"<system>": {"prefer": "retroarch"}} (prefs()).
#
# Mesen 2.1.1 (SourMesen/Mesen2, UI/Utilities/CommandLineHelper.cs at tag 2.1.1): --fullscreen, --doNotSaveSettings
# (our settings.json from tools/Set-EmulatorPanelKeys.py stays as written); a game file is any argument that exists.
# Systems from Core/Shared/RomInfo.h RomFormat + the 2.1.0 / 2.1.1 release notes: NES (+FDS), SNES, GB / GBC, GBA,
# PC Engine / SuperGrafx (by CRC or .sgx) / CD-ROM (.cue), Master System, Game Gear, SG-1000, ColecoVision, WonderSwan
# (Color). Its file types: UI/Utilities/FileDialogHelper.cs.
MESEN_EXTS = ["sfc", "fig", "smc", "bs", "st", "nes", "fds", "qd", "unif", "unf", "studybox", "gb", "gbc", "gbx", "pce",
              "sgx", "cue", "sms", "gg", "sg", "col", "gba", "ws", "wsc", "zip", "7z"]
#
# Bezels (James 2026-11-30, "option 1"): these emulators have no overlay of their own, so AmPanel draws the system's
# bezel round them (src/panel/BezelLayer.cs). For that the emulator starts WINDOWED - option "window" = its arguments
# for a plain window - and AmPanel takes the border off and puts the window over the bezel's picture area. {vx} {vy}
# {vw} {vh} = that area on the main screen. The systems this applies to are written to
# <manifest>\emulators\bezels\layer.json (layer_set).
# Mesen 2.1.1 is the exception: started WITHOUT --fullscreen it opens its window but never loads the game named on the
# command line (pedestal 2026-11-30: still the recent-games screen after 50 s; with --fullscreen the same file runs).
# Its full screen is a borderless window, not exclusive (UseExclusiveFullscreen = false in its settings.json), so it
# keeps --fullscreen and AmPanel moves that borderless window into the bezel's picture area.
MESEN_WINDOW = '--fullscreen --doNotSaveSettings "{rom}"'
MESEN = [("mesen", "Mesen.exe", '--fullscreen --doNotSaveSettings "{rom}"', {"exts": MESEN_EXTS, "window": MESEN_WINDOW})]
MESEN_CD = [("mesen", "Mesen.exe", '--fullscreen --doNotSaveSettings "{rom}"', {"exts": ["cue"], "window": MESEN_WINDOW})]
# Flycast (flyinghead/flycast): -config section:key=value overrides emu.cfg for this run only. No window size: Flycast
# multiplies it by the screen scaling (2810 x 2100 came up 5646 x 4271 on the pedestal's 4K screen at 200 %);
# AmPanel sizes the window anyway
FLYCAST_WINDOW = {"window": '-config window:fullscreen=no -config window:maximized=no "{rom}"'}
# PCSX2 (its -help): -batch, -nogui; without -fullscreen the game opens in a window
PCSX2_WINDOW = {"window": '-batch -nogui "{rom}"'}
# Dolphin: -C overrides a setting for this run; RenderToMain off = the game in its own window (the main window stays
# hidden in batch mode)
DOLPHIN_WINDOW = {"window": '-b -C Dolphin.Display.Fullscreen=False -C Dolphin.Display.RenderToMain=False -e "{rom}"'}
# Supermodel (its -help): -borderless = a window with no border; -res = the picture size, -window-pos = its place. Not
# -wide-screen: the picture sits in a 4:3 bezel window. Model 2 (m2emulator) has no switch for a window (its
# EMULATOR.INI decides), so it stays full screen with no bezel.
# DuckStation (stenzek/duckstation, its own -help): -batch = exit when the game powers off, -fullscreen,
# -- = the rest is the file name. Not -nogui: with it the game's window never showed on the pedestal (2026-11-30)
DUCKSTATION = [("duckstation", "duckstation-qt-x64-ReleaseLTCG.exe", '-batch -fullscreen -- "{rom}"')]
STANDALONE = {
    "nes": MESEN, "snes": MESEN, "gb": MESEN, "gbc": MESEN, "gba": MESEN, "pcengine": MESEN, "supergrafx": MESEN,
    "pcenginecd": MESEN_CD, "mastersystem": MESEN, "gamegear": MESEN, "sg1000": MESEN, "sg-1000": MESEN,
    "colecovision": MESEN, "wswan": MESEN, "wswanc": MESEN,
    "psx": DUCKSTATION,
    # MAME: the set name, with the game's own folder as its ROM path (a found MAME folder is not always MAME's own roms)
    # More Arcade Boards: arcade sets made for the NEWEST MAME (tools/Import-GamePacks.py -> <library>\mame-more, 2026-11-29: System 22, Model 1,
    # ZN-1, Konami boards ...) - beside the frontend's old MAME 0.196 list, so neither breaks the other's sets
    "morearcade": [("mame", "mame.exe", '-skip_gameinfo -rompath "{dir}" {name}'), ("mame", "mame64.exe", '-skip_gameinfo -rompath "{dir}" {name}')],
    "mame": [("mame", "mame.exe", '-skip_gameinfo -rompath "{dir}" {name}'), ("mame", "mame64.exe", '-skip_gameinfo -rompath "{dir}" {name}')],
    # CPS-3 sets come with their CD image (<set>\<disc>.chd beside <set>.zip): MAME's, not FinalBurn Neo's
    "cps3": [("mame", "mame64.exe", '-skip_gameinfo -rompath "{dir}" {name}'), ("mame", "mame.exe", '-skip_gameinfo -rompath "{dir}" {name}')],
    "model2": [("m2emulator", "emulator_multicpu.exe", '"{name}"'), ("m2emulator", "EMULATOR.EXE", '"{name}"')],
    "model3": [("supermodel", "supermodel.exe", '-res={w},{h} -fullscreen -wide-screen "{rom}"',
                {"window": '-res={vw},{vh} -borderless -window-pos={vx},{vy} "{rom}"'})],
    "gamecube": [("dolphin", "Dolphin.exe", '-b -C Dolphin.Display.Fullscreen=True -e "{rom}"', DOLPHIN_WINDOW)],
    "wii": [("dolphin", "Dolphin.exe", '-b -C Dolphin.Display.Fullscreen=True -e "{rom}"', DOLPHIN_WINDOW)],
    "ps2": [("pcsx2", "pcsx2-qt.exe", '-batch -fullscreen -nogui "{rom}"', PCSX2_WINDOW), ("pcsx2", "pcsx2-qtx64.exe", '-batch -fullscreen -nogui "{rom}"', PCSX2_WINDOW)],
    "psp": [("ppsspp", "PPSSPPWindows64.exe", '--fullscreen "{rom}"')],
    "wiiu": [("cemu", "Cemu.exe", '-f -g "{rom}"')],
    # PlayStation 3: RPCS3 through tools/rpcs3/am-ps3.bat (copied beside rpcs3.exe, see standalone_conf), which turns
    # the game folder into the full path of its PS3_GAME\USRDIR\EBOOT.BIN. RPCS3's own options (RPCS3/rpcs3,
    # rpcs3/rpcs3.cpp): --no-gui, --fullscreen (only with --no-gui), then the game. The firmware (PS3UPDAT.PUP) is
    # installed once by tools/Set-EmulatorBios.ps1 -Apply.
    "ps3": [("rpcs3", "rpcs3.exe", '--no-gui --fullscreen "{rom}"')],
    # Switch: Ryujinx (Ryubing, the maintained fork Update-Emulators installs) first, then the yuzu family (yuzu is dead;
    # Eden / Citron keep its command line)
    "switch": [("ryujinx", "Ryujinx.exe", '--fullscreen "{rom}"'), ("yuzu", "eden.exe", '-f -g "{rom}"'), ("yuzu", "citron.exe", '-f -g "{rom}"'),
               ("yuzu", "yuzu.exe", '-f -g "{rom}"'), ("yuzu", "suyu.exe", '-f -g "{rom}"')],
    "xbox": [("xemu", "xemu.exe", '-full-screen -dvd_path "{rom}"')],
    # Xbox 360: Xenia-Edge first (Batocera 44's pick, Update-Emulators -Update xenia), then Canary, then the old Xenia
    "xbox360": [("xenia", "xenia_edge.exe", '--fullscreen "{rom}"'), ("xenia", "xenia_canary.exe", '--fullscreen "{rom}"'), ("xenia", "xenia.exe", '--fullscreen "{rom}"')],
    "dreamcast": [("flycast", "flycast.exe", '-config window:fullscreen=yes "{rom}"', FLYCAST_WINDOW)],
    "naomi": [("flycast", "flycast.exe", '-config window:fullscreen=yes "{rom}"', FLYCAST_WINDOW)],
    "atomiswave": [("flycast", "flycast.exe", '-config window:fullscreen=yes "{rom}"', FLYCAST_WINDOW)],
    # Naomi 2: standalone Flycast only (2.0 and later; RetroArch's older Flycast cores do not run it)
    "naomi2": [("flycast", "flycast.exe", '-config window:fullscreen=yes "{rom}"', FLYCAST_WINDOW)],
    # -localdata: BigPEmu keeps its settings in userdata\ beside the program (ReadMe.txt, "Added -localdata as a command
    # line option"); without it, it read an empty %APPDATA%\BigPEmu and played on its defaults (pedestal audit 2026-12-05)
    "jaguarcd": [("bigpemu", "BigPEmu.exe", '"{rom}" -localdata')],
    "3ds": [("citra", "azahar.exe", '-f "{rom}"'), ("citra", "citra-qt.exe", '-f "{rom}"'), ("citra", "lime3ds-gui.exe", '-f "{rom}"')],
}


def screen_size():
    import ctypes
    try:
        ctypes.windll.user32.SetProcessDPIAware()
        return ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
    except Exception:
        return 1920, 1080


# RetroBat's "bottom row" panel layout: retropad button -> panel button (1-8, START, COIN); shared with the controls
# cards and the button lights
from system_buttons import PAD, admin_does, emu_fields

# bezels (James 2026-11-27: "Snes needs bezels"): RetroBat's decoration sets, a png per system and a .info that says
# where the game's picture goes. Not for arcade lists (vertical games would sit in a sideways frame).
NEWEST = {"morearcade"}
NO_BEZEL = {"morearcade", "fbneo", "naomi", "naomi2", "atomiswave", "mame", "neogeo", "nds", "3ds", "cps1", "cps2", "cps3", "cave",
            "toaplan", "kaneko", "seibu", "videosystem", "technos", "irem", "segasys16", "segaxboard", "segayboard"}   # + two-screen handhelds: own layouts
# panel.json key names -> RetroArch key names
KEYNAME = {"LCONTROL": "ctrl", "RCONTROL": "rctrl", "LALT": "alt", "RALT": "ralt", "LSHIFT": "shift", "RSHIFT": "rshift",
           "SPACE": "space", "BACKSLASH": "backslash", "SLASH": "slash", "ENTER": "enter", "TAB": "tab"}
# the I-PAC's stick keys (panel.json lists buttons only). Players 3 / 4 are keyboard keys too on a 4-player I-PAC panel
# (the pedestal's controls audit, 2026-11-29: P3 / P4 had buttons but NO stick in every RetroArch list). Their keys are
# read from the frontend MAME's cfg\default.cfg (set up against the real panel); these are the fallback - the pedestal's.
DIRS = {1: {"up": "up", "down": "down", "left": "left", "right": "right"}, 2: {"up": "r", "down": "f", "left": "d", "right": "g"},
        3: {"up": "equals", "down": "minus", "left": "comma", "right": "period"},
        4: {"up": "y", "down": "n", "left": "v", "right": "u"}}
MAME_RA = {"EQUALS": "equals", "MINUS": "minus", "COMMA": "comma", "STOP": "period", "SLASH": "slash", "BACKSLASH": "backslash",
           "COLON": "semicolon", "QUOTE": "quote", "OPENBRACE": "leftbracket", "CLOSEBRACE": "rightbracket", "UP": "up",
           "DOWN": "down", "LEFT": "left", "RIGHT": "right", "ENTER": "enter", "SPACE": "space", "TAB": "tab"}


def stick_keys_from_mame(retrofe):
    """P1-P4 stick keys from the frontend MAME's default.cfg (KEYCODE_X), as RetroArch key names; {} when none"""
    out = {}
    for f in (os.path.join(retrofe, "emulators", "mame", "cfg", "default.cfg"), os.path.join(retrofe, "emulators", "MAME", "cfg", "default.cfg")):
        if not os.path.exists(f):
            continue
        t = open(f, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r'<port type="P([1-4])_JOYSTICK_(UP|DOWN|LEFT|RIGHT)">\s*<newseq type="standard">\s*KEYCODE_(\w+)', t):
            k = m.group(3).upper()
            name = MAME_RA.get(k) or (("num" + k) if k.isdigit() else k.lower() if len(k) == 1 else None)
            if name:
                out.setdefault(int(m.group(1)), {})[m.group(2).lower()] = name
        break
    return out
# every RetroArch hotkey that is a single key by default: behind F12 (input_enable_hotkey) so panel keys never fire them
HOTKEYS = ["input_exit_emulator", "input_save_state", "input_load_state", "input_state_slot_increase", "input_state_slot_decrease",
           "input_toggle_fullscreen", "input_pause_toggle", "input_frame_advance", "input_rewind", "input_hold_fast_forward",
           "input_toggle_fast_forward", "input_hold_slowmotion", "input_toggle_slowmotion", "input_screenshot", "input_shader_next",
           "input_shader_prev", "input_audio_mute", "input_movie_record", "input_reset", "input_volume_up", "input_volume_down",
           "input_disk_eject_toggle", "input_disk_next", "input_disk_prev", "input_cheat_toggle", "input_cheat_index_plus",
           "input_cheat_index_minus", "input_fps_toggle", "input_netplay_game_watch", "input_grab_mouse_toggle",
           "input_game_focus_toggle", "input_osk_toggle", "input_recording_toggle", "input_streaming_toggle", "input_ai_service"]


def keyname(k):
    k = (k or "").upper()
    if k in KEYNAME:
        return KEYNAME[k]
    if len(k) == 1 and k.isdigit():
        return "num" + k
    return k.lower()


# Xbox names (panel.json "xinput", catalog/input-families.json) -> RetroArch's XInput button numbers
RA_XI = {"A": 0, "B": 1, "X": 2, "Y": 3, "LB": 4, "RB": 5, "Start": 6, "Back": 7, "LS": 8, "RS": 9}   # RetroArch's autoconfig/xinput


def joystick_player_lines(n, p):
    """RetroArch lines for a panel player who is not on keyboard keys (panel.json players[].input / device / joy /
    xinput, written by tools/Set-CabinetInput.ps1): the device kept on this player's port (input_playerN_reserved_device,
    its USB id and name) and, for a joystick encoder, its buttons - a fallback for the autoconfig file
    Set-CabinetInput writes, and the only binds for a two-player board (Xin-Mo), whose two players share one device."""
    dev = p.get("device") or {}
    out = []
    usb = (dev.get("usb") or "").lower()
    if usb and not dev.get("shared"):
        out += ['input_player%d_reserved_device = "%s %s"' % (n, usb, dev.get("name", "")),
                'input_player%d_device_reservation_type = "2"' % n]
    joy = {k[len("P%d" % n):]: v for k, v in (p.get("joy") or {}).items() if k.startswith("P%d" % n) and isinstance(v, int)}
    for pad, btn in PAD.items():
        if btn in joy:
            out.append('input_player%d_%s_btn = "%d"' % (n, pad, joy[btn] - 1))
    xi = {k[len("P%d" % n):]: v for k, v in (p.get("xinput") or {}).items() if k.startswith("P%d" % n)}
    for pad, btn in PAD.items():
        v = xi.get(btn)
        if v in RA_XI:
            out.append('input_player%d_%s_btn = "%d"' % (n, pad, RA_XI[v]))
        elif v in ("LT", "RT"):
            out.append('input_player%d_%s_axis = "+%d"' % (n, pad, 4 if v == "LT" else 5))
    stick = (p.get("joy") or {}).get("STICK") or (p.get("xinput") or {}).get("STICK")
    if stick in ("axes", "axes2"):
        a = 0 if stick == "axes" else 2
        out += ['input_player%d_up_axis = "-%d"' % (n, a + 1), 'input_player%d_down_axis = "+%d"' % (n, a + 1),
                'input_player%d_left_axis = "-%d"' % (n, a), 'input_player%d_right_axis = "+%d"' % (n, a)]
    elif stick:
        out += ['input_player%d_%s_btn = "h0%s"' % (n, d, d) for d in ("up", "down", "left", "right")]
    if dev.get("shared") and dev.get("joy"):
        out.append('input_player%d_joypad_index = "%d"' % (n, int(dev["joy"]) - 1))   # DirectInput order; check in RetroArch
    return out


def retroarch_cfg(manifest, panel, retrofe=None):
    lines = ['# ArcadeMaster (tools/New-DirectLaunchers.py): appended to RetroArch with --appendconfig - do not edit',
             'video_fullscreen = "true"', 'video_windowed_fullscreen = "true"', 'pause_nonactive = "false"',
             'config_save_on_exit = "false"', 'menu_show_quit_retroarch = "true"', 'input_enable_hotkey = "f12"',
             # RetroBat writes its last system's bezel and aspect into retroarch.cfg (an Amiga bezel showed round a SNES
             # game): no overlay, the core's own aspect
             'input_overlay_enable = "false"', 'input_overlay = ""', 'video_aspect_ratio_auto = "true"',
             'aspect_ratio_index = "22"', 'video_shader_enable = "false"',
             # pads (Xbox, PS3 / PS4 through ScpToolkit / DS4Windows) set themselves up next to the panel's keys:
             # RetroBat turns this off and writes its own binds at each launch
             'input_autodetect_enable = "true"', 'input_joypad_driver = "xinput"']
    lines += ['%s = "nul"' % h for h in HOTKEYS if h != "input_exit_emulator"]
    lines.append('input_exit_emulator = "escape"')   # with F12 held; AmPanel's hold-Esc exit is the everyday way out
    # ArcadeMaster's own BIOS folder (tools/Import-Folder.py gathers every imported RetroArch's BIOS files there): the
    # Lynx boot ROM, the 5200 BIOS ... whichever RetroArch had them
    bios = os.path.join(os.path.dirname(os.path.normpath(manifest)), "bios")
    if os.path.isdir(bios):
        lines.append('system_directory = "%s"' % bios)
    learned = stick_keys_from_mame(retrofe) if retrofe else {}
    for p in (panel.get("players") or []):
        n = int(re.sub(r"\D", "", p.get("position", "P1")) or 1)
        keys = p.get("keys") or {}
        for pad, btn in PAD.items():
            k = keys.get("P%d%s" % (n, btn))
            if k:
                lines.append('input_player%d_%s = "%s"' % (n, pad, keyname(k)))
        if p.get("input") in ("joystick", "xinput", "sdl"):
            lines += joystick_player_lines(n, p)           # a player on a joystick encoder / stick / pad (Set-CabinetInput)
            continue
        sticks = dict(DIRS.get(n, {}))
        sticks.update(learned.get(n, {}))                  # the panel's own keys, as the frontend MAME has them
        for d, k in sticks.items():
            lines.append('input_player%d_%s = "%s"' % (n, d, k))
    p = os.path.join(manifest, "emulators", "retroarch-am.cfg")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return p


def read_info(path):
    """A decoration's .info: JSON, or the name of another .info to use (RetroBat: "default_4_3.info", "../x.info")."""
    for _ in range(4):
        if not os.path.exists(path):
            return None
        t = open(path, encoding="utf-8-sig", errors="replace").read().strip()
        if t.startswith("{"):
            try:
                return json.loads(t)
            except ValueError:
                return None
        path = os.path.normpath(os.path.join(os.path.dirname(path), t))
    return None


def bezel_cfg(manifest, deco, sysname, screen):
    """<manifest>\\emulators\\bezels\\<system>.cfg (the overlay) and retroarch-am-<system>.cfg (appended after
    retroarch-am.cfg: overlay on, the picture in the bezel's window). None when the set has no bezel for it."""
    if not deco or sysname in NO_BEZEL:
        return None
    png = os.path.join(deco, sysname + ".png")
    info = read_info(os.path.join(deco, sysname + ".info")) or read_info(os.path.join(deco, "default_4_3.info"))
    if not os.path.exists(png) or not info:
        return None
    try:
        iw, ih = float(info["width"]), float(info["height"])
        l, r, t, b = (float(info.get(k, 0)) for k in ("left", "right", "top", "bottom"))
    except (KeyError, ValueError, TypeError):
        return None
    sw, sh = screen
    x, y = round(l * sw / iw), round(t * sh / ih)
    w, h = round(sw - (l + r) * sw / iw), round(sh - (t + b) * sh / ih)
    bdir = os.path.join(manifest, "emulators", "bezels")
    os.makedirs(bdir, exist_ok=True)
    ov = os.path.join(bdir, sysname + ".cfg")
    open(ov, "w", encoding="utf-8").write(
        "overlays = 1\n" 'overlay0_overlay = "%s"\n' "overlay0_full_screen = true\n" "overlay0_normalized = true\n"
        "overlay0_descs = 0\n" % png)
    lines = ['# ArcadeMaster: the %s bezel (tools/New-DirectLaunchers.py) - do not edit' % sysname,
             'input_overlay_enable = "true"', 'input_overlay = "%s"' % ov, 'input_overlay_opacity = "1.000000"',
             'input_overlay_scale = "1.000000"', 'input_overlay_scale_landscape = "1.000000"',
             'input_overlay_auto_scale = "false"', 'input_overlay_enable_autopreferred = "false"',
             'input_overlay_show_mouse_cursor = "false"', 'input_overlay_hide_in_menu = "true"',
             'video_aspect_ratio_auto = "false"', 'aspect_ratio_index = "23"', 'video_scale_integer = "false"',
             'custom_viewport_x = "%d"' % x, 'custom_viewport_y = "%d"' % y,
             'custom_viewport_width = "%d"' % w, 'custom_viewport_height = "%d"' % h]
    p = os.path.join(manifest, "emulators", "retroarch-am-%s.cfg" % sysname)
    open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return p


# Cemu (Wii U GamePad) button ids, from Cemu's VPADController
# retropad -> Cemu mapping id, built from system_buttons.NATIVE["wiiu"] (the controls card reads the same table)
CEMU_IDS = {pad: mid for mid, pad in emu_fields("cemu").items()}
CEMU_DIRS = {"up": (11, 17), "down": (12, 18), "left": (13, 19), "right": (14, 20)}   # d-pad and left stick
CEMU_RSTICK = {"up": 21, "down": 22, "left": 23, "right": 24}
# panel.json key names -> Windows virtual-key codes (Cemu stores those; it tells left and right Ctrl / Alt / Shift apart)
VK = {"LCONTROL": 162, "RCONTROL": 163, "LALT": 164, "RALT": 165, "LSHIFT": 160, "RSHIFT": 161, "SPACE": 32,
      "ENTER": 13, "TAB": 9, "BACKSLASH": 220, "SLASH": 191, "UP": 38, "DOWN": 40, "LEFT": 37, "RIGHT": 39,
      # player 3's stick (= - , .) and the admin keys, Windows virtual-key codes
      "EQUALS": 187, "MINUS": 189, "COMMA": 188, "PERIOD": 190, "STOP": 190, "ESC": 27, "ESCAPE": 27, "PGUP": 33,
      "PAGEUP": 33, "PGDN": 34, "PAGEDOWN": 34, "HOME": 36}


def vk(k):
    k = (k or "").upper()
    if k in VK:
        return VK[k]
    if len(k) == 1 and k.isalnum():
        return ord(k)
    if re.match(r"^F([1-9]|1[0-2])$", k):
        return 111 + int(k[1:])
    return None


def cemu_pad_order(connected=None):
    """The XInput slots (0-3) Cemu's players 1-4 read their pad from: the slots with a pad plugged in right now first, in
    slot order, then the empty ones. Windows does not always fill slot 0 first - a pad plugged back in, or AmPads' virtual
    pads (src\\pads) next to a real Xbox pad, can leave the only pad in slot 1 or 2, and player 1 then had no pad at all.
    connected None (not known: not Windows, or no XInput) keeps the old fixed order 0, 1, 2, 3."""
    if not connected:
        return [0, 1, 2, 3]
    first = sorted({int(s) for s in connected if 0 <= int(s) <= 3})
    return first + [s for s in range(4) if s not in first]


def cemu_profile(exe, panel, pad_order=None):
    """Cemu's player 1 controller (controllerProfiles\\controller0.xml) from the panel: RetroBat left its own keyboard
    default there (X, Z, Q, S, Page Up ...), so only two panel buttons did anything in a Wii U game. The layout is
    the controls card's (system_buttons.NATIVE["wiiu"]). The old file is kept once as controller0.xml.am-bak.
    pad_order: cemu_pad_order() - player 1's pad is its first slot."""
    pad_order = pad_order or cemu_pad_order()
    base = os.path.dirname(exe)
    d = os.path.join(base, "portable") if os.path.isdir(os.path.join(base, "portable")) else os.path.join(os.environ.get("APPDATA", ""), "Cemu")
    d = os.path.join(d, "controllerProfiles")
    p1 = next((p for p in (panel.get("players") or []) if p.get("position") == "P1"), None)
    if not p1:
        return None
    keys = p1.get("keys") or {}
    maps = []
    for pad, mid in CEMU_IDS.items():
        code = vk(keys.get("P1" + PAD[pad]))
        if code:
            maps.append((mid, code))
    for dname, ids in CEMU_DIRS.items():
        for mid in ids:
            maps.append((mid, vk(DIRS[1][dname])))
    for dname, mid in CEMU_RSTICK.items():
        maps.append((mid, vk(DIRS[2][dname])))       # player 2's stick turns the camera
    # HOME (VPAD id 27, src/input/emulated/VPADController.h) = the pedestal's own HOME button, read from panel.json
    # "admin" HOME once its key is learned (12-05: not known yet, so HOME stays unbound). Stick clicks (15 / 16) have
    # no free panel key on an 8-button panel: the pad's thumb buttons below give them.
    home = vk((panel.get("admin") or {}).get("HOME"))
    if home and admin_does("wiiu", "HOME"):
        maps.append((27, home))
    def block(api, uuid, name, pairs):
        entries = "".join("\t\t\t<entry>\n\t\t\t\t<mapping>%d</mapping>\n\t\t\t\t<button>%d</button>\n\t\t\t</entry>\n" % m
                          for m in sorted(pairs))
        return ("\t<controller>\n\t\t<api>%s</api>\n\t\t<uuid>%s</uuid>\n\t\t<display_name>%s</display_name>\n"
                "\t\t<axis>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</axis>\n"
                "\t\t<rotation>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</rotation>\n"
                "\t\t<trigger>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</trigger>\n"
                "\t\t<mappings>\n%s\t\t</mappings>\n\t</controller>\n") % (api, uuid, name, entries)
    # the first XInput pad (an Xbox pad, or a PS3 / PS4 pad through ScpToolkit / DS4Windows) next to the panel, in
    # Cemu's own default layout (VPADController::set_default_mapping, Nintendo positions: A = the right face button)
    xi = [(1, 13), (2, 12), (3, 15), (4, 14), (5, 8), (6, 9), (7, 42), (8, 43), (9, 4), (10, 5), (11, 0), (12, 1),
          (13, 2), (14, 3), (15, 6), (16, 7), (17, 39), (18, 45), (19, 44), (20, 38), (21, 41), (22, 47), (23, 46), (24, 40)]
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n<!-- ArcadeMaster: the panel + the first pad (tools/New-DirectLaunchers.py) -->\n'
           "<emulated_controller>\n\t<type>Wii U GamePad</type>\n" + block("Keyboard", "keyboard", "Keyboard", maps)
           + block("XInput", str(pad_order[0]), "Controller %d" % (pad_order[0] + 1), xi) + "</emulated_controller>\n")
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, "controller0.xml")
    if os.path.exists(f) and not os.path.exists(f + ".am-bak") and "ArcadeMaster" not in open(f, encoding="utf-8", errors="replace").read():
        import shutil
        shutil.copy2(f, f + ".am-bak")
    open(f, "w", encoding="utf-8").write(xml)
    cemu_players(exe, panel, pad_order=pad_order)
    return f


# Wii U Pro Controller mapping ids (cemu-project/Cemu src/input/emulated/ProController.h ButtonId): A 1, B 2, X 3, Y 4,
# L 5, R 6, ZL 7, ZR 8, + 9, - 10, HOME 11, Up 12, Down 13, Left 14, Right 15, StickL 16, StickR 17, left stick
# 18-21 (up, down, left, right), right stick 22-25. The face and shoulder buttons share the GamePad's numbers.
CEMU_PRO_DIRS = {"up": (12, 18), "down": (13, 19), "left": (14, 20), "right": (15, 21)}
# the XInput pad of the same number (Cemu XInputController: wButtons bit i = button i; 38-47 the stick / trigger axes),
# laid out as the GamePad's pad. The pad's Guide button is not read (Cemu calls the plain XInputGetState), so no HOME.
CEMU_PRO_XINPUT = [(1, 13), (2, 12), (3, 15), (4, 14), (5, 8), (6, 9), (7, 42), (8, 43), (9, 4), (10, 5), (12, 0), (13, 1),
                   (14, 2), (15, 3), (16, 6), (17, 7), (18, 39), (19, 45), (20, 44), (21, 38), (22, 41), (23, 47), (24, 46),
                   (25, 40)]
CEMU_PANEL_TAG = "ArcadeMaster: panel player"


def cemu_players(exe, panel, dry_run=False, pad_order=None):
    """Wii U players 2-4 (controllerProfiles\\controller1-3.xml): an emulated Wii U Pro Controller from the panel's player
    2 / 3 / 4 keys, the same button for the same panel position as player 1 (system_buttons.NATIVE["wiiu"]), plus the
    XInput pad of the same number (pedestal audit 2026-12-05: only player 1 existed, so the panel's player 2 side did
    nothing in a Wii U game). A file that is not ours is left alone: Set-DolphinControllers.ps1's real Wii Remotes
    ("ArcadeMaster Wii Remote" - it keeps our file aside while a remote plays and puts it back) or someone's own.
    Returns the files written (dry_run: that would be written). pad_order: cemu_pad_order() - player n's pad is its
    n-th slot, so a pad plugged into any slot reaches a player."""
    pad_order = pad_order or cemu_pad_order()
    base = os.path.dirname(exe)
    d = os.path.join(base, "portable") if os.path.isdir(os.path.join(base, "portable")) else os.path.join(os.environ.get("APPDATA", ""), "Cemu")
    d = os.path.join(d, "controllerProfiles")
    out = []
    for pl in panel.get("players") or []:
        n = int(re.sub(r"\D", "", pl.get("position", "")) or 0)
        if n < 2 or n > 4:
            continue
        keys = pl.get("keys") or {}
        maps = []
        for pad, mid in CEMU_IDS.items():                  # ids 1-10: the same numbers on the Pro Controller
            code = vk(keys.get("P%d%s" % (n, PAD[pad])))
            if code:
                maps.append((mid, code))
        for dname, ids in CEMU_PRO_DIRS.items():
            c = vk(DIRS[n][dname])
            if c:
                maps += [(mid, c) for mid in ids]

        def block(api, uuid, name, pairs):
            entries = "".join("\t\t\t<entry>\n\t\t\t\t<mapping>%d</mapping>\n\t\t\t\t<button>%d</button>\n\t\t\t</entry>\n" % m
                              for m in sorted(pairs))
            return ("\t<controller>\n\t\t<api>%s</api>\n\t\t<uuid>%s</uuid>\n\t\t<display_name>%s</display_name>\n"
                    "\t\t<axis>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</axis>\n"
                    "\t\t<rotation>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</rotation>\n"
                    "\t\t<trigger>\n\t\t\t<deadzone>0.25</deadzone>\n\t\t\t<range>1</range>\n\t\t</trigger>\n"
                    "\t\t<mappings>\n%s\t\t</mappings>\n\t</controller>\n") % (api, uuid, name, entries)
        xml = ('<?xml version="1.0" encoding="utf-8"?>\n<!-- %s %d + pad %d (tools/New-DirectLaunchers.py cemu_players) -->\n'
               "<emulated_controller>\n\t<type>Wii U Pro Controller</type>\n" % (CEMU_PANEL_TAG, n, n)
               + block("Keyboard", "keyboard", "Keyboard", maps)
               + block("XInput", str(pad_order[n - 1]), "Controller %d" % (pad_order[n - 1] + 1), CEMU_PRO_XINPUT)
               + "</emulated_controller>\n")
        f = os.path.join(d, "controller%d.xml" % (n - 1))
        cur = open(f, encoding="utf-8", errors="replace").read() if os.path.exists(f) else None
        if cur is not None and cur.strip() and CEMU_PANEL_TAG not in cur:
            print("  Cemu player %d: %s is not ArcadeMaster's panel file (a Wii Remote or someone's own) - left as it is" % (n, f))
            continue
        if cur == xml:
            continue
        out.append(f)
        if not dry_run:
            os.makedirs(d, exist_ok=True)
            open(f, "w", encoding="utf-8").write(xml)
    return out


# PCSX2 pad 1 = the panel's keys (RetroBat wrote them) + the first XInput pad (James 2026-11-27: "properly map to use
# with Xbox and 360 and Sony games"). PCSX2 keeps every binding of a button as its own line.
PCSX2_XINPUT = {"Up": "DPadUp", "Right": "DPadRight", "Down": "DPadDown", "Left": "DPadLeft", "Triangle": "Y",
                "Circle": "B", "Cross": "A", "Square": "X", "Select": "Back", "Start": "Start", "L1": "LeftShoulder",
                "R1": "RightShoulder", "L2": "+LeftTrigger", "R2": "+RightTrigger", "L3": "LeftStick", "R3": "RightStick",
                "Analog": "Guide", "LUp": "-LeftY", "LRight": "+LeftX", "LDown": "+LeftY", "LLeft": "-LeftX",
                "RUp": "-RightY", "RRight": "+RightX", "RDown": "+RightY", "RLeft": "-RightX",
                "LargeMotor": "LargeMotor", "SmallMotor": "SmallMotor"}


def pcsx2_pad(exe):
    ini = os.path.join(os.path.dirname(exe), "inis", "PCSX2.ini")
    if not os.path.exists(ini):
        return None
    lines = open(ini, encoding="utf-8-sig").read().splitlines()
    if not os.path.exists(ini + ".am-bak"):
        import shutil
        shutil.copy2(ini, ini + ".am-bak")
    out, sec = [], None
    for l in lines:
        s = l.strip()
        if s.startswith("["):
            if sec == "Pad1":
                out += ["%s = XInput-0/%s" % kv for kv in PCSX2_XINPUT.items()]
            sec = s[1:-1]
        if sec == "Pad1" and "XInput-0/" in l:
            continue                      # ours, written again below
        if sec == "InputSources" and re.match(r"^\s*XInput\s*=", l):
            l = "XInput = true"
        out.append(l)
    if sec == "Pad1":
        out += ["%s = XInput-0/%s" % kv for kv in PCSX2_XINPUT.items()]
    open(ini, "w", encoding="utf-8").write("\n".join(out) + "\n")
    return ini


def xemu_pad(exe):
    """Xbox: the pad is player 1 (xemu binds the first pad it sees to an empty port), the panel's keys player 2."""
    toml = os.path.join(os.path.dirname(exe), "xemu.toml")
    if not os.path.exists(toml):
        return None
    t = open(toml, encoding="utf-8").read()
    if not os.path.exists(toml + ".am-bak"):
        open(toml + ".am-bak", "w", encoding="utf-8").write(t)
    t = re.sub(r"(?ms)^\[input\.bindings\]\n.*?(?=^\[|\Z)", "[input.bindings]\nport2 = 'keyboard'\n\n", t)
    open(toml, "w", encoding="utf-8").write(t)
    return toml


def hooks(old_conf):
    if not os.path.exists(old_conf):
        return []
    return [l.rstrip("\n") for l in open(old_conf, encoding="latin-1") if re.match(r"^\s*(#|pre|post)", l)]


def hooks_from(paths):
    """the game hooks of the first launcher that exists (the list's own direct launcher before the old RetroBat one,
    so tools\\Set-GameHooks.ps1's lines stay)"""
    for p in paths:
        if os.path.exists(p):
            return hooks(p)
    return []


def own_retroarch(retrofe):
    """<root>\\emulators\\retroarch (root = two levels above the frontend folder) with its cores, or None"""
    d = os.path.join(am_launchers.am_root(retrofe), "emulators", "retroarch")
    exe = os.path.join(d, "retroarch.exe")
    if not os.path.exists(exe):
        return None
    try:
        cores = sorted(f[:-len("_libretro.dll")] for f in os.listdir(os.path.join(d, "cores")) if f.lower().endswith("_libretro.dll"))
    except OSError:
        cores = []
    return {"emulator": "retroarch", "exe": exe, "cores": cores, "version": "ArcadeMaster"} if cores else None


def load(retrofe, manifest, bezels="default_unglazed", dry_run=False, backup=None):
    """everything a direct launcher is made from: discovery.json, the RetroArch installs, the panel, bezels, screen.
    backup(path), when given, is called before a file of ours is rewritten (tools/Import-RetroBatSystems.py)."""
    c = argparse.Namespace()
    c.retrofe, c.manifest, c.dry_run = retrofe, os.path.normpath(manifest), dry_run
    c.backup = backup or (lambda p: None)
    c.cols = os.path.join(retrofe, "collections")
    c.launchers = os.path.join(retrofe, "launchers.windows")
    c.disc = {}
    try:
        c.disc = json.load(open(os.path.join(c.manifest, "discovery.json"), encoding="utf-8"))
    except Exception:
        pass
    ra = [e for e in c.disc.get("emulators", []) if e["emulator"] == "retroarch" and e.get("cores")]
    # ArcadeMaster's own emulators folder first (tools/Move-OffRetroBat.py links / moves them there), then the
    # RetroBat this frontend came from
    own_dir = os.path.join(am_launchers.am_root(retrofe), "emulators").lower() + "\\"
    # the RetroBat this frontend used before (its BIOS folder and decorations): from an old AM_RB_ launcher file, read only
    home = None
    for f in sorted(os.listdir(c.launchers)) if os.path.isdir(c.launchers) else []:
        if f.startswith("AM_RB_"):
            m = re.search(r"^executable\s*=\s*(.+?)\\emulationstation\\emulatorLauncher\.exe", open(os.path.join(c.launchers, f), encoding="latin-1").read(), re.M | re.I)
            if m:
                home = m.group(1).strip().lower()
                break
    c.home = home

    def pref(exe):
        x = exe.lower()
        return 0 if x.startswith(own_dir) else 1 if home and x.startswith(home + "\\") else 2
    c.pref = pref
    # ArcadeMaster's own RetroArch (<root>\emulators\retroarch) wins whenever it has the core; while it exists, no
    # RetroArch inside a RetroBat folder is used (2026-11-30: lists pointed at a second, stale R:\RetroBat)
    c.own_ra = own_retroarch(retrofe)
    if c.own_ra:
        same = os.path.normcase(c.own_ra["exe"])
        ra = [c.own_ra] + [r for r in ra if os.path.normcase(r["exe"]) != same and not am_launchers.in_retrobat(r["exe"])]
    else:
        ra.sort(key=lambda e: (pref(e["exe"]), -len(e["cores"])))
    # every RetroArch found except the ones inside another build's list folders (E:\...\collections\LIGHTGUNS\...)
    c.all_ra = [r for r in ra if "\\collections\\" not in r["exe"].lower()] or ra
    c.ra = ra[0] if ra else None
    c.radir = os.path.dirname(c.ra["exe"]) if c.ra else None
    c.panel = {}
    try:
        c.panel = json.load(open(os.path.join(c.manifest, "panel.json"), encoding="utf-8"))
    except Exception:
        pass
    c.cfg = os.path.join(c.manifest, "emulators", "retroarch-am.cfg")
    c.cfg_written = False
    # the bezel set: ArcadeMaster's own decorations folder first (tools/Move-OffRetroBat.py), then RetroBat's
    c.deco = None
    if bezels != "none":
        for d in [os.path.join(os.path.dirname(c.manifest), "decorations", bezels, "systems")] + [
                os.path.join(root, "system", "decorations", bezels, "systems")
                for root in ([home] if home else []) + ([os.path.dirname(os.path.dirname(c.radir))] if c.radir else [])]:
            if os.path.isdir(d):
                c.deco = d
                break
    c.screen = screen_size()
    return c


def ra_cfg(c):
    """<manifest>\\emulators\\retroarch-am.cfg, written once per run (not in a dry run)"""
    if not c.dry_run and not c.cfg_written:
        c.backup(c.cfg)
        retroarch_cfg(c.manifest, c.panel, c.retrofe)
        c.cfg_written = True
    return c.cfg


def core_time(r, core):
    try:
        return os.path.getmtime(os.path.join(os.path.dirname(r["exe"]), "cores", core + "_libretro.dll"))
    except OSError:
        return 0


def pick_core(c, sysname, first=None):
    """(core, RetroArch) for the system: ArcadeMaster's own RetroArch when it has the core, else the install with the
    newest copy of it (2P stand-up 2026-11-28: LaunchBox's RetroArch has every core but from 2020); (None, None).
    first = a core the cabinet asked for (systems-cabinet.json "core"), tried before the table's."""
    for x in ([first] if first else []) + CORES.get(sysname, []):
        if c.own_ra and x in c.own_ra["cores"]:
            return x, c.own_ra
        have = [r for r in c.all_ra if x in r["cores"]]
        if have:
            return x, max(have, key=lambda r: (core_time(r, x), -c.pref(r["exe"])))
    return None, None


def prefs(manifest):
    """<manifest>\\systems-cabinet.json: the cabinet's choice per system. {"<system>": {"prefer": "retroarch"}} keeps it
    on RetroArch + its core; "standalone" (the default) or an emulator name ("mesen", "duckstation", "flycast" ...)
    = that standalone emulator first. "core": "<core>" picks the RetroArch core. Other keys in the file are
    Import-RetroBatSystems.py's (its RetroBat picks) and are ignored here."""
    try:
        d = json.load(open(os.path.join(manifest, "systems-cabinet.json"), encoding="utf-8-sig"))
        return {k.lower(): v for k, v in d.items() if isinstance(v, dict)}
    except (OSError, ValueError, AttributeError):
        return {}


# files in a game folder that are not games (saves, art, notes, helper scripts)
NOT_GAMES = {"", "srm", "sav", "txt", "xml", "jpg", "png", "bat", "exe", "nfo", "dat", "state", "cfg", "ini", "db"}


def games_kinds(game_dir):
    """the file types (lower case, no dot) in a list's game folder - or, when it has none, in its first sub-folders
    (a game per folder); empty when unknown"""
    out, subs = set(), []
    if not game_dir or not os.path.isdir(game_dir):
        return out
    try:
        for f in os.scandir(game_dir):
            if f.is_file():
                out.add(os.path.splitext(f.name)[1].lower().lstrip("."))
            elif f.is_dir() and len(subs) < 20:
                subs.append(f.path)
        if not out - NOT_GAMES:
            for d in subs:
                out.update(os.path.splitext(g.name)[1].lower().lstrip(".") for g in os.scandir(d) if g.is_file())
    except OSError:
        pass
    return out - NOT_GAMES


def superseded(exe):
    """True when the exe's folder is a catalog emulator whose supersededBy folder sits beside it (catalog/emulators.json:
    the stock Cemu once our cemu-am is installed). Both are in the root emulators folder, so pref() alone ties them and the pick
    would follow discovery order."""
    folder = os.path.dirname(exe)
    name, parent = os.path.basename(folder), os.path.dirname(folder)
    try:
        cat = json.load(open(os.path.join(HERE, "..", "catalog", "emulators.json"), encoding="utf-8-sig"))
        entries = cat.get("emulators", cat) if isinstance(cat, dict) else cat
    except Exception:
        return False
    for e in entries if isinstance(entries, list) else []:
        if not isinstance(e, dict) or not e.get("supersededBy") or not e.get("folder"):
            continue
        if re.search(e["folder"], name, re.I) and os.path.isdir(parent) and any(
                re.search(e["supersededBy"], d, re.I) and os.path.isdir(os.path.join(parent, d)) for d in os.listdir(parent)):
            return True
    return False


def pick_standalone(c, sysname, only=None, game_dir=None):
    """(exe, arguments) of the first standalone recipe for the system whose emulator is found, else None. only = the
    emulator the cabinet asked for. Never an exe inside a RetroBat folder or an am-update-backup copy."""
    kinds = games_kinds(game_dir)
    for recipe in STANDALONE.get(sysname, []):
        emu, exe_name, args = recipe[:3]
        opts = recipe[3] if len(recipe) > 3 else {}
        if only and emu != only:
            continue
        if kinds and opts.get("exts") and not kinds & set(opts["exts"]):
            continue                      # this emulator cannot open any game in the list's folder
        cands = [e for e in c.disc.get("emulators", []) if e["emulator"] == emu and os.path.basename(e["exe"]).lower() == exe_name.lower()
                 and not am_launchers.in_retrobat(e["exe"]) and "am-update-backup" not in e["exe"].lower()]
        cands.sort(key=lambda e: (c.pref(e["exe"]), superseded(e["exe"])))
        if sysname in NEWEST:                 # the newest version wins (MAME 0.289 over 0.196)
            cands.sort(key=lambda e: tuple(int(x) for x in re.findall(r"\d+", str(e.get("version") or "0"))[:4]), reverse=True)
        for e in cands:
            if os.path.exists(e["exe"]):      # discovery.json can be older than an uninstall
                return e["exe"], args, opts
    return None


def retroarch_conf(c, sysname, core, pick_ra):
    cdir = os.path.dirname(pick_ra["exe"])
    bz = None
    if not c.dry_run:
        if c.deco and sysname not in NO_BEZEL:
            c.backup(os.path.join(c.manifest, "emulators", "bezels", sysname + ".cfg"))
            c.backup(os.path.join(c.manifest, "emulators", "retroarch-am-%s.cfg" % sysname))
        bz = bezel_cfg(c.manifest, c.deco, sysname, c.screen)
    append = ra_cfg(c) + ("|" + bz if bz else "")
    conf = ["executable = %s" % pick_ra["exe"],
            'arguments = --appendconfig "%s" -L "%s" "%%ITEM_FILEPATH%%"' % (append, os.path.join(cdir, "cores", core + "_libretro.dll")),
            "currentDirectory = %s" % cdir]
    return conf, core + (" +bezel" if bz else "")


def direct_conf(c, sysname, hook_paths=(), game_dir=None):
    """the lines of launchers.windows\\AM_DL_<system>.conf for a system, and a short "how"; None when this tool has no
    recipe (no standalone emulator found, no RetroArch core). A standalone emulator first, RetroArch + a core only as
    the fallback - unless <manifest>\\systems-cabinet.json prefers RetroArch for the system. game_dir = the list's game
    folder (a standalone emulator that cannot open its file types is passed over). Writes the emulator side (bezel,
    pad files) unless dry run."""
    sysname = sysname.lower()
    want = prefs(c.manifest).get(sysname) or {}
    prefer = str(want.get("prefer") or "standalone").lower()
    only = None if prefer in ("standalone", "retroarch") else prefer

    def ra():
        core, pick_ra = pick_core(c, sysname, want.get("core"))
        return retroarch_conf(c, sysname, core, pick_ra) if core else None

    r = ra() if prefer == "retroarch" else None
    if not r:
        pick = pick_standalone(c, sysname, only, game_dir) or (pick_standalone(c, sysname, None, game_dir) if only else None)
        if pick:
            r = standalone_conf(c, sysname, pick, bezel_wanted(want))
    if not r and prefer != "retroarch":
        r = ra()
    if not r:
        return None
    if not r[1].endswith(" +bezel layer"):
        layer_set(c, sysname, None)                # RetroArch, or full screen: AmPanel draws no bezel for this list
    conf, how = r
    conf += hooks_from(hook_paths)
    am_launchers.check_conf("\n".join(conf))      # never a launcher that runs RetroBat's emulatorLauncher
    return conf, how


def bezel_wanted(want):
    """the cabinet's per-system choice: systems-cabinet.json {"<system>": {"bezel": false}} = no bezel layer (the
    emulator starts full screen). On by default."""
    v = want.get("bezel", True)
    return not (v is False or str(v).lower() in ("false", "off", "no", "0"))


def bezel_info(c, sysname):
    """(png, info) of the system's bezel in the decorations set, or None (no set, NO_BEZEL, no image / .info)"""
    if not c.deco or sysname in NO_BEZEL:
        return None
    png = os.path.join(c.deco, sysname + ".png")
    info = read_info(os.path.join(c.deco, sysname + ".info")) or read_info(os.path.join(c.deco, "default_4_3.info"))
    if not os.path.exists(png) or not info:
        return None
    try:
        d = {"width": float(info["width"]), "height": float(info["height"])}
        d.update({k: float(info.get(k, 0)) for k in ("left", "top", "right", "bottom")})
    except (KeyError, ValueError, TypeError):
        return None
    if d["width"] <= 0 or d["height"] <= 0:
        return None
    return png, d


def viewport(info, screen):
    """the bezel's picture area on a screen: x, y, w, h (the same numbers bezel_cfg gives RetroArch)"""
    sw, sh = screen
    iw, ih = info["width"], info["height"]
    return (round(info["left"] * sw / iw), round(info["top"] * sh / ih),
            round(sw - (info["left"] + info["right"]) * sw / iw), round(sh - (info["top"] + info["bottom"]) * sh / ih))


def layer_file(manifest):
    return os.path.join(manifest, "emulators", "bezels", "layer.json")


def layer_set(c, sysname, entry):
    """<manifest>\\emulators\\bezels\\layer.json: the systems AmPanel draws a bezel round (src/panel/BezelLayer.cs).
    entry None = the system leaves it. Not in a dry run."""
    if c.dry_run:
        return
    p = layer_file(c.manifest)
    try:
        d = json.load(open(p, encoding="utf-8-sig"))
    except (OSError, ValueError):
        d = {}
    systems = d.get("systems") if isinstance(d.get("systems"), dict) else {}
    if entry is None:
        if sysname not in systems:
            return
        systems.pop(sysname)
    else:
        if systems.get(sysname) == entry:
            return
        systems[sysname] = entry
    d = {"_about": "Written by tools/New-DirectLaunchers.py - do not edit. The lists whose standalone emulator starts in a "
                   "window for its bezel: AmPanel (src/panel/BezelLayer.cs) shows the image over the main screen and puts the "
                   "emulator's window (process) over the picture area (left / top / right / bottom of the image's width x height).",
         "systems": dict(sorted(systems.items()))}
    os.makedirs(os.path.dirname(p), exist_ok=True)
    c.backup(p)
    open(p, "w", encoding="utf-8").write(json.dumps(d, indent=2) + "\n")


def standalone_conf(c, sysname, pick, bezel=True):
    """the launcher lines for a standalone emulator (exe, arguments[, options]), and a short "how". bezel = the
    cabinet wants the bezel layer for this system (bezel_wanted): an emulator with a "window" recipe on a system with
    a bezel then starts windowed, and the system goes into layer.json for AmPanel."""
    w, h = c.screen
    if sysname == "wiiu" and not c.dry_run:
        cemu_profile(pick[0], c.panel)        # the panel's keys, as the controls card shows them, + the pad
    if sysname == "ps2" and not c.dry_run:
        pcsx2_pad(pick[0])
    if sysname == "xbox" and not c.dry_run:
        xemu_pad(pick[0])
    if sysname == "xbox360" and not c.dry_run:
        # Xenia's one-time "DISCLAIMER ... open the quickstart guide?" box stops the first game on a new PC
        # (James 2026-11-27); Xenia marks it seen in HKCU\Software\Xenia XEFLAGS = 1
        try:
            import winreg
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Xenia") as k:
                winreg.SetValueEx(k, "XEFLAGS", 0, winreg.REG_DWORD, 1)
        except OSError:
            pass
    bz = None
    if os.path.basename(pick[0]).lower().startswith("duckstation") and not c.dry_run:
        bz = duckstation_bezel(pick[0], c.deco, sysname)
    opts = pick[2] if len(pick) > 2 else {}
    args, layer = pick[1], None
    bi = bezel_info(c, sysname) if bezel and opts.get("window") else None
    if bi:
        png, info = bi
        vx, vy, vw, vh = viewport(info, c.screen)
        args = opts["window"].replace("{vx}", str(vx)).replace("{vy}", str(vy)).replace("{vw}", str(vw)).replace("{vh}", str(vh))
        layer = {"launcher": "AM_DL_" + sysname, "emulator": os.path.basename(pick[0]), "image": png,
                 "process": [os.path.splitext(os.path.basename(pick[0]))[0]]}
        layer.update(info)
    args = args.replace("{rom}", "%ITEM_FILEPATH%").replace("{name}", "%ITEM_NAME%").replace("{dir}", "%ITEM_DIRECTORY%").replace("{w}", str(w)).replace("{h}", str(h))
    conf = ["executable = %s" % pick[0], "arguments = %s" % args, "currentDirectory = %s" % os.path.dirname(pick[0])]
    # Wii U through Cemu's am-wiiu.bat (tools/cemu/am-wiiu.bat, copied beside Cemu.exe): Cemu cannot open the .zip
    # copy a LaunchBox Wii U folder keeps beside each unpacked game ("Unable to launch game ... Bayonetta.zip",
    # 2P stand-up 2026-11-29); the helper starts the folder of the same name, and a .wua / .wux / .rpx as it is
    if sysname == "wiiu" and not c.dry_run:
        helper = os.path.join(os.path.dirname(pick[0]), "am-wiiu.bat")
        try:
            shutil.copyfile(os.path.join(HERE, "cemu", "am-wiiu.bat"), helper)
            # what the helper runs before each game: Set-CemuPlayer1.py sets player 1 from the controllers there now
            with open(os.path.join(os.path.dirname(pick[0]), "am-wiiu.cfg"), "w", encoding="ascii", errors="replace") as cf:
                cf.write("python=%s\ntool=%s\nmanifest=%s\n" % (sys.executable, os.path.join(HERE, "Set-CemuPlayer1.py"), c.manifest))
        except OSError:
            pass
        if os.path.exists(helper):
            conf = ["executable = %s" % os.path.join(os.environ.get("SystemRoot", r"C:\WINDOWS"), "System32", "cmd.exe"),
                    'arguments = /C ""%s" "%%ITEM_FILEPATH%%""' % helper, "currentDirectory = %s" % os.path.dirname(pick[0])]
    # PlayStation 3 through am-ps3.bat (tools/rpcs3/am-ps3.bat, copied beside rpcs3.exe): a PS3 game is a folder, which
    # the frontend cannot list, so the list names its folders in include.txt (tools/lib/am_folder_games.py) and the
    # helper gets the folder as %ITEM_DIRECTORY%%ITEM_NAME% (there is no game file for %ITEM_FILEPATH%). A dry run
    # names the helper too, so it shows the launcher the real run writes.
    if sysname == "ps3":
        helper = os.path.join(os.path.dirname(pick[0]), "am-ps3.bat")
        if not c.dry_run:
            try:
                shutil.copyfile(os.path.join(HERE, "rpcs3", "am-ps3.bat"), helper)
            except OSError:
                pass
        if c.dry_run or os.path.exists(helper):
            conf = ["executable = %s" % os.path.join(os.environ.get("SystemRoot", r"C:\WINDOWS"), "System32", "cmd.exe"),
                    'arguments = /C ""%s" "%%ITEM_DIRECTORY%%%%ITEM_NAME%%""' % helper, "currentDirectory = %s" % os.path.dirname(pick[0])]
    if layer:
        layer_set(c, sysname, layer)
        return conf, os.path.basename(pick[0]) + " +bezel layer"
    return conf, os.path.basename(pick[0]) + (" +bezel" if bz else "")


def duckstation_bezel(exe, deco, sysname):
    """DuckStation's own border overlay from the bezel set RetroArch uses (<root>\\decorations\\<set>\\systems\\psx.png
    + .info): [BorderOverlay] in its portable settings.ini - PresetName = Custom, ImagePath, DisplayStart / End = where
    the game's picture goes in the image's own pixels (DuckStation src/core/video_presenter.cpp LoadOverlaySettings).
    Returns the image, or None (no set, no bezel for the system, no settings.ini yet - tools/Set-EmulatorPanelKeys.py
    makes it)."""
    ini = os.path.join(os.path.dirname(exe), "settings.ini")
    if not deco or sysname in NO_BEZEL or not os.path.exists(ini):
        return None
    png = os.path.join(deco, sysname + ".png")
    info = read_info(os.path.join(deco, sysname + ".info")) or read_info(os.path.join(deco, "default_4_3.info"))
    if not os.path.exists(png) or not info:
        return None
    try:
        iw, ih = int(float(info["width"])), int(float(info["height"]))
        left, right, top, bottom = (int(float(info.get(k, 0))) for k in ("left", "right", "top", "bottom"))
    except (KeyError, ValueError, TypeError):
        return None
    set_ini_section(ini, "BorderOverlay", {
        "PresetName": "Custom", "ImagePath": png, "DisplayStartX": str(left), "DisplayStartY": str(top),
        "DisplayEndX": str(iw - right), "DisplayEndY": str(ih - bottom), "AlphaBlend": "true", "DestinationAlphaBlend": "false"})
    return png


def set_ini_section(path, section, values):
    """key = value lines inside [section] of an ini file (the section is made when missing); kept once as .am-bak"""
    lines = open(path, encoding="utf-8-sig", errors="replace").read().splitlines() if os.path.exists(path) else []
    out, sec, done, found = [], None, set(), False

    def flush():
        out.extend("%s = %s" % (k, v) for k, v in values.items() if k not in done)
    for ln in lines:
        st = ln.strip()
        if st.startswith("[") and st.endswith("]"):
            if sec == section:
                flush()
            sec = st[1:-1]
            found = found or sec == section
            out.append(ln)
            continue
        if sec == section and "=" in ln and ln.split("=", 1)[0].strip() in values:
            k = ln.split("=", 1)[0].strip()
            if k not in done:
                out.append("%s = %s" % (k, values[k]))
                done.add(k)
            continue
        out.append(ln)
    if sec == section:
        flush()
    if not found:
        out += ["", "[%s]" % section] + ["%s = %s" % kv for kv in values.items()]
    text = "\n".join(out) + "\n"
    if os.path.exists(path):
        if open(path, encoding="utf-8-sig", errors="replace").read() == text:
            return path
        if not os.path.exists(path + ".am-bak"):
            shutil.copy2(path, path + ".am-bak")
    open(path, "w", encoding="utf-8").write(text)
    return path


def ports_launchers(c, cdir, pdir, name, hook_paths=()):
    """Ports: each port is its own RetroArch core (<item>.libretro -> cores\\<item>_libretro.dll), started with no game
    file - except a port whose core reads data from a folder of the same name (XRick: xrick\\data.zip). RetroFE picks
    the launcher per item from collections\\Ports\\launchers\\<item>.conf. Returns the ports made (none: [])."""
    if not c.ra:
        return []
    items = sorted(f[:-len(".libretro")] for f in (os.listdir(pdir) if os.path.isdir(pdir) else []) if f.endswith(".libretro"))
    made, first = [], None
    hk = hooks_from(hook_paths)
    for it in items:
        dll = os.path.join(c.radir, "cores", it + "_libretro.dll")
        if not os.path.exists(dll):
            continue
        data = next((os.path.join(pdir, it, d) for d in ("data.zip", "data") if os.path.exists(os.path.join(pdir, it, d))), None)
        pconf = "\n".join(["executable = %s" % c.ra["exe"],
                           'arguments = --appendconfig "%s" -L "%s"%s' % (ra_cfg(c), dll, ' "%s"' % data if data else ""),
                           "currentDirectory = %s" % c.radir] + hk) + "\n"
        if not c.dry_run:
            am_launchers.write_conf(os.path.join(c.launchers, "%s_%s.conf" % (name, it)), pconf, backup=c.backup)
            os.makedirs(os.path.join(cdir, "launchers"), exist_ok=True)
            c.backup(os.path.join(cdir, "launchers", it + ".conf"))
            open(os.path.join(cdir, "launchers", it + ".conf"), "w", encoding="latin-1").write("%s_%s\n" % (name, it))
        first = first or pconf
        made.append(it)
    if made and not c.dry_run:
        # the list's own launcher: the first port (an item without its own file still starts something real)
        am_launchers.write_conf(os.path.join(c.launchers, name + ".conf"), first, backup=c.backup)
    return made


# the marker a list made with a direct launcher from the start carries (tools/Import-RetroBatSystems.py,
# tools/New-ListsFromDiscovery.py), so this tool refreshes it like one it converted
MARKER = "# direct launcher for %s (%s)"
MARKER_RX = re.compile(r"^# direct launcher for (\S+) \(", re.M)


def main():
    sys.stdout.reconfigure(line_buffering=True)      # AmPanel's setup window shows each line as it comes
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--systems", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true", help="refused: lists never go back to RetroBat's launcher")
    ap.add_argument("--relock", action="store_true", help="change the launcher of lists in <manifest>\\launchers-lock.json too")
    ap.add_argument("--no-panel-keys", action="store_true", help="do not run Set-EmulatorPanelKeys.py afterwards")
    ap.add_argument("--bezels", default="default_unglazed", help="RetroBat decoration set, or none")
    a = ap.parse_args()
    if a.revert:
        # James 2026-11-30: "WE DO NOT WANT TO USE RETROBAT" - no list is put back on emulatorLauncher
        print("--revert refused: lists never go back to RetroBat's emulatorLauncher (docs/15-emulators.md)")
        return 1
    only = {s.strip().lower() for s in a.systems.split(",") if s.strip()}
    c = load(a.retrofe, a.manifest, a.bezels, a.dry_run)
    if not c.ra:
        print("direct launchers: no RetroArch with cores found (run tools/Find-Emulators.py first) - standalone emulators only")
    todo = []
    for col in sorted(os.listdir(c.cols)):
        sc = os.path.join(c.cols, col, "settings.conf")
        if not os.path.exists(sc):
            continue
        t = open(sc, encoding="latin-1").read()
        rb = re.search(r"^\s*launcher\s*=\s*AM_RB_(\S+)\s*$", t, re.M) or re.search(r"^# was AM_RB_(\S+) \(direct launcher\)$", t, re.M)
        # a list already on its direct launcher but without the marker line (made by Import-RetroBatSystems.py or by
        # hand) is refreshed only when --systems names it, so a new emulator build (cemu-am) can reach it without a
        # plain run rewriting every such list
        dl = re.search(r"^\s*launcher\s*=\s*AM_DL_([A-Za-z0-9]+)\s*$", t, re.M)
        mk = MARKER_RX.search(t) or (dl if dl and only and dl.group(1).lower() in only else None)
        m = rb or mk
        if not m or (only and m.group(1).lower() not in only):
            continue
        todo.append((col, sc, t, m.group(1), bool(rb)))
    done, skipped, locked = [], [], []
    for i, (col, sc, t, raw, from_rb) in enumerate(todo, 1):
        sysname = raw.lower()
        name = "AM_DL_" + raw
        if not am_launchers.may_set(c.manifest, col, name, a.relock, say=lambda m: print("[%d/%d] %s" % (i, len(todo), m))):
            locked.append(col)
            continue
        hook_paths = [os.path.join(c.launchers, name + ".conf"), os.path.join(c.launchers, "AM_RB_%s.conf" % raw)]
        if sysname == "ports":
            lp = re.search(r"^\s*list\.path\s*=\s*(.+?)\s*$", t, re.M)
            made = ports_launchers(c, os.path.join(c.cols, col), lp.group(1) if lp else "", name, hook_paths)
            if not made:
                print("[%d/%d] %s: no direct launcher for ports (no port core in ArcadeMaster's RetroArch) - list left as it is" % (i, len(todo), col))
                skipped.append(sysname)
                continue
            how = "%d ports (%s)" % (len(made), ", ".join(made))
        else:
            lp = re.search(r"^\s*list\.path\s*=\s*(.+?)\s*$", t, re.M)
            r = direct_conf(c, sysname, hook_paths, lp.group(1) if lp else None)
            if not r:
                print("[%d/%d] %s: no direct launcher for %s - list left as it is" % (i, len(todo), col, sysname))
                skipped.append(sysname)
                continue
            conf, how = r
            if not a.dry_run:
                am_launchers.write_conf(os.path.join(c.launchers, name + ".conf"), "\n".join(conf) + "\n")
            if am_folder_games.is_folder_system(sysname) and lp:
                # folder games (PlayStation 3): the list's include.txt names its game folders, made again every run
                gdir = lp.group(1) if os.path.isabs(lp.group(1)) else os.path.join(os.path.dirname(c.cols), lp.group(1))
                games, _ = am_folder_games.write_include(os.path.join(c.cols, col), gdir, sysname, a.dry_run)
                t = am_folder_games.settings_for_folders(t, sysname)
                how += ", %d game folders in include.txt" % len(games)
        print("[%d/%d] %s: direct launcher %s (%s)" % (i, len(todo), col, name, how))
        if not a.dry_run:
            t = am_launchers.set_launcher(t, name)
            if from_rb:
                t = re.sub(r"^# was AM_RB_\S+ \(direct launcher\)\r?\n", "", t, flags=re.M)
                t = "# was AM_RB_%s (direct launcher)\n" % raw + t
            open(sc, "w", encoding="latin-1").write(t)
        done.append("%s=%s" % (col, how))
    print("direct launchers (RetroArch %s): %d collections%s" % ((c.ra or {}).get("version", "none"), len(done), " (dry run)" if a.dry_run else ""))
    if locked:
        print("  locked (kept their launcher; --relock changes them): " + ", ".join(locked))
    if skipped:
        print("  no direct launcher yet (list left as it is): " + ", ".join(sorted(set(skipped))))
    # the panel's keys in every standalone emulator (tools/Set-EmulatorPanelKeys.py)
    if not a.dry_run and not a.no_panel_keys:
        import subprocess
        emus = os.path.join(os.path.dirname(c.manifest), "emulators")
        if os.path.isdir(emus):
            subprocess.call([sys.executable, "-u", os.path.join(HERE, "Set-EmulatorPanelKeys.py"), "--manifest", c.manifest, "--emulators", emus])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
