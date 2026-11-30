r"""Pipmick's configured systems played on the arcade panel (James 2026-11-29: "Yes all of them use with pipmicks config"
/ "Will have to remap"). Pipmick's pack (CoinOPS emulators\Pipmick Official) maps its games to a GAME PAD and a few
keyboard keys; a keyboard-encoder panel (I-PAC) sends neither. The panel's keys (manifest\panel.json; sticks = MAME's
arrows / R F D G) are ADDED next to Pipmick's own mapping, which is kept:

  ZX Spectrum   MAME, a config folder per game (cfg\<Game>_ZXSpectrum\*.cfg): every KEYBOARD port Pipmick drives with
                JOYCODE_1 / JOYCODE_2 (d-pad, stick, buttons) also gets the panel key for that control. A panel key the
                game already uses for another port is skipped, so a game key never clashes.
  Commodore 64  RetroArch + VICE (retroarch.cfg, the per-game configs carry no keys): player 1 / 2 RetroPad = the panel's
                sticks and buttons 1-4, start = the player's START key.
  Amiga         tools/Set-WinUAEPanelMap.py (WinUAE .uae per game) - run separately, as before.

Each file is backed up once (<file>.am-bak); running again changes nothing.
  python tools/Set-PipmickPanelMap.py --manifest R:/ArcadeMaster/manifest --pack "<frontend>\emulators\Pipmick Official" [--dry-run]
"""
import argparse
import glob
import json
import os
import re
import shutil

STICK = {1: {"UP": "UP", "DOWN": "DOWN", "LEFT": "LEFT", "RIGHT": "RIGHT"},
         2: {"UP": "R", "DOWN": "F", "LEFT": "D", "RIGHT": "G"}}
RA_KEY = {"LCONTROL": "ctrl", "LALT": "alt", "LSHIFT": "shift", "SPACE": "space", "UP": "up", "DOWN": "down",
          "LEFT": "left", "RIGHT": "right", "ENTER": "enter", "ESC": "escape"}


def ra_name(k):
    k = k.upper()
    if k in RA_KEY:
        return RA_KEY[k]
    if re.fullmatch(r"\d", k):
        return "num" + k
    return k.lower()


def panel_keys(manifest):
    keys = {}
    for p in json.load(open(os.path.join(manifest, "panel.json"), encoding="utf-8-sig")).get("players", []):
        keys.update(p.get("keys", {}))
    return keys


def backup(path, dry):
    if not dry and not os.path.exists(path + ".am-bak"):
        shutil.copyfile(path, path + ".am-bak")


# ---------------------------------------------------------------- ZX Spectrum (MAME)
def zx_joy_map(keys):
    """JOYCODE token -> the panel's MAME KEYCODE for it"""
    m = {}
    for pl in (1, 2):
        s = STICK[pl]
        for d, axis in (("LEFT", "XAXIS_LEFT_SWITCH"), ("RIGHT", "XAXIS_RIGHT_SWITCH"), ("UP", "YAXIS_UP_SWITCH"), ("DOWN", "YAXIS_DOWN_SWITCH")):
            m["JOYCODE_%d_DPAD%s" % (pl, d)] = "KEYCODE_" + s[d]
            m["JOYCODE_%d_%s" % (pl, axis)] = "KEYCODE_" + s[d]
        for b in range(1, 9):
            k = keys.get("P%dB%d" % (pl, b))
            if k:
                m["JOYCODE_%d_BUTTON%d" % (pl, b)] = "KEYCODE_" + k.upper()
        for what, tok in (("START", "START"), ("COIN", "SELECT")):
            k = keys.get("P%d%s" % (pl, what))
            if k:
                m["JOYCODE_%d_%s" % (pl, tok)] = "KEYCODE_" + k.upper()
    return m


SEQ = re.compile(r'(<newseq type="standard">\s*)(.*?)(\s*</newseq>)', re.S)


def zx_file(path, jmap, dry):
    text = open(path, encoding="utf-8", errors="replace").read()
    used = set(re.findall(r"KEYCODE_\w+", text))          # keys the game already has somewhere: never added again
    added = []

    def fix(mm):
        toks = [t.strip() for t in mm.group(2).split(" OR ")]
        want = []
        for t in toks:
            kc = jmap.get(t)
            if kc and kc not in toks and kc not in used and kc not in want:
                want.append(kc)
        if not want:
            return mm.group(0)
        for kc in want:
            used.add(kc)
        added.extend(want)
        return mm.group(1) + " OR ".join(toks + want) + mm.group(3)

    new = SEQ.sub(fix, text)
    if new != text:
        backup(path, dry)
        if not dry:
            open(path, "w", encoding="utf-8", newline="").write(new)
    return added


# ---------------------------------------------------------------- Commodore 64 (RetroArch)
def c64_cfg(path, keys, dry):
    want = {}
    for pl in (1, 2):
        for d, k in STICK[pl].items():
            want["input_player%d_%s" % (pl, d.lower())] = ra_name(k)
        # VICE: RetroPad B = fire (Pipmick: b = z); A / Y / X = the next buttons
        for pad, b in (("b", 1), ("a", 2), ("y", 3), ("x", 4)):
            k = keys.get("P%dB%d" % (pl, b))
            if k:
                want["input_player%d_%s" % (pl, pad)] = ra_name(k)
        if keys.get("P%dSTART" % pl):
            want["input_player%d_start" % pl] = ra_name(keys["P%dSTART" % pl])
    text = open(path, encoding="utf-8", errors="replace").read()
    new, changed = text, []
    for k, v in want.items():
        line = '%s = "%s"' % (k, v)
        if re.search(r"(?m)^%s = .*$" % re.escape(k), new):
            if not re.search(r"(?m)^%s$" % re.escape(line), new):
                new = re.sub(r"(?m)^%s = .*$" % re.escape(k), line, new, count=1)
                changed.append(line)
        else:
            new += ("" if new.endswith("\n") else "\n") + line + "\n"
            changed.append(line)
    # a key the panel now uses must not stay on another RetroPad control of the same player (Pipmick: x / a / s / z)
    if new != text:
        backup(path, dry)
        if not dry:
            open(path, "w", encoding="utf-8", newline="").write(new)
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--pack", required=True, help="the Pipmick Official folder")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    keys = panel_keys(a.manifest)
    jmap = zx_joy_map(keys)
    zx = os.path.join(a.pack, "ZX Spectrum", "cfg")
    files, ports = 0, 0
    for f in sorted(glob.glob(os.path.join(zx, "*", "*.cfg"))):
        add = zx_file(f, jmap, a.dry_run)
        if add:
            files += 1; ports += len(add)
    print("ZX Spectrum: %d config file(s) got the panel's keys (%d controls)%s" % (files, ports, " - dry run" if a.dry_run else ""))
    ra = os.path.join(a.pack, "Commodore 64", "retroarch.cfg")
    if os.path.exists(ra):
        ch = c64_cfg(ra, keys, a.dry_run)
        print("Commodore 64: %d RetroArch key binding(s) set%s" % (len(ch), " - dry run" if a.dry_run else ""))
        for c in ch:
            print("    " + c)
    print("Amiga: tools/Set-WinUAEPanelMap.py --configs \"%s\"" % os.path.join(a.pack, "Commodore Amiga", "Configurations", "Host"))


if __name__ == "__main__":
    main()
