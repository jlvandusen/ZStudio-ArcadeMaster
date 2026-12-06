r"""Help pages for each console family's controls, made from the same table as the emulator configs and the controls
card (tools/system_buttons.py: NATIVE, STICKS, ADMIN, exit-rules.json), so Help cannot say one thing while the emulator
does another (James 2026-12-05: "ensure these controls are mapped to the UI as well and stored in a contextual help").

Writes docs\wiki\Help-Controls-<Family>.md in the Help page format of tools\lib\AmHelp.ps1 (a title, a needs line,
up to 6 sections of up to 5 bullets), and tools\controls-topics.json (system -> topic, for AmPanel's game menu: the
system is the one in the game list's launcher name, AM_DL_<system>). Systems with the very same layout share one section ("Game Boy / Game Boy
Color"). The Help screen lists them (Tools > Help), and AmPanel's game menu (the menu button on a highlighted game)
opens the page of that game's system (Show-HelpScreen.ps1 -Topic).

  python tools/New-ControlsHelp.py                 write the pages (unchanged ones are not touched)
  python tools/New-ControlsHelp.py --check         exit 1 when a page differs from the table (tools/tests)
  python tools/New-ControlsHelp.py --topic-of wiiu print the Help topic id of one system (Controls-Nintendo)
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import system_buttons as SB  # noqa: E402

# the families, in Help order: (topic id, title, [systems]) - a family has at most 6 sections (AmHelp.ps1)
FAMILIES = [
    ("Controls-Nintendo", "Nintendo Controls", ["wiiu", "switch", "3ds", "gamecube", "wii", "n64"]),
    ("Controls-Nintendo-Classic", "Classic Nintendo Controls", ["nes", "famicom", "snes", "gb", "gbc", "gba", "nds"]),
    ("Controls-PlayStation", "PlayStation Controls", ["psx", "ps2", "psp"]),
    ("Controls-Xbox", "Xbox Controls", ["xbox", "xbox360"]),
    ("Controls-Sega", "Sega Controls", ["megadrive", "sega32x", "segacd", "saturn", "dreamcast", "mastersystem",
                                        "sg-1000", "gamegear"]),
    ("Controls-Arcade-Boards", "Arcade Board Controls", ["model3", "neogeo", "neogeocd"]),
    ("Controls-Other-Systems", "Other Systems' Controls", ["pcengine", "pcenginecd", "supergrafx", "wswan", "wswanc",
                                                           "atari2600", "c64", "amiga500"]),
]
# names people know the systems by (display only: the layouts are system_buttons')
NAMES = {
    "wiiu": "Wii U", "switch": "Switch", "3ds": "3DS", "gamecube": "GameCube", "wii": "Wii", "n64": "Nintendo 64",
    "nes": "NES", "famicom": "Famicom", "snes": "Super Nintendo", "gb": "Game Boy", "gbc": "Game Boy Color",
    "gba": "Game Boy Advance", "nds": "Nintendo DS", "psx": "PlayStation", "ps2": "PlayStation 2", "psp": "PSP",
    "xbox": "Xbox", "xbox360": "Xbox 360", "megadrive": "Mega Drive", "sega32x": "32X", "segacd": "Sega CD",
    "saturn": "Saturn", "dreamcast": "Dreamcast", "mastersystem": "Master System", "sg-1000": "SG-1000",
    "gamegear": "Game Gear", "model3": "Model 3", "pcengine": "PC Engine", "pcenginecd": "PC Engine CD",
    "supergrafx": "SuperGrafx", "neogeo": "Neo Geo", "neogeocd": "Neo Geo CD", "wswan": "WonderSwan",
    "wswanc": "WonderSwan Color", "atari2600": "Atari 2600", "c64": "Commodore 64", "amiga500": "Amiga",
}
SECTIONS_MAX = 6


def word(s):
    """a console button name for reading: 'TRIANGLE' -> 'Triangle', 'ZL' stays, 'PUNCH / FIRE' -> 'Punch / Fire'"""
    s = str(s)
    return s if len(s) <= 3 or not s.isalpha() and "/" not in s and " " not in s else s.title()


def row(system, buttons):
    names = SB.NATIVE.get(system, {})
    by_btn = {b: pad for pad, b in SB.PAD.items()}
    return [word(names[by_btn[b]]) if by_btn.get(b) in names else "not used" for b in buttons]


def bullets(system):
    """the 5 lines of one system: two button rows, Start / Coin, the sticks, the cabinet's own buttons"""
    names = SB.NATIVE.get(system, {})
    top, bottom = row(system, ["B1", "B2", "B3", "B4"]), row(system, ["B5", "B6", "B7", "B8"])
    out = []
    if any(x != "not used" for x in top):
        out.append("Top buttons 1 to 4: " + ", ".join(top) + ".")
    if any(x != "not used" for x in bottom):
        out.append("Bottom buttons 5 to 8: " + ", ".join(bottom) + ".")
    st, co = names.get("start"), names.get("select")
    out.append("Start = %s. %s" % (word(st) if st else "not used", ("Coin = %s." % word(co)) if co else "Coin is not used."))
    stick, second, mode = SB.STICKS.get(system) or ("D-PAD", None, None)
    s = "Stick = %s." % stick.lower().replace("d-pad", "D-pad").replace("c-stick", "C-stick")
    if second and mode == "always":
        s += " Player 2's stick = the %s." % second.lower().replace("c-stick", "C-stick")
    elif second and mode == "solo":
        s += " On a one-player panel, player 2's stick = the %s." % second.lower().replace("c-stick", "C-stick")
    out.append(s)
    adm = []
    for name, does in SB.ADMIN.get(system, {}).items():
        btn = SB.ADMIN_BUTTON.get(name, name).capitalize().replace("Home button", "HOME button")
        if name == "HOME":
            btn += " (the TEST button on the 4-player pedestal)"
        adm.append("%s = %s" % (btn, does.lower() if does != "HOME" else "HOME"))
    ex = SB.exit_text(system).capitalize().replace("exit", "Exit")
    out.append((". ".join(adm) + ". " if adm else "") + ex + ".")
    return out[:5]


def page(topic, title, systems):
    groups = []        # [(names, bullets)], systems with the same lines share one section
    for s in systems:
        if s not in SB.NATIVE:
            continue
        b = bullets(s)
        for g in groups:
            if g[1] == b:
                g[0].append(NAMES.get(s, s)); break
        else:
            groups.append(([NAMES.get(s, s)], b))
    lines = ["# " + title, "<!-- needs: any -->",
             "<!-- made by tools/New-ControlsHelp.py from tools/system_buttons.py: edit the table, not this page -->", ""]
    for names, b in groups[:SECTIONS_MAX]:
        lines.append("## " + " / ".join(names))
        lines += ["- " + x for x in b]
        lines.append("")
    if len(groups) > SECTIONS_MAX:
        raise SystemExit("%s: %d sections, the Help screen shows %d - split the family" % (topic, len(groups), SECTIONS_MAX))
    return "\n".join(lines)


def topic_of(system):
    s = (system or "").lower()
    return next((t for t, _, systems in FAMILIES if s in systems), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "docs", "wiki"))
    ap.add_argument("--check", action="store_true", help="exit 1 when a page on disk differs from the table")
    ap.add_argument("--topic-of", help="print the Help topic id of one system and stop")
    a = ap.parse_args()
    if a.topic_of:
        print(topic_of(a.topic_of) or "")
        return 0
    bad = []
    files = [(os.path.join(a.out, "Help-%s.md" % topic), page(topic, title, systems)) for topic, title, systems in FAMILIES]
    topics = {s: topic for topic, _, systems in FAMILIES for s in systems if s in SB.NATIVE}
    files.append((os.path.join(HERE, "controls-topics.json"), json.dumps(
        {"_about": "made by tools/New-ControlsHelp.py: system -> Help topic (AmPanel's game menu, CONTROLS)",
         "topics": topics}, indent=1, sort_keys=True) + "\n"))
    for p, text in files:
        old = open(p, encoding="utf-8").read() if os.path.exists(p) else None
        if old == text:
            continue
        if a.check:
            bad.append(p); continue
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("wrote " + p)
    if a.check:
        print("controls help: " + ("%d page(s) differ from tools/system_buttons.py - run tools/New-ControlsHelp.py: %s"
                                   % (len(bad), ", ".join(bad)) if bad else "every page matches the table"))
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
