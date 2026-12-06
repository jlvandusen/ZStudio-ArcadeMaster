r"""One table for what each panel button is on each console: the controls card (New-SystemCards.py), the emulator
configs (New-DirectLaunchers.py) and the button lights (New-LedColorsAuto.py) all read it, so the screen, the
emulator and the lit buttons always agree.
"""
import json
import os
import re

# RetroBat's keyboard layout for the panel (es_input.cfg, 2026-11-26 "bottom row"): retropad button -> panel button
PANEL = [("b", "B1"), ("a", "B2"), ("r", "B3"), ("r2", "B4"), ("y", "B5"), ("x", "B6"), ("l", "B7"), ("l2", "B8"),
         ("start", "START"), ("select", "COIN")]
PAD = dict(PANEL)

# retropad -> the console's own button names, only where the default is well known
NATIVE = {
    "nes": {"b": "B", "a": "A", "start": "START", "select": "SELECT"},
    "famicom": {"b": "B", "a": "A", "start": "START", "select": "SELECT"},
    "snes": {"b": "B", "a": "A", "y": "Y", "x": "X", "l": "L", "r": "R", "start": "START", "select": "SELECT"},
    "gb": {"b": "B", "a": "A", "start": "START", "select": "SELECT"},
    "gbc": {"b": "B", "a": "A", "start": "START", "select": "SELECT"},
    "gba": {"b": "B", "a": "A", "l": "L", "r": "R", "start": "START", "select": "SELECT"},
    "nds": {"b": "B", "a": "A", "y": "Y", "x": "X", "l": "L", "r": "R", "start": "START", "select": "SELECT"},
    # ZL / ZR (New 3DS): Set-EmulatorPanelKeys.py writes them into Citra / Azahar (button_zl / button_zr)
    "3ds": {"b": "B", "a": "A", "y": "Y", "x": "X", "l": "L", "r": "R", "l2": "ZL", "r2": "ZR", "start": "START",
            "select": "SELECT"},
    "n64": {"b": "B", "a": "A", "l": "L", "r": "R", "l2": "Z", "start": "START"},
    "wiiu": {"b": "B", "a": "A", "y": "Y", "x": "X", "l": "L", "r": "R", "l2": "ZL", "r2": "ZR", "start": "PLUS",
             "select": "MINUS"},
    "switch": {"b": "B", "a": "A", "y": "Y", "x": "X", "l": "L", "r": "R", "l2": "ZL", "r2": "ZR", "start": "PLUS",
               "select": "MINUS"},
    "gamecube": {"b": "A", "y": "B", "a": "X", "x": "Y", "r": "Z", "l2": "L", "r2": "R", "start": "START"},
    # Supermodel (its Supermodel.ini is set to the panel): each button's roles across Model 3's game types
    "model3": {"b": "PUNCH / FIRE", "a": "KICK / EVENT", "r": "GUARD / SHOOT", "r2": "ESCAPE / JUMP", "start": "START",
               "select": "COIN"},
    # an emulated Wii Remote + Nunchuk (Set-EmulatorPanelKeys.py; the trackball is the pointer)
    "wii": {"b": "A", "a": "B", "r": "1", "r2": "2", "y": "C", "x": "Z", "l": "SHAKE", "l2": "HOME", "start": "PLUS",
            "select": "MINUS"},
    "xbox": {"b": "A", "a": "B", "y": "X", "x": "Y", "l": "WHITE", "r": "BLACK", "l2": "LT", "r2": "RT", "start": "START",
             "select": "BACK"},
    "xbox360": {"b": "A", "a": "B", "y": "X", "x": "Y", "l": "LB", "r": "RB", "l2": "LT", "r2": "RT", "start": "START",
                "select": "BACK"},
    "megadrive": {"y": "A", "b": "B", "a": "C", "l": "X", "x": "Y", "r": "Z", "start": "START", "select": "MODE"},
    "sega32x": {"y": "A", "b": "B", "a": "C", "l": "X", "x": "Y", "r": "Z", "start": "START"},
    "segacd": {"y": "A", "b": "B", "a": "C", "l": "X", "x": "Y", "r": "Z", "start": "START"},
    "saturn": {"y": "A", "b": "B", "a": "C", "l": "X", "x": "Y", "r": "Z", "l2": "L", "r2": "R", "start": "START"},
    "mastersystem": {"b": "1", "a": "2", "start": "PAUSE"},
    "gamegear": {"b": "1", "a": "2", "start": "START"},
    "sg-1000": {"b": "1", "a": "2", "start": "PAUSE"},
    "pcengine": {"b": "II", "a": "I", "start": "RUN", "select": "SELECT"},
    "pcenginecd": {"b": "II", "a": "I", "start": "RUN", "select": "SELECT"},
    "neogeo": {"b": "A", "a": "B", "y": "C", "x": "D", "start": "START", "select": "COIN"},
    "neogeocd": {"b": "A", "a": "B", "y": "C", "x": "D", "start": "START", "select": "SELECT"},
    "psx": {"b": "CROSS", "a": "CIRCLE", "y": "SQUARE", "x": "TRIANGLE", "l": "L1", "r": "R1", "l2": "L2", "r2": "R2",
            "start": "START", "select": "SELECT"},
    "ps2": {"b": "CROSS", "a": "CIRCLE", "y": "SQUARE", "x": "TRIANGLE", "l": "L1", "r": "R1", "l2": "L2", "r2": "R2",
            "start": "START", "select": "SELECT"},
    "psp": {"b": "CROSS", "a": "CIRCLE", "y": "SQUARE", "x": "TRIANGLE", "l": "L", "r": "R", "start": "START", "select": "SELECT"},
    "dreamcast": {"b": "A", "a": "B", "y": "X", "x": "Y", "l2": "L", "r2": "R", "start": "START"},
    "supergrafx": {"b": "II", "a": "I", "start": "RUN", "select": "SELECT"},
    # Mesen 2's WonderSwan A / B fields (Set-EmulatorPanelKeys.py MESEN_FIELDS "basic") and mednafen_wswan's defaults
    "wswan": {"b": "B", "a": "A", "start": "START"},
    "wswanc": {"b": "B", "a": "A", "start": "START"},
    "atari2600": {"b": "FIRE", "start": "RESET", "select": "SELECT"},
    "c64": {"b": "FIRE", "start": "RUN/STOP"},
    "amiga500": {"b": "FIRE", "a": "FIRE 2"},
}
# Each emulator writer builds its own button table FROM NATIVE with fields() (Set-EmulatorPanelKeys.py, Cemu in
# New-DirectLaunchers.py), so the controls card (New-PanelControlsArt.py, New-SystemCards.py) cannot say one thing while
# the emulator does another: change a layout here and both follow.


def fields(system, names):
    """{emulator field: retropad} for one emulator, from NATIVE[system]. names = {console button: that emulator's own
    name for it}, in the order the emulator's file wants them; a console button NATIVE does not put on the panel is
    left out."""
    by_native = {v: k for k, v in NATIVE[system].items()}
    return {field: by_native[native] for native, field in names.items() if native in by_native}


def pad_of(system, native):
    """the retropad name that carries a console button on the panel (NATIVE), or None"""
    return next((k for k, v in NATIVE.get(system, {}).items() if v == native), None)


# each emulator's own name for each console button, in the order its config file lists them. A vocabulary, not a
# layout: which panel button carries the button is NATIVE's (fields()).
EMU_NAMES = {
    "pcsx2": ("ps2", {"CROSS": "Cross", "CIRCLE": "Circle", "SQUARE": "Square", "TRIANGLE": "Triangle", "L1": "L1",
                      "R1": "R1", "L2": "L2", "R2": "R2", "START": "Start", "SELECT": "Select"}),
    "duckstation": ("psx", {"CROSS": "Cross", "CIRCLE": "Circle", "SQUARE": "Square", "TRIANGLE": "Triangle", "L1": "L1",
                            "R1": "R1", "L2": "L2", "R2": "R2"}),
    "ppsspp": ("psp", {"CROSS": "Cross", "CIRCLE": "Circle", "SQUARE": "Square", "TRIANGLE": "Triangle", "L": "L", "R": "R",
                       "START": "Start", "SELECT": "Select"}),
    "xemu": ("xbox", {"A": "a", "B": "b", "X": "x", "Y": "y", "WHITE": "white", "BLACK": "black", "LT": "ltrigger",
                      "RT": "rtrigger", "START": "start", "BACK": "back"}),
    "xenia": ("xbox360", {"A": "a", "B": "b", "X": "x", "Y": "y", "LB": "left_shoulder", "RB": "right_shoulder",
                          "LT": "left_trigger", "RT": "right_trigger", "START": "start", "BACK": "back"}),
    "dolphin-gc": ("gamecube", {"A": "Buttons/A", "B": "Buttons/B", "X": "Buttons/X", "Y": "Buttons/Y", "Z": "Buttons/Z",
                                "L": "Triggers/L", "R": "Triggers/R", "START": "Buttons/Start"}),
    "dolphin-wii": ("wii", {"A": "Buttons/A", "B": "Buttons/B", "1": "Buttons/1", "2": "Buttons/2", "C": "Nunchuk/Buttons/C",
                            "Z": "Nunchuk/Buttons/Z", "HOME": "Buttons/Home", "PLUS": "Buttons/+", "MINUS": "Buttons/-"}),
    "citra": ("3ds", {"A": "button_a", "B": "button_b", "X": "button_x", "Y": "button_y", "L": "button_l", "R": "button_r",
                      "ZL": "button_zl", "ZR": "button_zr", "START": "button_start", "SELECT": "button_select"}),
    "yuzu": ("switch", {"A": "button_a", "B": "button_b", "X": "button_x", "Y": "button_y", "L": "button_l", "R": "button_r",
                        "ZL": "button_zl", "ZR": "button_zr", "PLUS": "button_plus", "MINUS": "button_minus"}),
    # Cemu's controllerProfiles mapping ids (src/input/emulated/VPADController.h)
    "cemu": ("wiiu", {"A": 1, "B": 2, "X": 3, "Y": 4, "L": 5, "R": 6, "ZL": 7, "ZR": 8, "PLUS": 9, "MINUS": 10}),
    "flycast-dc": ("dreamcast", {"A": "btn_a", "B": "btn_b", "X": "btn_x", "Y": "btn_y", "L": "btn_trigger_left",
                                 "R": "btn_trigger_right"}),
    # Mesen 2's KeyMapping fields: A / B are the console's A / B (and PC Engine I / II, Master System 2 / 1, the same
    # retropad buttons in NATIVE)
    "mesen-snes": ("snes", {"A": "A", "B": "B", "X": "X", "Y": "Y", "L": "L", "R": "R"}),
    "mesen-gba": ("gba", {"A": "A", "B": "B", "L": "L", "R": "R"}),
    "mesen-basic": ("nes", {"A": "A", "B": "B"}),
}


def emu_fields(emu):
    """{emulator field: retropad} for one emulator of EMU_NAMES"""
    system, names = EMU_NAMES[emu]
    return fields(system, names)


# every control of the console's own pad that the controls card lists as NOT on the panel when NATIVE does not place
# it (James 2026-11-30, Wii U card: "missing their correct buttons"). Only controls; the sticks are in STICKS.
FULL = {
    "wiiu": ["A", "B", "X", "Y", "L", "R", "ZL", "ZR", "PLUS", "MINUS", "L3", "R3", "HOME"],
    "switch": ["A", "B", "X", "Y", "L", "R", "ZL", "ZR", "PLUS", "MINUS", "L3", "R3", "HOME", "CAPTURE"],
    "gamecube": ["A", "B", "X", "Y", "Z", "L", "R", "START"],
    "wii": ["A", "B", "1", "2", "C", "Z", "PLUS", "MINUS", "HOME", "SHAKE"],
    "ps2": ["CROSS", "CIRCLE", "SQUARE", "TRIANGLE", "L1", "R1", "L2", "R2", "START", "SELECT", "L3", "R3"],
    "psx": ["CROSS", "CIRCLE", "SQUARE", "TRIANGLE", "L1", "R1", "L2", "R2", "START", "SELECT"],
    "psp": ["CROSS", "CIRCLE", "SQUARE", "TRIANGLE", "L", "R", "START", "SELECT"],
    "xbox": ["A", "B", "X", "Y", "WHITE", "BLACK", "LT", "RT", "START", "BACK", "L3", "R3"],
    "xbox360": ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "START", "BACK", "L3", "R3", "GUIDE"],
    "3ds": ["A", "B", "X", "Y", "L", "R", "ZL", "ZR", "START", "SELECT", "HOME"],
    "dreamcast": ["A", "B", "X", "Y", "L", "R", "START"],
    "saturn": ["A", "B", "C", "X", "Y", "Z", "L", "R", "START"],
    "nds": ["A", "B", "X", "Y", "L", "R", "START", "SELECT", "TOUCH"],
    "snes": ["A", "B", "X", "Y", "L", "R", "START", "SELECT"],
    "megadrive": ["A", "B", "C", "X", "Y", "Z", "START", "MODE"],
}
# what the panel's stick drives (every writer puts player 1's stick on the D-pad and, where the pad has one, the left
# stick), and the second stick: "always" = player 2's stick is this console's second stick (xemu, Xenia, Cemu, Citra,
# Yuzu write it so); "solo" = only on a panel without a player 2 (PCSX2's right stick, Dolphin's C-stick: with a player
# 2 those keys are player 2's). A console stick not driven is listed as not on the panel.
STICKS = {
    "wiiu": ("D-PAD + LEFT STICK", "RIGHT STICK", "always"), "switch": ("D-PAD + LEFT STICK", "RIGHT STICK", "always"),
    "xbox": ("D-PAD + LEFT STICK", "RIGHT STICK", "always"), "xbox360": ("D-PAD + LEFT STICK", "RIGHT STICK", "always"),
    "3ds": ("D-PAD + CIRCLE PAD", "C-STICK", "always"), "ps2": ("D-PAD + LEFT STICK", "RIGHT STICK", "solo"),
    "gamecube": ("D-PAD + MAIN STICK", "C-STICK", "solo"), "psp": ("D-PAD + ANALOG", None, None),
    "wii": ("D-PAD + NUNCHUK STICK", None, None), "psx": ("D-PAD + LEFT STICK", "RIGHT STICK", "never"),
}

# what the cabinet's own admin buttons do in each console (James 2026-12-05: "Wii U home can be the home button on the
# pedestal"; the menu button on the second I-PAC sends the SETUP / TEST key, Tab). The emulator writers bind them only
# where this table says so (Set-EmulatorPanelKeys.py, Cemu in New-DirectLaunchers.py / Set-CemuPlayer1.py), and the
# controls card and the Help pages (New-PanelControlsArt.py, New-ControlsHelp.py) print them from here, so the screen
# and the emulator cannot disagree. HOME needs the button's key in panel.json "admin" HOME: until it is learned the
# console's HOME stays unbound and the card lists HOME as not on the panel. EXIT (Esc) ends every game (AmPanel's
# ExitGuard; computers want it held).
ADMIN = {
    "wiiu": {"HOME": "HOME"}, "switch": {"HOME": "HOME"}, "3ds": {"HOME": "HOME"},
    "ps2": {"SETUP": "PAUSE MENU"}, "psp": {"SETUP": "PAUSE MENU"},
}
ADMIN_BUTTON = {"HOME": "HOME BUTTON", "SETUP": "MENU BUTTON", "EXIT": "EXIT BUTTON"}


def admin_button(name, panel=None):
    """the name a player sees for admin button `name`: panel.json "adminPrinted" {"HOME": "TEST"} when the cabinet's
    button is printed otherwise (the pedestal's HOME is its TEST button, James 2026-12-06), else ADMIN_BUTTON"""
    printed = ((panel or {}).get("adminPrinted") or {}).get(name)
    return ("%s BUTTON" % printed.upper()) if printed else ADMIN_BUTTON.get(name, name)


def admin_does(system, name):
    """what the admin button `name` (HOME, SETUP) does in `system`'s emulator, or None"""
    return ADMIN.get((system or "").lower(), {}).get(name)


def admin_live(system, panel):
    """{admin button: console action} that really work on this panel: HOME only once panel.json "admin" has its key,
    SETUP (the menu button) when the panel has one"""
    adm = (panel or {}).get("admin") or {}
    out = {}
    for name, does in ADMIN.get((system or "").lower(), {}).items():
        key = adm.get(name) or (adm.get("TEST") if name == "SETUP" else None)
        if key:
            out[name] = does
    return out


# the lights of the cabinet's own buttons during a console game (James 2026-12-05: "ensure that all LED work on the
# controls are properly assigned and aligned"). The card's green HOME / MENU / EXIT line names them, so they light in
# that green: EXIT always, HOME and the menu button where admin_live says they work. LED labels are LEDBlinky's input
# map names (the menu button, Tab, is labelled TEST on the pedestal).
ADMIN_LED = {"EXIT": ("EXIT",), "SETUP": ("SETUP", "TEST"), "HOME": ("HOME",)}
ADMIN_RGB = "3ddc84"        # New-PanelControlsArt.py GREEN, the admin line's colour


def admin_lights(system, panel):
    """{LED label: [r,g,b] 0-48} for the cabinet buttons that work in `system`'s games"""
    rgb = [round(int(ADMIN_RGB[i:i + 2], 16) * 48 / 255) for i in (0, 2, 4)]
    out = {}
    # panel.json "adminNames" {"LED": "HOME"}: the input map's label for that button (the pedestal's HOME is its LED port)
    alias = (panel or {}).get("adminNames") or {}
    adm = (panel or {}).get("admin") or {}
    for name in ["EXIT"] + list(admin_live(system, panel)):
        labels = list(ADMIN_LED.get(name, (name,))) + [l for l, n in alias.items() if n == name]
        # a label the panel knows lights only when it sends this button's key: the pedestal's TEST moved off Tab to 0
        # (James 2026-12-06, "test and setup are still lighting each other"), so the menu button lights SETUP alone
        key = adm.get(name) or (adm.get("TEST") if name == "SETUP" else None)
        for label in labels:
            if key and adm.get(label) and adm.get(label) != key and alias.get(label) != name:
                continue
            out[label] = rgb
    return out


_HOLD = None


def exit_hold(system):
    """True when the Exit button must be HELD to end this system's games (tools/exit-rules.json "hold": computers use
    Esc in their games - C64 RUN/STOP, Amiga), so a tap stays a key press for the game"""
    global _HOLD
    if _HOLD is None:
        _HOLD = set()
        try:
            rules = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "exit-rules.json"),
                                   encoding="utf-8-sig"))
            for r in (rules.get("rules", rules) if isinstance(rules, dict) else rules):
                if isinstance(r, dict) and r.get("hold") and r.get("emulator"):
                    _HOLD.add(re.sub(r"^am_rb_", "", str(r["emulator"]).lower()))
        except (OSError, ValueError):
            pass
    s = (system or "").lower()
    return any(s == h or (len(h) >= 3 and s.startswith(h)) for h in _HOLD)


def exit_text(system):
    """the Exit button's line on the controls card and in Help"""
    return "HOLD EXIT TO END THE GAME" if exit_hold(system) else "EXIT ENDS THE GAME"


# a modern pad, for systems without a sure table: the button by its place
GENERIC = {"b": "BOTTOM", "a": "RIGHT", "y": "LEFT", "x": "TOP", "l": "L", "r": "R", "l2": "L2", "r2": "R2",
           "start": "START", "select": "SELECT"}
# the card's chip colours; the lights use the same ones
CHIP = {"B1": "ff3b3b", "B2": "ffb000", "B3": "2ec8ff", "B4": "3ddc84", "B5": "ff2fa0", "B6": "7b5cff", "B7": "9be7ff",
        "B8": "ffe259", "START": "ffffff", "COIN": "ffe259"}


# ------------------------------------------------------------------ per-game buttons (James 2026-12-01, Wii U: "these
# game systems don't use all 8 buttons"). tools/console-buttons/<system>.json: { "<item>": {"buttons": {"<console
# button>": "<what it does>"}, "conf": "high|medium|low"} }. A game listed there lights and labels only its own
# buttons; a game not listed keeps the system's whole pad. Tested by tools/tests/test_console_buttons.py.
_GAMES = None
_TAGS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")


def title_key(item):
    """'Bayonetta 2 (USA) (v16)' -> 'bayonetta 2': regions / revisions / discs share one answer"""
    return re.sub(r"[^a-z0-9]+", " ", _TAGS.sub("", item).lower()).strip()


def _games():
    global _GAMES
    if _GAMES is None:
        _GAMES = {}
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "console-buttons")
        for f in (sorted(os.listdir(d)) if os.path.isdir(d) else []):
            if not f.endswith(".json"):
                continue
            data = json.load(open(os.path.join(d, f), encoding="utf-8"))
            m = {}
            for item, v in data.items():
                if item.startswith("_") or not isinstance(v, dict):
                    continue
                m[item.lower()] = v
                m.setdefault("~" + title_key(item), v)
            _GAMES[f[:-5].lower()] = m
    return _GAMES


def game_entry(system, item):
    """the raw console-buttons entry of one game, or None"""
    m = _games().get((system or "").lower())
    if not m or not item:
        return None
    return m.get(item.lower()) or m.get("~" + title_key(item))


def game_buttons(system, item):
    """{retropad: what the button does} for the buttons one console game really uses, in NATIVE's names - or None
    when the game has no entry (then the whole pad of the system stands). A console button NATIVE does not put on the
    panel is dropped: the panel cannot press it."""
    v = game_entry(system, item)
    if v is None:
        return None
    by_native = {nv.upper(): k for k, nv in NATIVE.get(system.lower(), {}).items() if k not in ("start", "select")}
    out = {}
    for native, action in (v.get("buttons") or {}).items():
        pad = by_native.get(str(native).upper())
        if pad:
            out[pad] = str(action or "")
    return out


def led_rgb(panel_button):
    """A chip colour on LEDBlinky's 0-48 scale."""
    h = CHIP.get(panel_button, "ffffff")
    return [round(int(h[i:i + 2], 16) * 48 / 255) for i in (0, 2, 4)]
