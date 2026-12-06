r"""Check the controls of every console list end to end, on the live install (James 2026-12-01: "validating all controls
dynamically across all the platforms"). Five checks per list, then one line per problem:

  launcher   the list runs a direct launcher (AM_DL_*) whose emulator exists
  cards      every game the list shows has a controls card (medium_artwork\am_controls\<item>.png)
  data       every game of a system with a tools\console-buttons\<system>.json table has an entry there, and every entry
             names only buttons that system's pad has (system_buttons.NATIVE)
  lights     led-colors-auto.json lights exactly the game's own buttons + START / COIN ("@<list>/<item>")
  emulators  each standalone emulator's keys match the table (Set-EmulatorPanelKeys.py --check; order ignored)

  python tools\Test-Controls.py --root <frontend root> --manifest <manifest> --emulators <emulators> [--report file]
Exit 0 = every check passed; 1 = problems (printed, and in --report).
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import system_buttons as SB  # noqa: E402

ALLOWED_CONF = {"high", "medium", "low"}


def read_conf(p):
    out = {}
    for line in open(p, encoding="latin-1"):
        m = re.match(r"\s*([\w.]+)\s*=\s*(.*?)\s*$", line)
        if m and not line.lstrip().startswith("#"):
            out[m.group(1)] = m.group(2)
    return out


def list_items(conf):
    """the games a list shows: list.path files with list.extensions - what RetroFE lists (it does not list folders)"""
    path = conf.get("list.path", "")
    exts = {"." + e.strip().lower() for e in conf.get("list.extensions", "").split(",") if e.strip()}
    if not path or not os.path.isdir(path):
        return None
    items = set()
    for e in os.scandir(path):
        stem, ext = os.path.splitext(e.name)
        if e.name.startswith((".", "_")):
            continue
        if ext.lower() in exts and e.is_file():
            items.add(stem)
    return items


def check_data(problems):
    """the tables themselves: known systems, allowed button names, short labels, a confidence"""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "console-buttons")
    n = 0
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.endswith(".json"):
            continue
        system = f[:-5]
        if system not in SB.NATIVE:
            problems.append(f"data       {f}: no such system in system_buttons.NATIVE")
            continue
        allowed = {v.upper() for k, v in SB.NATIVE[system].items() if k not in ("start", "select")}
        for item, v in json.load(open(os.path.join(d, f), encoding="utf-8")).items():
            if item.startswith("_"):
                continue
            n += 1
            b = v.get("buttons") if isinstance(v, dict) else None
            if not isinstance(b, dict):                 # {} is fine: a stick-only game (Katamari) lights no button
                problems.append(f"data       {system}/{item}: no buttons object")
                continue
            bad = [x for x in b if str(x).upper() not in allowed]
            if bad:
                problems.append(f"data       {system}/{item}: {', '.join(bad)} not on a {system} pad on the panel")
            long_ = [l for l in b.values() if len(str(l)) > 14]
            if long_:
                problems.append(f"data       {system}/{item}: label over 14 characters: {long_[0]}")
            if v.get("conf") not in ALLOWED_CONF:
                problems.append(f"data       {system}/{item}: conf must be high / medium / low")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="the frontend (RetroFE) root")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--emulators", required=True)
    ap.add_argument("--report")
    a = ap.parse_args()
    problems, lines = [], []

    n_entries = check_data(problems)
    auto = {}
    ap_ = os.path.join(a.manifest, "led-colors-auto.json")
    if os.path.exists(ap_):
        auto = {k.lower(): v for k, v in json.load(open(ap_, encoding="utf-8")).items()}

    cols = os.path.join(a.root, "collections")
    launchers = os.path.join(a.root, "launchers.windows")
    for c in sorted(os.listdir(cols)):
        sc = os.path.join(cols, c, "settings.conf")
        if not os.path.exists(sc):
            continue
        conf = read_conf(sc)
        m = re.match(r"(?i)AM_DL_(\S+)$", conf.get("launcher", ""))
        if not m:
            continue
        system = m.group(1).lower()
        if system not in SB.NATIVE:
            continue                                  # arcade boards / computers: their controls come from MAME data
        lc = os.path.join(launchers, f"AM_DL_{m.group(1)}.conf")
        exe = read_conf(lc).get("executable", "") if os.path.exists(lc) else ""
        if not exe or not os.path.exists(exe):
            problems.append(f"launcher   {c}: AM_DL_{m.group(1)} runs '{exe or '?'}', which is not there")
        items = list_items(conf)
        if items is None:
            problems.append(f"launcher   {c}: its games folder '{conf.get('list.path', '')}' is missing")
            continue
        cards = os.path.join(cols, c, "medium_artwork", "am_controls")
        have = {os.path.splitext(f)[0].lower() for f in os.listdir(cards)} if os.path.isdir(cards) else set()
        no_card = sorted(i for i in items if i.lower() not in have)
        has_table = system in SB._games()
        with_data = [i for i in items if SB.game_entry(system, i) is not None]
        no_data = sorted(set(items) - set(with_data)) if has_table else []
        bad_led = []
        for i in with_data:
            used = SB.game_buttons(system, i) or {}
            want = {SB.PAD[p] for p in list(used) + ["start", "select"] if p in SB.NATIVE[system] and p in SB.PAD}
            got = auto.get(f"@{c}/{i}".lower())
            # the player buttons only: EXIT / the menu button / HOME light too, in the card's green (system_buttons.admin_lights)
            got_b = {re.sub(r"^P\d", "", k) for k in got if re.match(r"^P\d", k)} if got else None
            if got_b != want:
                bad_led.append(i)
        lines.append(f"{c:42} {system:11} {len(items):5} games  cards {len(items) - len(no_card):5}  "
                     f"own buttons {len(with_data) if has_table else '-':>5}  lights {'ok' if not bad_led else len(bad_led)}")
        for i in no_card[:5]:
            problems.append(f"cards      {c}/{i}: no controls card")
        if len(no_card) > 5:
            problems.append(f"cards      {c}: {len(no_card) - 5} more games without a card")
        for i in no_data[:3]:
            problems.append(f"data       {c}/{i}: not in console-buttons/{system}.json (lights the whole pad)")
        if len(no_data) > 3:
            problems.append(f"data       {c}: {len(no_data) - 3} more games not in console-buttons/{system}.json")
        for i in bad_led[:3]:
            problems.append(f"lights     {c}/{i}: led-colors-auto.json does not light its own buttons "
                            f"(re-run New-LedColorsAuto.py)")
        if len(bad_led) > 3:
            problems.append(f"lights     {c}: {len(bad_led) - 3} more games with the wrong lights")

    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Set-EmulatorPanelKeys.py")
    r = subprocess.run([sys.executable, tool, "--manifest", a.manifest, "--emulators", a.emulators, "--check"],
                       capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith("DRIFT"):
            problems.append("emulators  " + line[6:] + " - keys differ from the table (Set-EmulatorPanelKeys.py fixes)")
    if r.returncode not in (0, 1):
        problems.append("emulators  Set-EmulatorPanelKeys.py --check failed: " + (r.stderr.strip().splitlines() or ["?"])[-1])

    out = [f"controls check: {len(lines)} console lists, {n_entries} games with their own buttons", ""] + lines + [""]
    out += [f"PROBLEMS ({len(problems)}):"] + ["  " + p for p in problems] if problems else ["every check passed"]
    text = "\n".join(out)
    print(text)
    if a.report:
        open(a.report, "w", encoding="utf-8").write(text + "\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
