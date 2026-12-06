r"""Button colours for every game LEDBlinky's Colors.ini doesn't know (James 2026-11-26: "Certain games like 1943 missing
buttons we should detect and assign colors").

Writes <manifest>\led-colors-auto.json { "<game>": { "P1B1": [r,g,b], ..., "P1START": [...] } } (LEDBlinky's 0-48 scale),
which AmPanel uses when Colors.ini has no entry for a game:
  1. a clone takes its parent's Colors.ini colours (meta.db cloneOf: 1943u, 1943kai -> 1943);
  2. anything else gets colours from what it really uses - players and buttons from MAME's controls
     (mame-inputs.json) or the catalog (games.json: TeknoParrot and the rest): buttons 1-8 in a fixed palette,
     start / coin white, unused buttons off.
  python tools/New-LedColorsAuto.py --manifest R:/ArcadeMaster/manifest --retrofe R:/ArcadeMaster/frontend/LEGENDS-am
"""
import argparse
import json
import os
import re
import sqlite3

# the on-screen controls card's button colours (New-PanelControlsArt.py BTN_COLORS: magenta, cyan, amber, green,
# violet, orange, ice, red) on LEDBlinky's 0-48 scale, so the panel lights the colour the screen shows (James: "the 3rd
# button should be yellow ... or the screen indicator is wrong")
CARD_RGB = [(255, 47, 160), (46, 200, 255), (255, 176, 0), (61, 220, 132), (123, 92, 255), (255, 138, 61),
            (155, 231, 255), (255, 90, 90)]
PALETTE = [[round(v * 48 / 255) for v in c] for c in CARD_RGB]
WHITE = [36, 36, 36]
COIN = [48, 48, 0]                    # James: start white, coin yellow, for every player
NAMES = {"red": [48, 0, 0], "blue": [0, 0, 48], "green": [0, 48, 0], "yellow": [48, 48, 0], "white": [48, 48, 48],
         "black": [0, 0, 0], "orange": [48, 20, 0], "purple": [36, 0, 48], "cyan": [0, 48, 48], "pink": [48, 8, 30]}


def read_ini(path):
    games, sec = {}, None
    for line in open(path, encoding="latin-1"):
        s = line.strip()
        if not s or s[0] in ";#":
            continue
        if s.startswith("[") and s.endswith("]"):
            sec = s[1:-1].strip().lower(); games.setdefault(sec, {}); continue
        if sec and "=" in s:
            k, v = s.split("=", 1); games[sec][k.strip().upper()] = v.strip()
    return games


def palette(path):
    p = dict(NAMES)
    sec = None
    if os.path.exists(path):
        for line in open(path, encoding="latin-1"):
            s = line.strip()
            if s.startswith("["):
                sec = s.lower(); continue
            if sec == "[colors]" and "=" in s:
                k, v = s.split("=", 1); parts = v.split(",")
                if len(parts) == 3:
                    try:
                        p[k.strip().lower()] = [int(x) for x in parts]
                    except ValueError:
                        pass
    return p


def to_label(key):
    k = key.upper()
    if len(k) > 3 and k[0] == "P" and k[1].isdigit() and k[2] == "_":
        pl, rest = k[:2], k[3:]
        if rest.startswith("BUTTON"):
            return pl + "B" + rest[6:]
        if rest in ("START", "COIN"):
            return pl + rest
    return None


def from_controls(players, buttons):
    out = {}
    for p in range(1, max(1, min(players, 4)) + 1):
        out["P%dSTART" % p] = WHITE
        out["P%dCOIN" % p] = COIN
        for b in range(1, max(0, min(buttons, 8)) + 1):
            out["P%dB%d" % (p, b)] = PALETTE[b - 1]
    return out


def _list_items(settings_conf):
    """the game files a list shows (list.path files with list.extensions, as RetroFE lists them); empty if unknown"""
    conf = {}
    for line in open(settings_conf, encoding="latin-1"):
        m = re.match(r"\s*([\w.]+)\s*=\s*(.*?)\s*$", line)
        if m and not line.lstrip().startswith("#"):
            conf[m.group(1)] = m.group(2)
    path = conf.get("list.path", "")
    exts = {"." + e.strip().lower() for e in conf.get("list.extensions", "").split(",") if e.strip()}
    if not path or not os.path.isdir(path):
        return []
    out = []
    for e in os.scandir(path):
        stem, ext = os.path.splitext(e.name)
        if not e.name.startswith((".", "_")) and ext.lower() in exts and e.is_file():
            out.append(stem)
    return out


def system_lights(retrofe, out, panel=None):
    """"@<collection>": the buttons a console's games use, for every game in that list (James 2026-11-27, Wii U: "light
    up the buttons that are active and color them"). Only for direct launchers whose keys we write ourselves
    (tools/New-DirectLaunchers.py): RetroArch (players 1-4 from panel.json) and Cemu (player 1). The colours are the
    controls card's chips (system_buttons.CHIP), so the panel shows what the card says. EXIT, the menu button and HOME
    light in the card's green where they work in that system (system_buttons.admin_lights)."""
    from system_buttons import NATIVE, PAD, led_rgb, game_buttons, game_entry, _games, admin_lights
    cols = os.path.join(retrofe, "collections")
    launchers = os.path.join(retrofe, "launchers.windows")
    n = 0
    for c in (os.listdir(cols) if os.path.isdir(cols) else []):
        sc = os.path.join(cols, c, "settings.conf")
        if not os.path.exists(sc):
            continue
        m = re.search(r"^\s*launcher\s*=\s*AM_DL_(\S+)", open(sc, encoding="latin-1").read(), re.M)
        if not m or m.group(1).lower() not in NATIVE:
            continue
        lc = os.path.join(launchers, "AM_DL_%s.conf" % m.group(1))
        exe = ""
        if os.path.exists(lc):
            lt = open(lc, encoding="latin-1").read()
            e = re.search(r"^executable\s*=\s*(.+)$", lt, re.M)
            exe = os.path.basename(e.group(1).strip()).lower() if e else ""
            if exe == "cmd.exe":
                # a wrapper (Wii U: cmd /C emulators\cemu\am-wiiu.bat): the emulator is the folder it runs in
                cd = re.search(r"^currentDirectory\s*=\s*(.+)$", lt, re.M)
                folder = os.path.basename(cd.group(1).strip().rstrip("\\/")).lower() if cd else ""
                # our own Cemu build lives in emulators\cemu-am (catalog id cemu-am), the stock one in emulators\cemu
                exe = "cemu.exe" if folder in ("cemu", "cemu-am") else exe
        if exe == "retroarch.exe":
            players = (1, 2)              # the panel's 4p keys are all mapped; light the two main seats
        elif exe in ("cemu.exe", "pcsx2-qt.exe", "pcsx2-qtx64.exe", "xemu.exe", "xenia_canary.exe", "xenia_edge.exe", "xenia.exe",
                     "dolphin.exe", "ppssppwindows64.exe", "citra-qt.exe", "azahar.exe", "yuzu.exe", "suyu.exe", "supermodel.exe",
                     "eden.exe", "citron.exe", "sudachi.exe", "flycast.exe"):
            players = (1,)                # player 1's keys written by New-DirectLaunchers / Set-EmulatorPanelKeys
        else:
            continue                      # a standalone whose keys we don't write yet: no promise on the panel
        system = m.group(1).lower()
        lights = {}
        for p in players:
            for pad in NATIVE[system]:
                btn = PAD[pad]
                lights["P%d%s" % (p, btn)] = led_rgb(btn)
        adm = admin_lights(system, panel)
        lights.update(adm)
        out["@" + c] = lights
        n += 1
        # "@<collection>/<item>" (item lower case; AmPanel's lookup ignores case): a game in tools/console-buttons
        # lights only its own buttons + START / COIN. LedEngine.LightGame checks it before "@<collection>" (James
        # 2026-12-01, Wii U: "these game systems don't use all 8 buttons").
        # the table's own names, and every game file in the list that the table knows by its title ("Virtua Tennis 3"
        # for "Virtua Tennis 3 (USA) (En,Ja,...)"): the controls card finds those by title, so the lights must too
        names = {i for i in _games().get(system, {}) if not i.startswith("~")}
        names |= {i.lower() for i in _list_items(sc) if game_entry(system, i) is not None}
        for item in sorted(names):
            used = game_buttons(system, item) or {}
            g = {}
            for p in players:
                for pad in list(used) + ["start", "select"]:
                    if pad in NATIVE[system] and pad in PAD:
                        g["P%d%s" % (p, PAD[pad])] = led_rgb(PAD[pad])
            g.update(adm)
            out["@%s/%s" % (c, item)] = g
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--retrofe", required=True)
    a = ap.parse_args()
    lb = os.path.join(a.retrofe, "LEDBlinky")
    ini = read_ini(os.path.join(lb, "Colors.ini")) if os.path.exists(os.path.join(lb, "Colors.ini")) else {}
    pal = palette(os.path.join(lb, "Color-RGB.ini"))
    parents = {}
    db = os.path.join(a.retrofe, "meta.db")
    if os.path.exists(db):
        c = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
        for name, clone in c.execute("select name, cloneOf from Meta where cloneOf is not null and cloneOf <> ''"):
            parents.setdefault(name.lower(), clone.lower())
    machines = {}
    mi = os.path.join(a.manifest, "mame-inputs.json")
    if os.path.exists(mi):
        machines = json.load(open(mi, encoding="utf-8")).get("machines", {})
    catalog, names_of = {}, {}
    gj = os.path.join(a.manifest, "games.json")
    if os.path.exists(gj):
        g = json.load(open(gj, encoding="utf-8-sig")); g = g.get("games", g) if isinstance(g, dict) else g
        for x in (g if isinstance(g, list) else g.values()):
            ctl = x.get("controls") or {}
            players = max(int(ctl.get("players") or 0), int(ctl.get("gunPlayers") or 0))
            if ctl.get("lightgun"):
                players = max(players, 2)     # James: gun games light coin + start for P1 and P2 (2Spicy)
            gid = x["id"].split(":")[-1].lower()
            # "default (console/PC)" = the catalog guessed (Border Down: 1 player, 0 buttons) - MAME's controls win then
            guess = str(ctl.get("source") or "").startswith("default")
            catalog[gid] = (players, int(ctl.get("buttons") or 0), bool(ctl.get("flightStick")), guess)
            # RetroFE collections built from titles send the title, not the id ("After Burner Climax", not "abc")
            names_of.setdefault(gid, set()).update(
                [x.get("title") or ""] + [s.get("item") or "" for s in (x.get("sources") or []) if isinstance(s, dict)])
    names = set(machines) | set(catalog) | set(parents)
    out, n_clone, n_ctl, weak = {}, 0, 0, set()
    for n in sorted(names):
        key = n.lower()
        if key in ini:
            continue                      # LEDBlinky knows it
        par = parents.get(key)
        if par and par in ini:
            m = {}
            for k, v in ini[par].items():
                lab, rgb = to_label(k), pal.get(v.lower())
                if lab and rgb is not None:
                    m[lab] = rgb
            if m:
                out[n] = m; n_clone += 1; continue
        players = buttons = 0
        flight = False
        mm = machines.get(n) or machines.get(key)
        if key in catalog and not (catalog[key][3] and mm):
            # the frontend's own catalog first: a TeknoParrot id can be a MAME machine name too ("abc" is After Burner
            # Climax here, an ABC computer in MAME)
            players, buttons, flight, _ = catalog[key]
        elif mm:
            players = int(mm[0] or 0)
            buttons = max([int(c[1] or 0) for c in mm[1]] + [0])
            if key in catalog:
                players = max(players, catalog[key][0])     # 2Spicy: the catalog's gun players still count
        # James: every known game lights at least its players' coin + start (2Spicy: gun game, no buttons, 2 players)
        if mm is not None or key in catalog:
            m = from_controls(players or 1, buttons)
            if flight:
                # flight-stick games: the stick's own buttons too, and coin + start for both players
                for p in (1, 2):
                    m["P%dSTART" % p] = WHITE; m["P%dCOIN" % p] = COIN
                    for b in range(1, 4):
                        m["P%dB%dJOY" % (p, b)] = PALETTE[b - 1]
            out[n] = m; n_ctl += 1
            if key in catalog and catalog[key][3] and not mm:
                weak.add(key)                 # only the catalog's guess: a real game's title may replace it
    # aliases: a game's title and collection item names light the same as its id (never over a Colors.ini name)
    n_alias = 0
    taken = {k.lower() for k in out if k.lower() not in weak} | set(ini)
    for gid, alts in names_of.items():
        src = out.get(gid)
        if src is None and gid in ini:
            src = {}
            for k, v in ini[gid].items():
                lab, rgb = to_label(k), pal.get(v.lower())
                if lab and rgb is not None:
                    src[lab] = rgb
        if not src:
            continue
        for t in alts:
            t = t.strip()
            if t and t.lower() not in taken:
                if t.lower() in weak:
                    out.pop(t.lower(), None)
                out[t] = src; taken.add(t.lower()); n_alias += 1
    print("aliases: %d titles / item names" % n_alias)
    # screens that aren't games light what they take (James 2026-11-26: "need to show correct lights for accepting"):
    # the Tools / Settings pages - button 1 accepts (green), button 2 goes back (red), start accepts too - and the
    # controller question ("__chooser": button 1 = PLAY in the card's amber)
    ui = {"P1B1": [0, 48, 0], "P1B2": [48, 0, 0], "P1START": WHITE}
    for coll in ("Tools", "zzzShutdown"):
        rd = os.path.join(a.retrofe, "collections", coll, "roms")
        if os.path.isdir(rd):
            for f in os.listdir(rd):
                if f.lower().endswith(".bat"):
                    out[os.path.splitext(f)[0]] = ui
    out["__chooser"] = {"P1B1": PALETTE[2], "P1START": WHITE}
    pj = os.path.join(a.manifest, "panel.json")
    panel = json.load(open(pj, encoding="utf-8-sig")) if os.path.exists(pj) else {}
    n_sys = system_lights(a.retrofe, out, panel)
    print("system lights: %d console lists light their own buttons" % n_sys)
    path = os.path.join(a.manifest, "led-colors-auto.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    os.replace(path + ".tmp", path)
    print("led-colors-auto.json: %d games (%d from their parent's Colors.ini entry, %d from their controls); Colors.ini has %d"
          % (len(out), n_clone, n_ctl, len(ini)))


if __name__ == "__main__":
    main()
