r"""Repo test: a console game lights only the buttons it uses (James 2026-12-01, Wii U: "these game systems dont use all
8 buttons ... we have major regression going on here"). Run by tools\Test-ArcadeMaster.ps1 or alone:
python -u tools/tests/test_console_buttons.py

1. every tools\console-buttons\<system>.json is a known system, names only buttons its pad has on the panel, has short
   labels and a confidence (the same rules as tools\Test-Controls.py's 'data' check)
2. system_buttons.game_buttons maps console names to the retropad buttons NATIVE puts them on, matches a game across
   regions / revisions, and returns None for a game with no entry
3. New-PanelControlsArt.pad_sig with a game's buttons lights only those (+ START / COIN) and labels them 'B · JUMP';
   without, the system's whole pad stays
4. New-LedColorsAuto.system_lights writes '@<list>/<item>' with exactly the game's buttons + START / COIN
Exit 0 = all passed; 1 = the failures are printed.
"""
import importlib.util
import json
import os
import sys
import tempfile

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import system_buttons as SB  # noqa: E402

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(TOOLS, file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# 1. the tables
d = os.path.join(TOOLS, "console-buttons")
for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
    if not f.endswith(".json"):
        continue
    system = f[:-5]
    check(system in SB.NATIVE, f"{f}: unknown system")
    if system not in SB.NATIVE:
        continue
    allowed = {v.upper() for k, v in SB.NATIVE[system].items() if k not in ("start", "select")}
    for item, v in json.load(open(os.path.join(d, f), encoding="utf-8")).items():
        if item.startswith("_"):
            continue
        b = v.get("buttons")
        check(isinstance(b, dict), f"{system}/{item}: buttons must be an object")
        for k, lab in (b or {}).items():
            check(k.upper() in allowed, f"{system}/{item}: {k} is not a {system} button on the panel")
            check(len(str(lab)) <= 14, f"{system}/{item}: label '{lab}' is over 14 characters")
        check(v.get("conf") in ("high", "medium", "low"), f"{system}/{item}: conf")

# 2. lookups, with a table of our own
SB._GAMES = {"wiiu": {}}
fake = {"Bayonetta 2 (USA)": {"buttons": {"B": "Jump", "Y": "Shoot", "ZR": "Dodge"}, "conf": "high"},
        "Stick Only (USA)": {"buttons": {}, "conf": "high"}}
for item, v in fake.items():
    SB._GAMES["wiiu"][item.lower()] = v
    SB._GAMES["wiiu"].setdefault("~" + SB.title_key(item), v)
gb = SB.game_buttons("wiiu", "Bayonetta 2 (USA)")
check(gb == {"b": "Jump", "y": "Shoot", "r2": "Dodge"}, f"game_buttons maps console names to retropad: {gb}")
check(SB.game_buttons("wiiu", "Bayonetta 2 (Europe) (v16)") == gb, "a region / revision shares the answer")
check(SB.game_buttons("wiiu", "Not Listed (USA)") is None, "a game with no entry gives None")
check(SB.game_buttons("wiiu", "Stick Only (USA)") == {}, "a stick-only game gives no buttons, not None")

# 3. the card
art = load("am_panel_art", "New-PanelControlsArt.py")
whole = art.pad_sig("wiiu")
game = art.pad_sig("wiiu", used=gb)
lit_whole = sum(1 for x in whole.labels if x)
lit_game = sum(1 for x in game.labels if x)
nb = int((art.PANEL.get('players') or [{}])[0].get('buttons', 6))
check(lit_whole == min(8, nb), f"without data the Wii U card lights every pad button the panel has ({lit_whole}/{nb})")
check(lit_game == 3, f"Bayonetta 2 lights its 3 buttons, not {lit_game}")
check(any(x.startswith("B · ") and "Jump" in x for x in game.labels), f"labels say what a button does: {game.labels}")
check(game.pad[7] is True and whole.pad[7] is False, "the card knows it shows the game's own buttons")
check(game.key() != whole.key(), "a per-game card is a different card file")
check(sum(1 for x in art.pad_sig("wiiu", used={}).labels if x) == 0, "a stick-only game lights no pad button")

# 4. the lights
led = load("am_led_auto", "New-LedColorsAuto.py")
with tempfile.TemporaryDirectory() as t:
    os.makedirs(os.path.join(t, "collections", "Wii U"))
    os.makedirs(os.path.join(t, "launchers.windows"))
    open(os.path.join(t, "collections", "Wii U", "settings.conf"), "w").write("launcher = AM_DL_wiiu\n")
    open(os.path.join(t, "launchers.windows", "AM_DL_wiiu.conf"), "w").write("executable = C:\\x\\Cemu.exe\n")
    out = {}
    led.system_lights(t, out)
    g = out.get("@Wii U/bayonetta 2 (usa)")
    check(g is not None, f"a per-game light entry is written: {sorted(out)[:4]}")
    if g:
        want = {"P1" + SB.PAD[p] for p in ("b", "y", "r2", "start", "select")}
        want |= set(SB.admin_lights("wiiu", {}))     # EXIT, in the card's green
        check(set(g) == want, f"lights = the game's buttons + START / COIN: {sorted(g)} vs {sorted(want)}")
    check(len(out.get("@Wii U", {})) == 10 + len(SB.admin_lights("wiiu", {})), "the list-wide entry (games without data) still lights the whole pad")

for f_ in fails:
    print("FAIL", f_)
print("console buttons: %s" % ("all passed" if not fails else "%d failed" % len(fails)))
sys.exit(1 if fails else 0)
