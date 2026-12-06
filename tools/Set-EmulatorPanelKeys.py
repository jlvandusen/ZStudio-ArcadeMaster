r"""The panel's keys in every standalone emulator, laid out like the controls card (James 2026-11-27, Wii U: "x and y are
not mapped" - and every standalone emulator still had RetroBat's own keyboard layout: Q, S, Page Up, Home ..., keys the
panel never sends). Player 1's buttons and stick from <manifest>\panel.json, in the button layout of
tools/system_buttons.py (the same table the controls cards and the button lights use); player 2's stick is the right
stick / C-stick (camera). Each file is kept once as <file>.am-bak before the first change.

  PS2       PCSX2      inis\PCSX2.ini              [Pad1] [Pad2] (the pad's XInput-0 lines stay); [Hotkeys]: panel-key
                                                   hotkeys off, OpenPauseMenu also on the admin SETUP key (Tab)
  Xbox      xemu       xemu.toml                   [input.keyboard_controller_scancode_map]; the panel on port 1;
                                                   other entries on panel keys (stick clicks) cleared
  Xbox 360  Xenia      xenia-edge / xenia-canary.config.toml  keybind_*
  GameCube  Dolphin    User\Config\GCPadNew.ini    [GCPad1] [GCPad2]; Hotkeys.ini: panel-key hotkeys off
  Wii       Dolphin    User\Config\WiimoteNew.ini  [Wiimote1] (emulated, unless a real remote is paired)
  PSP       PPSSPP     <memory stick>\PSP\SYSTEM\controls.ini [ControlMapping] - the memory stick is where PPSSPP
                       looks (installed.txt first); other lines lose panel keys; Pause = Esc + the SETUP key (Tab)
  3DS       Citra      user\config\qt-config.ini   profiles\1\*; HOME / Power / Debug off panel keys; shortcuts
  Switch    Yuzu       user\config\qt-config.ini   player_0_*; L3 / R3 / SL / SR off panel keys; shortcuts
  (Wii U    Cemu: tools\Set-CemuPlayer1.py and New-DirectLaunchers.py cemu_profile / cemu_players, players 1-4)

  A hotkey or shortcut is cleared when EVERY key of it is one the panel sends (players 1-4, start, coin, the four
  sticks, admin HOME once known) or the admin SETUP / TEST key; Esc (exit) stays. HOME on the Wii U, Switch and 3DS =
  panel.json "admin" HOME, unbound until that button's key is learned.
  Naomi / Atomiswave / Dreamcast  Flycast  mappings\SDL_Keyboard[_arcade].cfg + emu.cfg [input]  players 1-4
  NES, SNES, GB / GBC / GBA, PC Engine, SMS / GG / SG-1000, ColecoVision, WonderSwan  Mesen 2  settings.json  players 1-4 + pads
  PlayStation  DuckStation  settings.ini [Pad1]-[Pad4] (+ the first pad on Pad1), hotkeys off

  python tools/Set-EmulatorPanelKeys.py --manifest R:\ArcadeMaster\manifest --emulators R:\ArcadeMaster\emulators [--dry-run]
"""
import argparse
import json
import os
import re
import shutil

from system_buttons import PAD, admin_does, emu_fields, pad_of   # emu_fields: each emulator's buttons, built from NATIVE

DIRS1 = {"up": "UP", "down": "DOWN", "left": "LEFT", "right": "RIGHT"}     # player 1's stick: the arrow keys
DIRS2 = {"up": "R", "down": "F", "left": "D", "right": "G"}                # player 2's stick (I-PAC defaults)
# players 3 / 4 on a 4-player I-PAC panel: the same keys RetroArch has (New-DirectLaunchers.py DIRS, retroarch-am.cfg)
DIRS = {1: DIRS1, 2: DIRS2, 3: {"up": "EQUALS", "down": "MINUS", "left": "COMMA", "right": "PERIOD"},
        4: {"up": "Y", "down": "N", "left": "V", "right": "U"}}

# ---- key names per emulator, from panel.json's names
SDL = {"LCONTROL": 224, "LSHIFT": 225, "LALT": 226, "SPACE": 44, "UP": 82, "DOWN": 81, "LEFT": 80, "RIGHT": 79,
       "RCONTROL": 228, "RSHIFT": 229, "RALT": 230, "ENTER": 40, "TAB": 43, "BACKSLASH": 49, "SLASH": 56, "EQUALS": 46,
       "MINUS": 45, "COMMA": 54, "PERIOD": 55, "STOP": 55}
VK = {"LCONTROL": "0xA2", "LALT": "0xA4", "LSHIFT": "0xA0", "SPACE": "0x20", "UP": "0x26", "DOWN": "0x28", "LEFT": "0x25", "RIGHT": "0x27"}
PCSX2 = {"LCONTROL": "Control", "LALT": "Alt", "LSHIFT": "Shift", "SPACE": "Space", "UP": "Up", "DOWN": "Down", "LEFT": "Left", "RIGHT": "Right",
         "TAB": "Tab", "ESC": "Escape", "EQUALS": "Equal", "MINUS": "Minus", "COMMA": "Comma", "PERIOD": "Period",
         "SLASH": "Slash", "BACKSLASH": "Backslash", "ENTER": "Return"}
DINPUT = {"LCONTROL": "LCONTROL", "LALT": "LMENU", "LSHIFT": "LSHIFT", "SPACE": "SPACE", "UP": "UP", "DOWN": "DOWN", "LEFT": "LEFT", "RIGHT": "RIGHT"}
QT = {"LCONTROL": 16777249, "LALT": 16777251, "LSHIFT": 16777248, "SPACE": 32, "UP": 16777235, "DOWN": 16777237, "LEFT": 16777234, "RIGHT": 16777236}
QT_F12 = 16777275                       # the stick "half speed" modifier: a key the panel never sends
# Android key codes (PPSSPP): KEYCODE_TAB 61, ENTER 66, F1 131, EQUALS 70, MINUS 69, COMMA 55, PERIOD 56, SLASH 76,
# BACKSLASH 73, PAGE_UP 92, PAGE_DOWN 93, MOVE_HOME 122
NK = {"LCONTROL": 113, "LALT": 57, "LSHIFT": 59, "SPACE": 62, "UP": 19, "DOWN": 20, "LEFT": 21, "RIGHT": 22, "ESCAPE": 111,
      "ESC": 111, "TAB": 61, "ENTER": 66, "EQUALS": 70, "MINUS": 69, "COMMA": 55, "PERIOD": 56, "SLASH": 76, "BACKSLASH": 73,
      "PAGEUP": 92, "PAGEDOWN": 93, "HOME": 122}


# ---- emulator hotkeys that the panel can fire (pedestal audit 2026-12-05: PCSX2 paused on Space = R1, Yuzu stopped on F5
# = player 3's button 5, Ctrl+Q = B1 + player 2's B3 quit Yuzu, Dolphin loaded states from player 3's buttons ...). A
# hotkey "clashes" when EVERY key of its combination is a key the panel sends - only then can players set it off. The
# panel's keys: every player's buttons, start and coin, the four sticks (DIRS), the admin HOME button once panel.json
# knows its key, and the admin SETUP / TEST key (TAB), which only an emulator's own menu may use (see menu_key).
ALIAS = {"STOP": "PERIOD", "ESCAPE": "ESC", "LCTRL": "LCONTROL", "CTRL": "LCONTROL", "CONTROL": "LCONTROL", "ALT": "LALT",
         "LMENU": "LALT", "MENU": "LALT", "SHIFT": "LSHIFT", "RETURN": "ENTER", "PGDN": "PAGEDOWN", "PGUP": "PAGEUP",
         "NEXT": "PAGEDOWN", "PRIOR": "PAGEUP", "EQUAL": "EQUALS", "SUBTRACT": "NUMPADMINUS", "ADD": "NUMPADPLUS",
         "-": "MINUS", "=": "EQUALS", ",": "COMMA", ".": "PERIOD", "/": "SLASH", "\\": "BACKSLASH", "BACKTAB": "BACKTAB"}


def canon(k):
    k = (k or "").strip().strip("`").strip().upper().replace(" ", "")
    return ALIAS.get(k, k)


def admin_key(panel, name):
    """an admin button's key from panel.json "admin" (EXIT ESC, SETUP / TEST TAB, PAUSE P ...), or None"""
    v = (panel.get("admin") or {}).get(name)
    return canon(v) if isinstance(v, str) and v.strip() else None


def panel_keys(panel, players):
    ks = set()
    for n, k in players:
        ks |= {canon(v) for v in k.values() if isinstance(v, str) and v.strip()}
        ks |= {canon(v) for v in DIRS[n].values()}
    home = admin_key(panel, "HOME")
    if home:
        ks.add(home)
    return ks


def menu_key(panel, ks):
    """the admin SETUP / TEST key (TAB on the second I-PAC: LEDBlinky's TEST/SETUP, AmPanel's game options, MAME's
    menu) - given to an emulator's own pause menu when no player button uses it"""
    k = admin_key(panel, "SETUP") or admin_key(panel, "TEST")
    return k if k and k not in ks and k != "ESC" else None


def clashes(tokens, ks):
    toks = [canon(t) for t in tokens if canon(t)]
    return bool(toks) and all(t in ks for t in toks)


def qt_seq_tokens(seq):
    """a Qt key sequence as written by Yuzu / Citra (Ctrl+Q, "=", Ctrl++, -) -> its keys"""
    s = (seq or "").strip().strip('"')
    if not s:
        return []
    if s == "+":
        return ["+"]
    if s.endswith("++"):
        return s[:-2].split("+") + ["+"]
    return s.split("+")


def sdl(k):
    k = canon(k)
    if k in SDL: return SDL[k]
    if len(k) == 1 and k.isalpha(): return ord(k) - ord("A") + 4
    if len(k) == 1 and k.isdigit(): return 39 if k == "0" else 29 + int(k)
    if re.match(r"^F([1-9]|1[0-2])$", k): return 57 + int(k[1:])          # SDL_SCANCODE_F1 = 58
    return None


# ---- Mesen 2.1.1 key codes (Core/Shared/KeyDefinitions.h: Avalonia key numbers; Windows/WindowsKeyManager.cpp: XInput
# pad N button i = 0x1000 + (N-1) * 0x100 + i + 1)
MESEN_KEY = {"LCONTROL": 118, "RCONTROL": 119, "LALT": 120, "RALT": 121, "LSHIFT": 116, "RSHIFT": 117, "SPACE": 18,
             "ENTER": 6, "TAB": 3, "BACKSLASH": 150, "SLASH": 145, "EQUALS": 141, "MINUS": 143, "COMMA": 142, "PERIOD": 144,
             "STOP": 144, "COLON": 140, "QUOTE": 152, "LEFT": 23, "UP": 24, "RIGHT": 25, "DOWN": 26}
MESEN_PAD = ["Up", "Down", "Left", "Right", "Start", "Back", "L3", "R3", "L1", "R1", "?", "?", "A", "B", "X", "Y", "L2", "R2",
             "RT Up", "RT Down", "RT Left", "RT Right"]
MESEN_CONFIG_DONE = 5          # UI/Config/Configuration.cs ConfigUpgradeHint.NextValue - 1: no first-run defaults over ours
# Mesen's default shortcuts (UI/Config/PreferencesConfig.cs InitializeDefaultShortcuts) sit on panel keys: Esc pauses,
# Alt + 1-9 (P1 B2 + a start / coin key) change the window size, F1-F8 load states (P3 / P4 buttons), Tab / Backspace
# fast-forward / rewind ... All of them are cleared; a missing entry would be put back with its default key.
MESEN_SHORTCUTS = ["FastForward", "Rewind", "IncreaseSpeed", "DecreaseSpeed", "MaxSpeed", "IncreaseVolume", "DecreaseVolume",
                   "ToggleFps", "ToggleFullscreen", "TakeScreenshot", "Reset", "PowerCycle", "ReloadRom", "Pause",
                   "RunSingleFrame"] + ["SetScale%dx" % i for i in range(1, 11)] + ["OpenFile"] + \
                  ["SaveStateSlot%d" % i for i in range(1, 8)] + ["SaveStateToFile"] + \
                  ["LoadStateSlot%d" % i for i in range(1, 8)] + ["LoadStateSlotAuto", "LoadStateFromFile"]


def mesen_key(k):
    k = (k or "").upper()
    if k in MESEN_KEY: return MESEN_KEY[k]
    if len(k) == 1 and "A" <= k <= "Z": return 44 + ord(k) - ord("A")
    if len(k) == 1 and k.isdigit(): return 34 + int(k)
    if re.match(r"^F([1-9]|1[0-9]|2[0-4])$", k): return 89 + int(k[1:])
    return 0


def mesen_pad(n, name):
    return 0x1000 + (n - 1) * 0x100 + MESEN_PAD.index(name) + 1


# which Mesen KeyMapping fields each console uses, as retropad names: A / B = the console's A / B (PC Engine I / II,
# Master System 2 / 1 - Core/SMS/Input/SmsController.h, Core/PCE/Input/PceController.h). The panel layout is
# system_buttons.PAD (B1 = b, B2 = a, B5 = y, B6 = x, B7 = l, B3 = r), the one RetroArch and the controls cards use.
MESEN_FIELDS = {"snes": emu_fields("mesen-snes"), "gba": emu_fields("mesen-gba"), "basic": emu_fields("mesen-basic")}
# config section -> (port -> player), controller type for a port that has none, field set
MESEN_PORTS = {
    "Snes": ({"Port1": 1, "Port2": 2, "Port1A": 1, "Port1B": 2, "Port1C": 3, "Port1D": 4, "Port2A": 2, "Port2B": 3, "Port2C": 4},
             {"Port1": "SnesController", "Port2": "SnesController"}, "snes"),
    "Nes": ({"Port1": 1, "Port2": 2, "Port1A": 1, "Port1B": 2, "Port1C": 3, "Port1D": 4},
            {"Port1": "NesController", "Port2": "NesController"}, "basic"),
    "Gameboy": ({"Controller": 1}, {"Controller": "GameboyController"}, "basic"),
    "Gba": ({"Controller": 1}, {"Controller": "GbaController"}, "gba"),
    "PcEngine": ({"Port1": 1, "Port1A": 1, "Port1B": 2, "Port1C": 3, "Port1D": 4}, {"Port1": "PceController"}, "basic"),
    "Sms": ({"Port1": 1, "Port2": 2}, {"Port1": "SmsController", "Port2": "SmsController"}, "basic"),
    "Cv": ({"Port1": 1, "Port2": 2}, {"Port1": "ColecoVisionController", "Port2": "ColecoVisionController"}, "basic"),
    "Ws": ({"ControllerHorizontal": 1}, {"ControllerHorizontal": "WsController"}, "ws"),
}


def mesen_settings(cfg, players):
    """Mesen 2's settings.json: per console, each port's Mapping1 = that player's panel keys, Mapping2 = XInput pad N in
    Mesen's own Xbox layout (UI/Config/KeyPresets.cs ApplyXboxLayout); every shortcut cleared; no update check, no
    single instance (a second start must not hand its game to a hidden first one)."""
    keys = dict(players)
    for sec, (ports, types, kind) in MESEN_PORTS.items():
        s = cfg.setdefault(sec, {})
        for port, n in ports.items():
            k = keys.get(n)
            if k is None:
                continue
            pc = s.setdefault(port, {})
            if pc.get("Type") in (None, "None") and port in types:
                pc["Type"] = types[port]
            m1 = {f: 0 for f in ("A", "B", "X", "Y", "L", "R", "Up", "Down", "Left", "Right", "Start", "Select", "U", "D",
                                 "TurboA", "TurboB", "TurboX", "TurboY", "TurboL", "TurboR", "TurboSelect", "TurboStart", "GenericKey1")}
            m2 = dict(m1)
            for f, pad in MESEN_FIELDS.get(kind, MESEN_FIELDS["basic"]).items():
                m1[f] = mesen_key(k.get("P%d%s" % (n, PAD[pad])))
            m1["Start"] = mesen_key(k.get("P%dSTART" % n))
            m1["Select"] = mesen_key(k.get("P%dCOIN" % n))
            for d, kk in DIRS[n].items():
                m1[d.capitalize()] = mesen_key(kk)
            m2.update({"A": mesen_pad(n, "B"), "B": mesen_pad(n, "A"), "Select": mesen_pad(n, "Back"), "Start": mesen_pad(n, "Start"),
                       "Up": mesen_pad(n, "Up"), "Down": mesen_pad(n, "Down"), "Left": mesen_pad(n, "Left"), "Right": mesen_pad(n, "Right")})
            if kind in ("snes", "gba"):
                m2.update({"X": mesen_pad(n, "Y"), "Y": mesen_pad(n, "X"), "L": mesen_pad(n, "L1"), "R": mesen_pad(n, "R1")})
            elif kind == "ws":
                # WonderSwan: the Y pad is the U / D / L / R fields - player 2's stick on the panel, the right stick on a pad
                for d, f in (("up", "U"), ("down", "D"), ("left", "L"), ("right", "R")):
                    m1[f] = mesen_key(DIRS[2][d])
                    m2[f] = mesen_pad(n, "RT " + d.capitalize())
            for name, m in (("Mapping1", m1), ("Mapping2", m2)):
                cur = pc.get(name) if isinstance(pc.get(name), dict) else {}
                cur.update(m)
                pc[name] = cur
    pref = cfg.setdefault("Preferences", {})
    pref["AutomaticallyCheckForUpdates"] = False
    pref["SingleInstance"] = False
    pref["AutoHideMenu"] = True          # no menu bar over the game in full screen (UI/Windows/MainWindow.axaml.cs)
    have = {x.get("Shortcut"): x for x in pref.get("ShortcutKeys") or [] if isinstance(x, dict)}
    for name in MESEN_SHORTCUTS:
        have.setdefault(name, {"Shortcut": name})
    zero = {"Key1": 0, "Key2": 0, "Key3": 0}
    for x in have.values():
        x["KeyCombination"] = dict(zero)
        x["KeyCombination2"] = dict(zero)
    pref["ShortcutKeys"] = list(have.values())
    return cfg


# ---- DuckStation key names (src/common/thirdparty/usb_key_code_data.inl)
DUCK_KEY = {"LCONTROL": "LeftControl", "RCONTROL": "RightControl", "LALT": "LeftAlt", "RALT": "RightAlt", "LSHIFT": "LeftShift",
            "RSHIFT": "RightShift", "SPACE": "Space", "ENTER": "Enter", "TAB": "Tab", "BACKSLASH": "Backslash", "SLASH": "Slash",
            "EQUALS": "Equal", "MINUS": "Minus", "COMMA": "Comma", "PERIOD": "Period", "STOP": "Period", "COLON": "Semicolon",
            "QUOTE": "Quote", "UP": "UpArrow", "DOWN": "DownArrow", "LEFT": "LeftArrow", "RIGHT": "RightArrow"}
# PlayStation pad = the controls card's layout (system_buttons.NATIVE["psx"])
DUCK_PAD = emu_fields("duckstation")
# the first pad (SDL-0, src/util/sdl_input_source.cpp Xbox names)
DUCK_SDL = {"Cross": "A", "Circle": "B", "Square": "X", "Triangle": "Y", "L1": "LeftShoulder", "R1": "RightShoulder",
            "L2": "+LeftTrigger", "R2": "+RightTrigger", "L3": "LeftStick", "R3": "RightStick", "Start": "Start",
            "Select": "Back", "Analog": "Guide", "Up": "DPadUp", "Down": "DPadDown", "Left": "DPadLeft", "Right": "DPadRight",
            "LUp": "-LeftY", "LDown": "+LeftY", "LLeft": "-LeftX", "LRight": "+LeftX", "RUp": "-RightY", "RDown": "+RightY",
            "RLeft": "-RightX", "RRight": "+RightX", "SmallMotor": "SmallMotor", "LargeMotor": "LargeMotor"}


def duck_key(k):
    k = (k or "").upper()
    if not k:
        return None
    return "Keyboard/" + DUCK_KEY.get(k, k)


def duckstation_settings(path, players):
    """DuckStation's settings.ini text: our [Main] / [AutoUpdater] values, [Hotkeys] emptied, [Pad1]-[Pad4] rewritten
    (one line per binding; DuckStation reads a key listed twice as two bindings). Everything else stays."""
    lines = open(path, encoding="utf-8-sig", errors="replace").read().splitlines() if os.path.exists(path) else []
    pads = {}
    for n, k in players:
        b = [("Type", "AnalogController")]
        for name, pad in DUCK_PAD.items():
            v = duck_key(k.get("P%d%s" % (n, PAD[pad])))
            if v:
                b.append((name, v))
        for name, what in (("Start", "START"), ("Select", "COIN")):
            v = duck_key(k.get("P%d%s" % (n, what)))
            if v:
                b.append((name, v))
        for d, kk in DIRS[n].items():
            b.append((d.capitalize(), duck_key(kk)))
            b.append(("L" + d.capitalize(), duck_key(kk)))       # the left stick too, for analog-only games
        if n == 1:
            b += [(name, "SDL-0/" + v) for name, v in DUCK_SDL.items()]
        pads["Pad%d" % n] = b
    sets = {"Main": {"SetupWizardIncomplete": "false", "ConfirmPowerOff": "false", "SaveStateOnExit": "false",
                     "PauseOnFocusLoss": "false", "StartFullscreen": "true"},
            "AutoUpdater": {"CheckAtStartup": "false"},
            "InputSources": {"SDL": "true"}}
    out, sec, seen = [], None, set()

    def end_section():
        add = []
        if sec in pads:
            add += ["%s = %s" % kv for kv in pads[sec]]
        if sec in sets:
            add += ["%s = %s" % kv for kv in sets[sec].items() if kv[0] not in seen_keys]
        if add:
            blanks = 0
            while out and not out[-1].strip():               # the section's lines go before its closing blank line
                out.pop()
                blanks += 1
            out.extend(add + [""] * blanks)
    seen_keys = set()
    for ln in lines:
        st = ln.strip()
        if st.startswith("[") and st.endswith("]"):
            end_section()
            sec = st[1:-1]
            seen.add(sec)
            seen_keys = set()
            out.append(ln)
            continue
        key = ln.split("=", 1)[0].strip() if "=" in ln else None
        if sec == "Hotkeys" and key:
            continue                                          # every hotkey off
        if sec in pads and key:
            continue                                          # ours, written at the section's end
        if sec in sets and key in sets[sec]:
            out.append("%s = %s" % (key, sets[sec][key]))
            seen_keys.add(key)
            continue
        out.append(ln)
    end_section()
    for name in list(sets) + list(pads) + ["Hotkeys"]:
        if name not in seen:
            out += ["", "[%s]" % name]
            if name in sets:
                out += ["%s = %s" % kv for kv in sets[name].items()]
            if name in pads:
                out += ["%s = %s" % kv for kv in pads[name]]
    return "\n".join(out).rstrip("\n") + "\n"


def vk(k):
    k = k.upper()
    return VK.get(k, k if len(k) == 1 and k.isalnum() else None)


def pcsx2(k):
    k = canon(k)
    return "Keyboard/" + PCSX2.get(k, k)


def dinput(k):
    k = canon(k)
    return DINPUT.get(k, k)


QT_SYM = {"EQUALS": "=", "MINUS": "-", "COMMA": ",", "PERIOD": ".", "SLASH": "/", "BACKSLASH": "\\"}
QT_MORE = {"TAB": 16777217, "ENTER": 16777220, "ESC": 16777216, "PAGEUP": 16777238, "PAGEDOWN": 16777239, "HOME": 16777232}


def qt(k):
    k = canon(k)
    if k in QT:
        return QT[k]
    if k in QT_MORE:
        return QT_MORE[k]
    if k in QT_SYM:
        return ord(QT_SYM[k])
    if re.match(r"^F([1-9]|1[0-9]|2[0-4])$", k):
        return 16777263 + int(k[1:])                   # Qt::Key_F1 = 0x01000030
    return ord(k) if len(k) == 1 else None


def qt_name(code, ks):
    """the panel key (of ks) a Qt key code stands for, or None"""
    return next((k for k in ks if qt(k) == code), None)


def nk(k):
    k = canon(k)
    if k in NK: return NK[k]
    if re.match(r"^F([1-9]|1[0-2])$", k): return 130 + int(k[1:])
    if len(k) == 1 and k.isalpha(): return ord(k) - ord("A") + 29
    if len(k) == 1 and k.isdigit(): return 7 + int(k)
    return None


SUPERMODEL = {"LCONTROL": "KEY_LEFTCTRL", "RCONTROL": "KEY_RIGHTCTRL", "LALT": "KEY_LEFTALT", "RALT": "KEY_RIGHTALT",
              "LSHIFT": "KEY_LEFTSHIFT", "RSHIFT": "KEY_RIGHTSHIFT", "SPACE": "KEY_SPACE", "ENTER": "KEY_RETURN",
              "UP": "KEY_UP", "DOWN": "KEY_DOWN", "LEFT": "KEY_LEFT", "RIGHT": "KEY_RIGHT", "BACKSLASH": "KEY_BACKSLASH",
              "SLASH": "KEY_SLASH"}


def supermodel_key(k):
    k = k.upper()
    return SUPERMODEL.get(k, "KEY_" + k)


# DirectInput scan codes (Model 2's .input files)
DIK = {"ESCAPE": 0x01, "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06, "6": 0x07, "7": 0x08, "8": 0x09, "9": 0x0A,
       "0": 0x0B, "Q": 0x10, "W": 0x11, "E": 0x12, "R": 0x13, "T": 0x14, "Y": 0x15, "U": 0x16, "I": 0x17, "O": 0x18,
       "P": 0x19, "LCONTROL": 0x1D, "A": 0x1E, "S": 0x1F, "D": 0x20, "F": 0x21, "G": 0x22, "H": 0x23, "J": 0x24,
       "K": 0x25, "L": 0x26, "LSHIFT": 0x2A, "Z": 0x2C, "X": 0x2D, "C": 0x2E, "V": 0x2F, "B": 0x30, "N": 0x31, "M": 0x32,
       "LALT": 0x38, "SPACE": 0x39, "UP": 0xC8, "DOWN": 0xD0, "LEFT": 0xCB, "RIGHT": 0xCD, "ENTER": 0x1C, "TAB": 0x0F}
def dik(k):
    return DIK.get(k.upper())


def emulator_running(*names):
    """True when one of these programs runs (an emulator writes its control file back when it closes)"""
    try:
        import subprocess
        o = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30).stdout.lower()
        return any('"%s.exe"' % n.lower() in o for n in names)
    except Exception:
        return False


def real_wiimote():
    """a real Wii Remote is paired with this PC (Bluetooth name RVL-CNT-01 / Nintendo RVL-...)"""
    try:
        import subprocess
        o = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match 'RVL-CNT|Nintendo RVL' } | Select-Object -First 1 -ExpandProperty FriendlyName"],
                           capture_output=True, text=True, timeout=30).stdout
        return bool(o.strip())
    except Exception:
        return False


def backup(p):
    if os.path.exists(p) and not os.path.exists(p + ".am-bak"):
        shutil.copy2(p, p + ".am-bak")


def set_ini(path, section, values, drop=None, text=None):
    """Set key = value lines inside [section] (keys matched case-insensitively); drop = a test for lines to remove.
    text = work on this text instead of the file's (a second section of the same file, no temporary file)."""
    if text is None:
        text = open(path, encoding="utf-8-sig", errors="replace").read() if os.path.exists(path) else ""
    lines = text.splitlines()
    out, sec, done, found = [], None, set(), False
    def flush():
        for k, v in values.items():
            if k.lower() not in done:
                out.append("%s = %s" % (k, v))
    for l in lines:
        s = l.strip()
        if s.startswith("[") and s.endswith("]"):
            if sec == section:
                flush()
            sec = s[1:-1]; found = found or sec == section
            out.append(l); continue
        if sec == section and "=" in l:
            k = l.split("=", 1)[0].strip()
            if drop and drop(k, l):
                continue
            hit = next((x for x in values if x.lower() == k.lower()), None)
            if hit:
                out.append("%s = %s" % (hit, values[hit])); done.add(hit.lower()); continue
        out.append(l)
    if sec == section:
        flush()
    if not found:
        out += ["", "[%s]" % section] + ["%s = %s" % kv for kv in values.items()]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--emulators", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="write nothing; compare every config with the table line by line (order ignored) and exit 1 "
                         "when an emulator's keys drifted (tools/Test-Controls.py)")
    a = ap.parse_args()
    if a.check:
        a.dry_run = True
    drift = []

    def same(old, new):
        """the same settings, whatever their order: what --check compares"""
        norm = lambda t: sorted(l.strip() for l in t.splitlines() if l.strip())
        if norm(old) == norm(new):
            return True, []
        o, n = set(norm(old)), set(norm(new))
        return False, ["   on disk:  " + l for l in sorted(o - n)][:8] + ["   table:    " + l for l in sorted(n - o)][:8]
    panel = json.load(open(os.path.join(a.manifest, "panel.json"), encoding="utf-8"))
    # a racing rig's panel.json has no player keys (RACE1, 2026-12-05: KeyError 'players'): nothing to write then
    p1 = next((p for p in panel.get("players") or [] if p.get("position") == "P1"), None)
    if not p1 or not p1.get("keys"):
        print("panel keys: the panel has no player 1 keys (" + os.path.join(a.manifest, "panel.json") +
              ") - nothing written; a racing rig's wheel and pedals are set by its own tools")
        return 0
    key = {pad: p1["keys"].get("P1" + btn) for pad, btn in PAD.items()}          # retropad name -> panel key name
    done = []

    def write(path, text):
        # unchanged files are not touched (the boot runs this every start)
        old = None
        if os.path.exists(path):
            try:
                old = open(path, encoding="utf-8-sig", errors="replace").read()
                if old == text:
                    return
            except OSError:
                pass
        if a.check:
            ok, lines = same(old or "", text) if old is not None else (False, ["   missing"])
            if not ok:
                drift.append("DRIFT " + path); drift.extend(lines)
            return
        if a.dry_run:
            done.append("would write " + path); return
        backup(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(text)
        done.append(path)

    def write_bytes(path, data):
        if os.path.exists(path) and open(path, "rb").read() == data:
            return
        if a.check:
            old = open(path, "rb").read() if os.path.exists(path) else None
            ok, lines = (same(old.decode("utf-8", "replace"), data.decode("utf-8", "replace"))
                         if old is not None else (False, ["   missing"]))
            if not ok:
                drift.append("DRIFT " + path); drift.extend(lines)
            return
        if a.dry_run:
            done.append("would write " + path); return
        backup(path)
        open(path, "wb").write(data)
        done.append(path)

    E = a.emulators
    players = sorted(((int(re.sub(r"\D", "", pl.get("position", "P1")) or 1), pl.get("keys") or {}) for pl in panel["players"]),
                     key=lambda x: x[0])[:4]
    ks = panel_keys(panel, players)                  # every key the panel sends (players, sticks, admin HOME)
    mk = menu_key(panel, ks)                         # the admin SETUP key (TAB): an emulator's own menu only
    hk = ks | ({mk} if mk else set())                # what an emulator hotkey must not sit on
    home = admin_key(panel, "HOME")                  # the pedestal's HOME button: its key is set in panel.json "admin"
    # once it is learned (12-05: not known yet) - until then the consoles' HOME (Wii U, Switch, 3DS) stays unbound
    # ---- Flycast (portable: emu.cfg and mappings\ next to flycast.exe). Read from Flycast's source: core/input/mapping.cpp
    # (button names; a trailing 1 / 2 / 3 on a name = Dreamcast port 2 / 3 / 4 - until 2026-11-30 player 2 was written
    # with a "2", i.e. port 3), gamepad_device.cpp (make_mapping_filename: "<api>_<device>[_arcade].cfg"; a device on
    # maple port 4 = "all ports", the only way one keyboard drives ports 2-4: emu.cfg [input] maple_<unique id>, the
    # SDL keyboard's id is sdl_keyboard). SDL scancodes. The first XInput pad keeps Flycast's own default mapping on
    # port 1. Esc = btn_escape: Flycast quits, which is also what AmPanel's exit guard asks for.
    p = os.path.join(E, "flycast", "flycast.exe")
    if os.path.exists(p):
        def flycast_map(names, coin):
            binds = []
            for n, k in players:
                suf = "" if n == 1 else str(n - 1)
                for btn, nm in names:
                    c = sdl(k.get("P%d%s" % (n, btn), "") or "")
                    if c:
                        binds.append("%d:%s%s" % (c, nm, suf))
                if coin:
                    c = sdl(k.get("P%dCOIN" % n, "") or "")
                    if c:
                        binds.append("%d:%s%s" % (c, coin, suf))
                for d, kk in DIRS[n].items():
                    c = sdl(kk)
                    if c:
                        binds.append("%d:btn_dpad1_%s%s" % (c, d, suf))
            return binds
        # Naomi / Naomi 2 / Atomiswave: the panel's own button numbers - button 1-6 = Naomi buttons 1-6 (btn_a, b, c, x,
        # y, z), start, coin = btn_d (core/hw/maple/maple_jvs.cpp naomi_button_mapping)
        arcade = flycast_map([("B1", "btn_a"), ("B2", "btn_b"), ("B3", "btn_c"), ("B4", "btn_x"), ("B5", "btn_y"),
                              ("B6", "btn_z"), ("START", "btn_start")], "btn_d")
        arcade += ["%d:btn_dpad2_up" % 60, "%d:btn_dpad2_down" % 61, "41:btn_escape"]   # F3 service, F4 test, Esc quits
        # Dreamcast: the controls card's layout (system_buttons.NATIVE["dreamcast"]), as RetroArch's Flycast core had it
        # on the panel: B1 = A, B2 = B, B5 = X, B6 = Y, B8 / B4 = the L / R triggers
        dc = flycast_map([(PAD[pad], nm) for nm, pad in emu_fields("flycast-dc").items()] + [("START", "btn_start")], None)
        dc += ["41:btn_escape"]
        for fname, binds in (("SDL_Keyboard_arcade.cfg", arcade), ("SDL_Keyboard.cfg", dc)):
            text = "[emulator]\nmapping_name = ArcadeMaster panel (tools/Set-EmulatorPanelKeys.py)\nversion = 3\n\n[digital]\n" + \
                   "".join("bind%d = %s\n" % (i, b) for i, b in enumerate(binds))
            write(os.path.join(E, "flycast", "mappings", fname), text)
        cfg = os.path.join(E, "flycast", "emu.cfg")
        if not emulator_running("flycast"):          # Flycast writes emu.cfg back when it closes
            write(cfg, set_ini(cfg, "input", {"maple_sdl_keyboard": "4"}))
    # ---- Mesen 2 (NES, SNES, GB / GBC, GBA, PC Engine, Master System / Game Gear / SG-1000, ColecoVision, WonderSwan):
    # its settings.json beside Mesen.exe, which is also what makes it portable (UI/Config/ConfigManager.cs HomeFolder).
    # A missing one is started here (Mesen fills in the rest at its first start); the launchers start Mesen with
    # --doNotSaveSettings, so what is written here stays.
    if os.path.exists(os.path.join(E, "mesen2", "Mesen.exe")) and not emulator_running("Mesen"):
        p = os.path.join(E, "mesen2", "settings.json")
        try:
            cur = open(p, encoding="utf-8-sig").read() if os.path.exists(p) else None
            cfg = json.loads(cur) if cur else {"Version": "2.1.1", "ConfigUpgrade": MESEN_CONFIG_DONE}
        except ValueError:
            cfg = None
        if cfg is None:
            print("  Mesen 2: settings.json is not valid JSON - left as it is")
        else:
            mesen_settings(cfg, players)
            write(p, json.dumps(cfg, indent=2) + "\n")
    # ---- PlayStation: DuckStation (portable: portable.txt -> settings.ini beside the exe, src/core/core.cpp). The
    # setup wizard, update check, power-off question and save state on exit are turned off; every hotkey is cleared
    # (its defaults sit on panel keys: Space = pause, F1-F4 save states, Tab fast forward; Esc opened its pause menu).
    # Pads 1-2 = the panel's players 1-2, plus the first pad (SDL-0, Xbox names) on pad 1; pads 3-4 = players 3-4 are
    # multitap slots 1B / 1C and only play with [ControllerPorts] MultitapMode on (src/core/controller.cpp).
    # Key names: src/common/thirdparty/usb_key_code_data.inl; pad names: src/util/sdl_input_source.cpp.
    ds = os.path.join(E, "duckstation", "duckstation-qt-x64-ReleaseLTCG.exe")
    if os.path.exists(ds) and not emulator_running("duckstation-qt-x64-ReleaseLTCG"):
        d = os.path.dirname(ds)
        if not os.path.exists(os.path.join(d, "portable.txt")) and not a.dry_run:
            open(os.path.join(d, "portable.txt"), "w").close()
            done.append(os.path.join(d, "portable.txt"))
        write(os.path.join(d, "settings.ini"), duckstation_settings(os.path.join(d, "settings.ini"), players))
    # ---- PS3: ArcadeMaster's RPCS3 (portable: config\input_configs\global\Default.yml). Player 1 and 2 = the panel's two
    # sides (keyboard handler, Qt key names), player 3 = the first XInput pad. Format from RPCS3's source
    # (Emu/Io/pad_config.h: "Player N Input" -> Handler / Device / Config; Input/keyboard_pad_handler.cpp key names).
    if os.path.exists(os.path.join(E, "rpcs3", "rpcs3.exe")):
        QTN = {"LCONTROL": "Ctrl", "RCONTROL": "Ctrl", "LALT": "Alt", "RALT": "Alt", "LSHIFT": "Shift", "RSHIFT": "Shift",
               "SPACE": "Space", "ENTER": "Return", "UP": "Up", "DOWN": "Down", "LEFT": "Left", "RIGHT": "Right"}
        qn = lambda k: QTN.get((k or "").upper(), (k or "").upper())
        blocks = []
        for pl in panel["players"][:2]:
            n = int(re.sub(r"\D", "", pl.get("position", "P1")) or 1)
            k = pl.get("keys") or {}
            dirs = DIRS1 if n == 1 else DIRS2
            cfg = {"Cross": "B1", "Circle": "B2", "Square": "B3", "Triangle": "B4", "L1": "B5", "R1": "B6",
                   "Start": "START", "Select": "COIN"}
            lines = ["Player %d Input:" % n, "  Handler: Keyboard", "  Device: Keyboard", "  Config:"]
            for name, b in cfg.items():
                v = k.get("P%d%s" % (n, b))
                if v:
                    lines.append('    %s: "%s"' % (name, qn(v)))
            for d, kk in dirs.items():
                cap = d.capitalize()
                lines.append('    %s: "%s"' % (cap, qn(kk)))
                lines.append('    Left Stick %s: "%s"' % (cap, qn(kk)))
            lines.append('  Buddy Device: ""')
            blocks.append("\n".join(lines))
        blocks.append("Player 3 Input:\n  Handler: XInput\n  Device: XInput Pad #1\n  Buddy Device: \"\"")
        write(os.path.join(E, "rpcs3", "config", "input_configs", "global", "Default.yml"), "\n".join(blocks) + "\n")
    # ---- PS2: PCSX2 (button layout = system_buttons.NATIVE["ps2"])
    p = os.path.join(E, "pcsx2", "inis", "PCSX2.ini")
    if os.path.exists(p):
        m = emu_fields("pcsx2")
        # player 2 on the panel's P2 keys (2P stand-up audit 2026-11-29: PCSX2 had no Pad2); with a player 2, player 1's
        # right stick no longer sits on P2's stick keys (R F D G moved both)
        p2pcsx = next((pp for pp in panel["players"] if pp.get("position") == "P2"), None)
        keyP2x = {pad: (p2pcsx or {}).get("keys", {}).get("P2" + btn) for pad, btn in PAD.items()}
        pads = {}
        for sec_name, keys, dirs, rstick in (("Pad1", key, DIRS1, None if p2pcsx else DIRS2), ("Pad2", keyP2x, DIRS2, None)):
            if sec_name == "Pad2" and not p2pcsx:
                continue
            kb = {n: pcsx2(keys[pad]) for n, pad in m.items() if keys.get(pad)}
            for d, k in dirs.items():
                kb[d.capitalize()] = pcsx2(k); kb["L" + d.capitalize()] = pcsx2(k)
            for d, k in (rstick or {}).items():
                kb["R" + d.capitalize()] = pcsx2(k)
            pads[sec_name] = kb
        # PCSX2 keeps each binding of a button as its own line: our keyboard lines + the pad lines (XInput-0/...) stay.
        # [Hotkeys]: a hotkey the panel can set off goes (pedestal audit 2026-12-05: TogglePause on Space = P1 B3 / R1
        # froze the game; F5 / F6 / F9 on player 3 / 4 buttons, HoldTurbo on Period = player 3's stick, Shift + R);
        # PCSX2 only fills in default hotkeys when its settings are reset (pcsx2/ImGui/FullscreenUI "Restore Defaults").
        # Its pause menu (OpenPauseMenu, on Esc) also gets the admin SETUP key (Tab), the menu button of the panel.
        def pcsx2_tokens(val):
            return [x.strip()[len("Keyboard/"):] if x.strip().startswith("Keyboard/") else "~" + x.strip() for x in val.split("&")]
        lines = open(p, encoding="utf-8-sig").read().splitlines()
        out, sec, seen = [], None, set()
        menu_line = "OpenPauseMenu = " + pcsx2(mk) if mk and admin_does("ps2", "SETUP") else None
        for l in lines:
            s = l.strip()
            if s.startswith("["):
                if sec in pads:
                    out += ["%s = %s" % kv for kv in pads[sec].items()]
                if sec == "Hotkeys" and menu_line and menu_line not in out:
                    while out and not out[-1].strip():
                        out.pop()
                    out += [menu_line, ""]
                sec = s[1:-1]; seen.add(sec)
            elif sec in pads and "Keyboard/" in l:
                continue
            elif sec == "Hotkeys" and "=" in l:
                name, val = [x.strip() for x in l.split("=", 1)]
                if l.strip() == menu_line:
                    pass
                elif clashes(pcsx2_tokens(val), hk):
                    continue
            out.append(l)
        if sec in pads:
            out += ["%s = %s" % kv for kv in pads[sec].items()]
        if sec == "Hotkeys" and menu_line and menu_line not in out:
            out.append(menu_line)
        for sec_name, kb in pads.items():
            if sec_name not in seen:
                out += ["", "[%s]" % sec_name, "Type = DualShock2"] + ["%s = %s" % kv for kv in kb.items()]
        write(p, "\n".join(out) + "\n")
    # ---- Xbox: xemu (SDL scancodes)
    p = os.path.join(E, "xemu", "xemu.toml")
    if os.path.exists(p):
        m = emu_fields("xemu")
        v = {n: sdl(key[pad]) for n, pad in m.items() if key.get(pad)}
        for d, k in DIRS1.items():
            v["dpad_" + d] = sdl(k); v["lstick_" + d] = sdl(k)
        for d, k in DIRS2.items():
            v["rstick_" + d] = sdl(k)
        t = open(p, encoding="utf-8").read()
        body = "".join("%s = %d\n" % kv for kv in v.items() if kv[1] is not None)
        sec = re.search(r"(?ms)^\[input\.keyboard_controller_scancode_map\]\n(.*?)(?=^\[|\Z)", t)
        if sec:
            # an entry the table does not set (lstick_btn / rstick_btn were A / S = player 2's B1 / B2, pedestal audit
            # 2026-12-05) is cleared when it sits on a panel key: 0 = SDL_SCANCODE_UNKNOWN, a key never pressed
            sdl_panel = {sdl(k) for k in hk if sdl(k)}
            keep = ""
            for l in sec.group(1).splitlines():
                nm = l.split("=")[0].strip()
                if not l.strip() or nm in v:
                    continue
                try:
                    code = int(l.split("=", 1)[1].strip())
                except (IndexError, ValueError):
                    code = None
                keep += ("%s = 0\n" % nm) if code in sdl_panel else l + "\n"
            t = t[:sec.start(1)] + body + keep + "\n" + t[sec.end(1):]
        else:
            t += "\n[input.keyboard_controller_scancode_map]\n" + body
        # the panel is Xbox controller port 1 (RetroBat had put the keyboard on port 2 and left port 1 empty, pedestal
        # audit 2026-12-05). xemu's config: [input.bindings] port1-port4 = a pad's GUID or 'keyboard'.
        b = re.search(r"(?ms)^\[input\.bindings\]\n(.*?)(?=^\[|\Z)", t)
        if b:
            rest = [l for l in b.group(1).splitlines() if l.strip() and not re.match(r"^\s*port1\s*=", l)
                    and not re.match(r"^\s*port[2-4]\s*=\s*'keyboard'", l)]
            t = t[:b.start(1)] + "port1 = 'keyboard'\n" + "".join(l + "\n" for l in rest) + "\n" + t[b.end(1):]
        else:
            t += "\n[input.bindings]\nport1 = 'keyboard'\n"
        write(p, t)
    # ---- Xbox 360: Xenia (virtual-key codes)
    # Xenia-Edge (emulators\xenia, xenia-edge.config.toml - the Batocera 44 pick, installed by Update-Emulators -Update
    # xenia, 2026-11-29) is a Canary fork with the same keybind_* names: before its first start it has no config, so it
    # starts from Canary's (already set up: disclaimer, paths, keys) and gets the panel's keys like the others
    edge = os.path.join(E, "xenia", "xenia-edge.config.toml")
    canary = os.path.join(E, "xenia-canary", "xenia-canary.config.toml")
    if os.path.exists(os.path.join(E, "xenia", "xenia_edge.exe")) and not os.path.exists(edge) and os.path.exists(canary) and not a.dry_run:
        shutil.copyfile(canary, edge)
        print("  Xenia-Edge: config started from Xenia Canary's")
    for name, cfg in (("xenia-canary", "xenia-canary"), ("xenia", "xenia-edge"), ("xenia", "xenia")):
        p = os.path.join(E, name, cfg + ".config.toml")
        if not os.path.exists(p):
            continue
        m = emu_fields("xenia")
        v = {"keybind_" + n: vk(key[pad]) for n, pad in m.items() if key.get(pad)}
        for d, k in DIRS1.items():
            v["keybind_dpad_" + d] = vk(k); v["keybind_left_thumb_" + d] = vk(k)
        for d, k in DIRS2.items():
            v["keybind_right_thumb_" + d] = vk(k)
        v["keybind_left_thumb"] = ""; v["keybind_right_thumb"] = ""          # were F / K: player 2 keys
        t = open(p, encoding="utf-8").read()
        for k2, val in v.items():
            t, n = re.subn(r'(?m)^(%s\s*=\s*)"[^"]*"' % re.escape(k2), lambda mm: mm.group(1) + '"%s"' % val, t)
        write(p, t)
    # ---- GameCube: Dolphin (DirectInput key names); Wii remotes are left alone. The folder is dolphin-emu (RetroBat) or
    # Dolphin (the 2P stand-up's frontend copy, where the panel stick drove only the D-pad: main stick, C-stick and L / R
    # were bound to pad names and dead). A panel with a player 2 gets GCPad2 on player 2's keys; with one player, player
    # 2's stick is player 1's C-stick (camera).
    p2pan = next((pp for pp in panel["players"] if pp.get("position") == "P2"), None)
    keyP2 = {pad: (p2pan or {}).get("keys", {}).get("P2" + btn) for pad, btn in PAD.items()}
    dols = [next((os.path.join(E, d) for d in ("dolphin-emu", "Dolphin") if os.path.exists(os.path.join(E, d, "User", "Config", "GCPadNew.ini"))), None)]
    # Triforce (F-Zero AX, Mario Kart Arcade GP 1 / 2, Virtua Striker 2002): one Dolphin per game, both pads were on
    # Xbox pads this cabinet does not have - the panel did nothing (2P stand-up audit 2026-11-29)
    tri = os.path.join(E, "Dolphin Triforce")
    if os.path.isdir(tri):
        dols += sorted(os.path.join(tri, d) for d in os.listdir(tri) if os.path.exists(os.path.join(tri, d, "User", "Config", "GCPadNew.ini")))
    # never on a wheel cabinet: WheelMap owns Dolphin / Triforce there (F-Zero AX and Mario Kart GP on the wheel)
    try:
        wheel = bool(json.load(open(os.path.join(a.manifest, "cabinet.json"), encoding="utf-8-sig")).get("capabilities", {}).get("wheel"))
    except Exception:
        wheel = False
    for dol in ([] if wheel else [d for d in dols if d]):
        p = os.path.join(dol, "User", "Config", "GCPadNew.ini")
        m = emu_fields("dolphin-gc")
        # RetroBat's analog-trigger and modifier keys sat on Home / End / Insert / Delete: off
        text = None
        for section, keys, dirs, cstick in (("GCPad1", key, DIRS1, None if p2pan else DIRS2), ("GCPad2", keyP2, DIRS2, None)):
            if section == "GCPad2" and not p2pan:
                continue
            # a C-stick without keys loses its lines: Dolphin drops empty lines when it saves, so "C-Stick/Up = " never
            # stayed and --check reported drift (pedestal audit 2026-12-05)
            drop = (lambda k, l, cs=cstick: k in ("Triggers/L-Analog", "Triggers/R-Analog", "Main Stick/Modifier", "C-Stick/Modifier")
                    or (cs is None and k in ("C-Stick/Up", "C-Stick/Down", "C-Stick/Left", "C-Stick/Right")))
            v = {"Device": "DInput/0/Keyboard Mouse"}
            # a button the panel does not have (L on a 6-button panel) is cleared: a pad name there means nothing
            v.update({n: (dinput(keys[pad]) if keys.get(pad) else "") for n, pad in m.items()})
            for d, k in dirs.items():
                v["Main Stick/" + d.capitalize()] = dinput(k); v["D-Pad/" + d.capitalize()] = dinput(k)
            if cstick:
                for d in DIRS1:
                    v["C-Stick/" + d.capitalize()] = dinput(cstick[d])
            text = set_ini(p, section, v, drop, text)
        write(p, text)
        # Hotkeys.ini: a hotkey the panel can set off is cleared (pedestal audit 2026-12-05: Load State 5-7 on F5-F7 =
        # player 3's buttons, Toggle Pause on F10 = player 4's, Alt + F5..F8 / Alt + E / Alt + S = B2 + a player 3 / 2 / 4
        # key connected Wii Remotes, ejected the disc). Expressions: `F10`, @(Alt+RETURN), @(`Ctrl`+`Shift`+`O`); pad
        # inputs (Back + `Button X`) are no panel keys. General/Exit stays on Esc.
        hp = os.path.join(dol, "User", "Config", "Hotkeys.ini")
        if os.path.exists(hp):
            off = {}
            for l in open(hp, encoding="utf-8-sig", errors="replace").read().splitlines():
                if "=" not in l or l.strip().startswith("["):
                    continue
                name, val = [x.strip() for x in l.split("=", 1)]
                if name == "Device" or not val:
                    continue
                alts = [re.sub(r"^@\((.*)\)$", r"\1", x.strip()) for x in val.split("|")]
                if any(clashes(alt.split("+"), hk) for alt in alts):
                    off[name] = ""
            if off:
                write(hp, set_ini(hp, "Hotkeys", off))
    # ---- Model 2: m2emulator CFG\<rom>.input. One little-endian DWORD per control slot, then a 2-DWORD trailer
    # (tools/wheelmap/templates/m2emulator.json). The fighting / action / gun games share one 25-slot table: per player
    # Up, Down, Left, Right, Button 1-4, Start, Coin (P1 slots 0-9, P2 10-19), then Service, Test and 3 debug keys.
    # 2P stand-up audit 2026-11-29: 18 of these games were bound to a joystick only (start = joy button), so the panel
    # did nothing; only vf2 / vstriker had keys. Keyboard codes are DirectInput scan codes. Other layouts (driving =
    # WheelMap's; sports, twin-stick) are left alone, and so is everything while the emulator runs (it writes the file
    # back when it closes).
    m2 = os.path.join(E, "m2emulator", "CFG")
    if os.path.isdir(m2) and not emulator_running("emulator", "emulator_multicpu"):
        p2pan2 = next((pp for pp in panel["players"] if pp.get("position") == "P2"), None)
        k1 = p1["keys"]; k2 = (p2pan2 or {}).get("keys", {})
        plan = []
        for pl, keys, dirs in (("P1", k1, DIRS1), ("P2", k2, DIRS2)):
            seq = [dirs["up"], dirs["down"], dirs["left"], dirs["right"]] + [keys.get(pl + "B%d" % n) for n in (1, 2, 3, 4)] \
                + [keys.get(pl + "START"), keys.get(pl + "COIN")]
            plan += [dik(k) if k else None for k in seq]
        if all(c is not None for c in plan[:10]):
            for f in sorted(os.listdir(m2)):
                if not f.lower().endswith(".input"):
                    continue
                fp = os.path.join(m2, f)
                b = bytearray(open(fp, "rb").read())
                if len(b) != 108:
                    continue
                for i, code in enumerate(plan):
                    if code is not None:
                        b[i * 4:i * 4 + 4] = int(code).to_bytes(4, "little")
                write_bytes(fp, bytes(b))
    # ---- Model 3: Supermodel (Config\Supermodel.ini). Each panel button carries its roles across Model 3's game types
    # (system_buttons.NATIVE["model3"]); player 2's for the two-player fighters. Only the keyboard part of a line changes:
    # a JOY / MOUSE binding on the same line (WheelMap's, a gun's) stays.
    p = os.path.join(E, "supermodel", "Config", "Supermodel.ini")
    if os.path.exists(p):
        p2 = next((pp for pp in panel["players"] if pp.get("position") == "P2"), None)
        key2 = {pad: (p2 or {}).get("keys", {}).get("P2" + btn) for pad, btn in PAD.items()}
        roles = {"b": ["Punch", "Shift", "ShortPass", "VR1", "ViewChange", "TwinJoyShot1", "AnalogJoyTrigger", "Trigger",
                       "AnalogTriggerLeft", "SkiPollLeft"],
                 "a": ["Kick", "Beat", "LongPass", "VR2", "HandBrake", "RearBrake", "TwinJoyShot2", "AnalogJoyEvent",
                       "Offscreen", "AnalogTriggerRight", "SkiPollRight"],
                 "r": ["Guard", "Charge", "Shoot", "VR3", "MusicSelect", "AnalogJoyTrigger2"],
                 "r2": ["Escape", "Jump", "VR4", "AnalogJoyEvent2"],
                 "y": ["TwinJoyTurbo1"], "x": ["TwinJoyTurbo2"], "l2": ["GearShiftN"], "start": ["Start1"], "select": ["Coin1"]}
        want = {}
        for pad, names in roles.items():
            if key.get(pad):
                for n in names:
                    want["Input" + n] = supermodel_key(key[pad])
        for pad, n in (("b", "Punch2"), ("a", "Kick2"), ("r", "Guard2"), ("r2", "Escape2"), ("start", "Start2"), ("select", "Coin2")):
            if key2.get(pad):
                want["Input" + n] = supermodel_key(key2[pad])
        for d, k in DIRS1.items():
            want["InputJoy" + d.capitalize()] = supermodel_key(k)
        for d, k in DIRS2.items():
            want["InputJoy" + d.capitalize() + "2"] = supermodel_key(k)
        t = open(p, encoding="utf-8", errors="replace").read()

        def fix(m):
            name, val, tail = m.group(1), m.group(2), m.group(3)
            # the panel's key first; every other binding already on the line stays (a second key someone added on
            # purpose - Start on Enter too - a wheel, a gun, the mouse); NONE goes once a real binding is there
            keep = [tok.strip() for tok in val.split(",") if tok.strip() and tok.strip().upper() not in ("NONE", want[name].upper())]
            return '%s = "%s"%s' % (name, ",".join([want[name]] + keep), tail)
        rx = re.compile(r'^(%s)\s*=\s*"([^"]*)"(.*)$' % "|".join(re.escape(k) for k in want), re.M)
        write(p, rx.sub(fix, t))
    # ---- Wii: Dolphin's Wii Remote 1 - a real one stays (the 2P stand-up pairs real remotes); without one paired, an
    # emulated Wii Remote + Nunchuk on the panel (layout = system_buttons.NATIVE["wii"]), the trackball / mouse as pointer
    p = os.path.join(E, "dolphin-emu", "User", "Config", "WiimoteNew.ini")
    if os.path.exists(os.path.join(E, "dolphin-emu")) and not real_wiimote():
        m = emu_fields("dolphin-wii")
        v = {"Source": "1", "Device": "DInput/0/Keyboard Mouse", "Extension": "Nunchuk"}
        v.update({n: dinput(key[pad]) for n, pad in m.items() if key.get(pad)})
        shake = pad_of("wii", "SHAKE")
        if key.get(shake):
            for axis in ("X", "Y", "Z"):
                v["Shake/" + axis] = dinput(key[shake])
        for d, k in DIRS1.items():
            v["D-Pad/" + d.capitalize()] = dinput(k); v["Nunchuk/Stick/" + d.capitalize()] = dinput(k)
        v.update({"IR/Up": "`Cursor Y-`", "IR/Down": "`Cursor Y+`", "IR/Left": "`Cursor X-`", "IR/Right": "`Cursor X+`"})
        write(p, set_ini(p, "Wiimote1", v))
    # ---- PSP: PPSSPP (keyboard = device 1, Android key codes)
    exe = os.path.join(E, "ppsspp", "PPSSPPWindows64.exe")
    if os.path.exists(exe):
        # PPSSPP's own rule (Windows/main.cpp InitMemstickDirectory): installed.txt beside the program wins - its first
        # line is the memory stick folder (empty: Documents\PPSSPP); without it, memstick\ beside the program. A
        # portable.txt or a memstick\ folder does not count while installed.txt is there (pedestal audit 2026-12-05:
        # installed.txt pointed at R:\CP78\RetroBat\saves\psp, so the keys written to memstick\ were never read and
        # PPSSPP played on RetroBat's Z / X / A / S / Space keys)
        inst = os.path.join(E, "ppsspp", "installed.txt")
        mem = os.path.join(E, "ppsspp", "memstick")
        if os.path.exists(inst):
            try:
                first = (open(inst, encoding="utf-8-sig", errors="replace").readline() or "").rstrip("\r\n")
            except OSError:
                first = ""
            mem = first if first.strip() else os.path.join(os.path.expanduser("~"), "Documents", "PPSSPP")
        p = os.path.join(mem, "PSP", "SYSTEM", "controls.ini")
        if not os.path.isdir(mem):
            print("  PPSSPP: its memory stick folder %s is not there - controls not written" % mem)
        else:
            m = emu_fields("ppsspp")
            v = {n: "1-%d" % nk(key[pad]) for n, pad in m.items() if key.get(pad)}
            for d, k in DIRS1.items():
                v[d.capitalize()] = "1-%d" % nk(k); v["An." + d.capitalize()] = "1-%d" % nk(k)
            # Pause = PPSSPP's pause menu: Esc, and the admin SETUP key (Tab), the panel's menu button
            v["Pause"] = ",".join("1-%d" % c for c in [NK["ESC"]] + ([nk(mk)] if mk and nk(mk) and admin_does("psp", "SETUP") else []))
            # every other line (RetroBat's: RapidFire on LShift = B4, Fast-forward on Tab ...) loses its keyboard keys
            # that the panel sends; a pad's binding (10-...) on the same line stays
            nk_panel = {nk(k) for k in hk if nk(k)}
            ours = {x.lower(): x for x in v}
            old = open(p, encoding="utf-8-sig", errors="replace").read() if os.path.exists(p) else ""
            cleaned, sec = [], None
            for l in old.splitlines():
                s = l.strip()
                if s.startswith("[") and s.endswith("]"):
                    sec = s[1:-1]
                elif sec == "ControlMapping" and "=" in l:
                    name, val = [x.strip() for x in l.split("=", 1)]
                    parts = [x.strip() for x in val.split(",") if x.strip()]
                    if name.lower() in ours:
                        # ours: the panel's key(s) first, then the line's pad bindings (10-... XInput, 20-... DirectInput)
                        nm = ours[name.lower()]
                        v[nm] = ",".join([v[nm]] + [x for x in parts if not x.startswith("1-") and x not in v[nm].split(",")])
                    else:
                        keep = [x for x in parts if not (x.startswith("1-") and x[2:].isdigit() and int(x[2:]) in nk_panel)]
                        if keep != parts:
                            l = "%s = %s" % (name, ",".join(keep))
                cleaned.append(l)
            write(p, set_ini(p, "ControlMapping", v, text="\n".join(cleaned)))
    # ---- 3DS: Citra / Azahar (Qt key codes)
    for name in ("citra-canary", "citra", "azahar", "lime3ds"):
        p = os.path.join(E, name, "user", "config", "qt-config.ini")
        if not os.path.exists(p):
            continue
        m = emu_fields("citra")
        v = {n: qt(key[pad]) for n, pad in m.items() if key.get(pad)}
        for d, k in DIRS1.items():
            v["button_" + d] = qt(k)
        stick = lambda ks: ("down:code$0%d$1engine$0keyboard,engine:analog_from_button,left:code$0%d$1engine$0keyboard,modifier:code$0%d$1engine$0keyboard,"
                            "modifier_scale:0.500000,right:code$0%d$1engine$0keyboard,up:code$0%d$1engine$0keyboard") % (qt(ks["down"]), qt(ks["left"]), QT_F12, qt(ks["right"]), qt(ks["up"]))
        t = open(p, encoding="utf-8").read()
        for k2, val in v.items():
            t = set_qt(t, r"profiles\1\%s" % k2, '"code:%d,engine:keyboard"' % val)
        t = set_qt(t, r"profiles\1\circle_pad", '"%s"' % stick(DIRS1))
        t = set_qt(t, r"profiles\1\c_stick", '"%s"' % stick(DIRS2))
        # HOME, Power, Debug, GPIO14 sat on player 3 / 4 keys (B = P4 B1 went to the HOME menu, V = P4's stick left
        # pressed Power, O = P3 B4 Debug; pedestal audit 2026-12-05): unbound (code 0, a key never pressed); HOME takes
        # the pedestal's HOME button once panel.json "admin" knows its key
        for b in ("button_home", "button_power", "button_debug", "button_gpio14"):
            if b == "button_home" and home and qt(home) and admin_does("3ds", "HOME"):
                t = set_qt(t, r"profiles\1\%s" % b, '"code:%d,engine:keyboard"' % qt(home))
                continue
            mm = re.search(r'(?m)^profiles\\1\\%s="code:(\d+),engine:keyboard"' % b, t)
            if b == "button_home" or (mm and qt_name(int(mm.group(1)), hk)):
                t = set_qt(t, r"profiles\1\%s" % b, '"code:0,engine:keyboard"')
        write(p, qt_shortcuts_off(t, hk))
    # ---- Switch: Yuzu and its forks (Qt key codes)
    for name in ("yuzu", "suyu", "sudachi", "citron", "eden"):
        p = os.path.join(E, name, "user", "config", "qt-config.ini")
        if not os.path.exists(p):
            continue
        m = emu_fields("yuzu")
        v = {n: qt(key[pad]) for n, pad in m.items() if key.get(pad)}
        for d, k in {"dup": "UP", "ddown": "DOWN", "dleft": "LEFT", "dright": "RIGHT"}.items():
            v["button_" + d] = qt(k)
        kb = lambda c: "engine$0keyboard$1code$0%d$1toggle$00" % c
        stick = lambda ks: "engine:analog_from_button,up:%s,left:%s,modifier:%s,modifier_scale:0.500000,down:%s,right:%s" % (
            kb(qt(ks["up"])), kb(qt(ks["left"])), kb(QT_F12), kb(qt(ks["down"])), kb(qt(ks["right"])))
        t = open(p, encoding="utf-8").read()
        for k2, val in v.items():
            t = set_qt(t, "player_0_" + k2.replace("button_dup", "button_dup"), '"engine:keyboard,code:%d,toggle:0"' % val)
        t = set_qt(t, "player_0_lstick", '"%s"' % stick(DIRS1))
        t = set_qt(t, "player_0_rstick", '"%s"' % stick(DIRS2))
        # L3 / R3 were F / G = player 2's stick (moving it clicked the sticks), SL / SR on Q / E = P2 B3 / P4 B2
        # (pedestal audit 2026-12-05): a button not in the table that sits on a panel key is unbound (code 0, the way
        # yuzu writes an empty one); HOME takes the pedestal's HOME button once panel.json "admin" knows its key
        for b in ("button_lstick", "button_rstick", "button_sl", "button_sr", "button_slleft", "button_srleft",
                  "button_slright", "button_srright", "button_home", "button_screenshot"):
            if b in v:
                continue
            if b == "button_home" and home and qt(home) and admin_does("switch", "HOME"):
                t = set_qt(t, "player_0_" + b, '"engine:keyboard,code:%d,toggle:0"' % qt(home))
                continue
            mm = re.search(r'(?m)^player_0_%s="engine:keyboard,code:(\d+),toggle:0"' % b, t)
            if mm and qt_name(int(mm.group(1)), hk):
                t = set_qt(t, "player_0_" + b, '"engine:keyboard,code:0,toggle:0"')
        write(p, qt_shortcuts_off(t, hk))
    if a.check:
        for d in drift:
            print(d)
        n = sum(1 for d in drift if d.startswith("DRIFT"))
        print("panel keys check: %s" % ("every emulator matches the table" if not n else "%d config(s) drifted" % n))
        raise SystemExit(1 if n else 0)
    for d in done:
        print("  " + d)
    print("panel keys: %d emulator configs%s" % (len(done), " (dry run)" if a.dry_run else ""))


def qt_shortcuts_off(t, hk):
    """Yuzu's / Citra's keyboard shortcuts (Shortcuts\\<window>\\<name>\\KeySeq=Ctrl+Q) that the panel can set off are
    emptied (pedestal audit 2026-12-05: F5 Stop Emulation = player 3's B5, F6 Restart = P3 B6, Ctrl+Q = B1 + P2 B3 quit,
    Ctrl+C = B1 + B7, Ctrl+Shift, "-" / "=" = player 3's stick). Esc (exit full screen) is no panel key and stays; the
    controller shortcuts (Controller_KeySeq: Minus+Plus ...) are the emulated pad's and stay too."""
    for mm in list(re.finditer(r"(?m)^(Shortcuts\\.*\\KeySeq)=(.*)$", t)):
        if clashes(qt_seq_tokens(mm.group(2)), hk):
            t = set_qt(t, mm.group(1), "")
    return t


def set_qt(t, k, val):
    """A Qt ini value and its \\default=false line (Qt writes both; default=true would make the program use its own)."""
    rx = re.compile(r"(?m)^%s=.*$" % re.escape(k))
    if rx.search(t):
        t = rx.sub(lambda m: "%s=%s" % (k, val), t)
    else:
        t = re.sub(r"(?m)^\[Controls\]\s*$", lambda m: "[Controls]\n%s=%s" % (k, val), t, count=1)
    dk = re.compile(r"(?m)^%s\\default=.*$" % re.escape(k))
    return dk.sub(lambda m: "%s\\default=false" % k, t) if dk.search(t) else t.replace("%s=%s" % (k, val), "%s\\default=false\n%s=%s" % (k, k, val), 1)


if __name__ == "__main__":
    main()
