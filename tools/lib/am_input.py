r"""Automatic control setup for a cabinet (tools/Set-CabinetInput.ps1): what is plugged in -> which family it is
(catalog/input-families.json) -> who plays with it -> <manifest>/panel.json -> every emulator's input config.

  snapshot   what tools/Set-CabinetInput.ps1 saw: the DirectInput scan text of tools/wheelmap/WheelMap.ps1 -Detect
             ("directinput"), the present USB / HID functions ("pnp": class, instance id, name), the Xbox pads AmPads made
             ("virtualPads"). Tests feed recorded snapshots (tools/tests/input-fixtures).
  devices    normalize(): one entry per joystick / keyboard / mouse / other HID function, with its USB id
  families   classify(): the catalog family of each device (an exact USB id beats an id prefix beats a name)
  plan       plan(): players 1-4 from keyboard encoders, else joystick encoders, else arcade sticks, else pads; the
             light guns, wheel, trackball, spinner and analog sticks beside them
  panel      build_panel(): the panel.json players[].keys every existing reader takes, plus (new, optional) per player
             "input" / "device" / "joy" / "xinput" / "sdl" for a player who is not on keyboard keys. Keys a person
             learned (LEDBlinky import, AmPanel's Panel Test) stay as they are.
  writers    WRITERS: each emulator's file from that panel (see the table in docs/06, "Automatic setup").

Nothing is written outside the root and manifest it is given; --dry-run writes nothing at all.
"""
from __future__ import annotations

import copy
import datetime as _dt
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
REPO = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from system_buttons import NATIVE, PAD  # noqa: E402  retropad -> panel button, the console tables

SLOTS = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "START", "COIN"]
PC_VENDORS = {"413C", "046D", "045E", "04F2", "0461", "17EF", "03F0", "05AC", "1532", "1B1C", "258A", "1C4F", "04CA",
              "0458", "093A", "04D9", "24AE", "3434", "320F", "1A2C", "0C45", "1EA7", "068E", "1D57", "248A"}
GUIDE = ("not recognised - open AmPanel, Tools > Panel Test (or run tools\\Watch-Inputs.ps1) and press each control "
         "once; it is then saved into panel.json by hand-capture")


# ---------------------------------------------------------------------------------------------------------- loading
def _json(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def load_catalog(repo=REPO):
    cat = _json(os.path.join(repo, "catalog", "input-families.json"))
    if not cat:
        raise SystemExit("catalog/input-families.json is missing or not valid JSON")
    return cat


def load_refs(repo=REPO):
    """the other device lists the catalog leans on: light guns, AmPads' pads, the SDL pad list"""
    guns = _json(os.path.join(repo, "tools", "light-guns.json"), {}) or {}
    pp = _json(os.path.join(repo, "tools", "pad-profiles.json"), {}) or {}
    pads = _json(os.path.join(repo, "tools", "pads", "pads.json"), {}) or {}
    return {
        "guns": guns,
        "padProfiles": {p["usb"].upper(): p for p in pp.get("pads", []) if p.get("usb")},
        "pads": {p["usb"].upper(): p for p in pads.get("pads", []) if p.get("usb")},
        "padFamilies": pads.get("families", {}),
    }


# ---------------------------------------------------------------------------------------------------------- devices
def usb_of(text):
    m = re.search(r"VID_([0-9A-Fa-f]{4})&PID_([0-9A-Fa-f]{4})", text or "")
    return ("%s:%s" % (m.group(1), m.group(2))).upper() if m else None


def parse_directinput(text):
    """WheelMap -Detect's text -> (joysticks, raw mouse paths in raw-input order, XInput pads connected)"""
    joys = []
    for b in re.finditer(r"(?ms)^\s+JOY(\d+)\s+(.+?)\r?\n(.*?)(?=^\s+JOY\d+\s|^RawInput|^XInput|\Z)", text or ""):
        body = b.group(3)
        joys.append({
            "kind": "joystick", "joy": int(b.group(1)), "name": b.group(2).strip(),
            "usb": usb_of(body), "type": (re.search(r"type=(\S+)", body) or [None, ""])[1],
            "roleGuess": (re.search(r"role-guess=(\S+)", body) or [None, ""])[1],
            "ffb": "FFB=True" in body,
            "axes": [(m.group(1), m.group(2)) for m in re.finditer(r"Axis\s+(\S*)\s+'([^']+)'", body)],
            "buttons": int((re.search(r"buttons=(\d+)", body) or [None, 0])[1]),
            "hats": int((re.search(r"hats=(\d+)", body) or [None, 0])[1]),
            "guid": (re.search(r"instance GUID\s+([0-9a-fA-F-]{36})", body) or [None, ""])[1].lower(),
        })
    mice = []
    sec = re.search(r"(?ms)^RawInput mice.*?\r?\n(.*?)(?=^XInput|\Z)", text or "")
    for line in (sec.group(1).splitlines() if sec else []):
        p = line.strip()
        if p.startswith("\\\\?\\"):
            mice.append(p)
    xi = re.search(r"XInput pads connected:\s*(\d+)", text or "")
    return joys, mice, int(xi.group(1)) if xi else 0


def normalize(snap):
    """a snapshot -> {"devices": [...], "xinput": n, "machine": ...}. Accepts the live snapshot (directinput text +
    pnp rows) and, for recorded cabinets, a cabinet.json-style 'devices' list (tools/Get-CabinetDevices.ps1)."""
    devs = []
    joys, mice, xinput = parse_directinput(snap.get("directinput", ""))
    for d in snap.get("cabinetDevices") or []:              # cabinet.json form (recorded cabinets)
        if not d.get("id") or d.get("type") == "Nintendo":
            continue
        joys.append({"kind": "joystick", "joy": d.get("joy", 0), "name": d.get("name", ""), "usb": usb_of(d.get("id")),
                     "type": d.get("type", ""), "roleGuess": d.get("role", ""), "ffb": bool(d.get("ffb")),
                     "axes": [tuple(a.split(":", 1)) if ":" in a else ("", a) for a in d.get("axes") or []], "buttons": d.get("buttons", 0),
                     "hats": d.get("hats", 0), "guid": (d.get("guid") or "").lower()})
    for m in snap.get("rawMice") or []:                     # "VID:PID" or a raw path
        mice.append(m if "\\" in m else "\\\\?\\HID#VID_%s&PID_%s#recorded" % tuple(m.split(":")))
    xinput = int(snap.get("xinput", xinput) or 0)
    # AmPads' own Xbox pads (ViGEm) are the same pads again: left out, like Get-CabinetDevices does
    virt = int(snap.get("virtualPads", 0) or 0)
    for i in range(len(joys) - 1, -1, -1):
        if virt and joys[i]["usb"] == "045E:028E":
            joys.pop(i)
            virt -= 1
    xinput = max(0, xinput - int(snap.get("virtualPads", 0) or 0))
    devs += joys
    for i, p in enumerate(mice):
        devs.append({"kind": "mouse", "usb": usb_of(p), "path": p, "rawIndex": i, "name": ""})
    # keyboards and other HID functions from the PnP list: one per USB device (its interfaces and collections are one)
    seen = set()
    names = {}
    for r in snap.get("pnp") or []:
        cls, iid, name = (r.get("class") or ""), (r.get("id") or ""), (r.get("name") or "")
        u = usb_of(iid)
        if not u:
            continue
        if iid.upper().startswith("USB\\") and "&MI_" not in iid.upper() and name:
            names.setdefault(u, name)                        # the USB device's own name (Windows' "bus reported" name is not here)
        kind = {"keyboard": "keyboard", "mouse": "mouse", "hidclass": "hid", "xnacomposite": "xinput",
                "xboxcomposite": "xinput"}.get(cls.lower())
        if not kind or (kind, u) in seen:
            continue
        if kind == "mouse" and any(d["kind"] == "mouse" and d["usb"] == u for d in devs):
            continue                                          # the raw-input list already has it, in order
        seen.add((kind, u))
        devs.append({"kind": kind, "usb": u, "name": name, "pnp": iid, "status": r.get("status", "OK")})
    # one physical device, many Windows functions: a pad is its DirectInput joystick (its XInput / HID functions are the
    # same pad), a keyboard panel's HID collections are the panel
    by_usb = {}
    for d in devs:
        if d["kind"] in ("joystick", "keyboard", "mouse"):
            by_usb.setdefault(d.get("usb"), []).append(d)
    kept = []
    for d in devs:
        if d["kind"] in ("xinput", "hid") and d.get("usb") in by_usb:
            if d["kind"] == "xinput":
                for j in by_usb[d["usb"]]:
                    j["xinputFunction"] = True
            continue
        kept.append(d)
    devs = kept
    for d in devs:
        if d.get("usb") in names and (not d.get("name") or re.match(r"(?i)hid[- ]compliant|usb input device|hid keyboard|hid-compliant mouse", d["name"])):
            d["usbName"] = names[d["usb"]]
    # how many separate boards share one id (two I-PAC 2s): distinct USB\VID&PID\<instance> rows
    boards = {}
    for r in snap.get("pnp") or []:
        iid = (r.get("id") or "").upper()
        u = usb_of(iid)
        if u and iid.startswith("USB\\") and "&MI_" not in iid:
            boards[u] = boards.get(u, 0) + 1
    for d in devs:
        d["boards"] = max(1, boards.get(d.get("usb"), 1))
    return {"devices": devs, "xinput": xinput, "machine": snap.get("machine", ""),
            "hints": snap.get("hints") or {}}


# ---------------------------------------------------------------------------------------------------------- families
def _gun_kind(usb, name, refs):
    spec = refs.get("guns") or {}
    if usb and usb in {x.upper() for x in spec.get("not", [])}:
        return None
    for g in spec.get("guns", []):
        if usb and usb.startswith(g["usb"].upper()):
            return g
    for g in spec.get("names", []):
        if name and re.search(g["match"], name):
            return {"kind": g["kind"]}
    return None


def match_family(dev, catalog, refs):
    """(family, how) for one device, or (None, None). An exact USB id wins over an id prefix, which wins over a name;
    a family only matches the device kinds it lists."""
    usb, name = dev.get("usb"), " ".join(x for x in (dev.get("name"), dev.get("usbName")) if x)
    best = None
    for fam in catalog["families"]:
        if dev["kind"] not in fam.get("kinds", []):
            continue
        m = fam.get("match", {})
        score = 0
        if usb and usb in [u.upper() for u in m.get("usb", [])]:
            score = 100
        elif usb and any(usb.startswith(p.upper()) for p in m.get("usbPrefix", [])):
            score = 60
        elif m.get("guns"):
            g = _gun_kind(usb, name, refs)
            if g and re.search(m["guns"], g["kind"], re.I):
                score = 90 if g.get("usb") else 40
        elif m.get("padProfiles") and usb in refs["padProfiles"]:
            score = 80
        elif m.get("padCatalog") and usb in refs["pads"]:
            score = 30
        if not score and name and any(re.search(rx, name) for rx in m.get("names", [])):
            score = 50
        if score and (best is None or score > best[1]):
            best = (fam, score)
    if not best:
        return None, None
    return best[0], {100: "usb id", 90: "usb id (light-guns.json)", 80: "usb id (pad-profiles.json)", 60: "usb id prefix",
                     50: "name", 40: "name (light-guns.json)", 30: "usb id (pads.json)"}[best[1]]


def classify(norm, catalog, refs):
    fams = {f["id"]: f for f in catalog["families"]}
    devs = norm["devices"]
    for d in devs:
        fam, how = match_family(d, catalog, refs)
        d["family"], d["matchedBy"] = (fam["id"], how) if fam else (None, None)
    has_kb_encoder = any(d["family"] and fams[d["family"]]["role"] == "keyboard-encoder" for d in devs)
    hints = norm.get("hints") or {}
    for d in devs:
        f = fams.get(d["family"]) if d["family"] else None
        # one USB id, two things (0079:0006 is a Zero Delay encoder AND the cheap N64 pad): <manifest>/input-hints.json
        # decides ({"0079:0006": "pad"} or "joystick-encoder"); without one, a keyboard panel beside it makes it a pad,
        # and on a cabinet with no keyboard panel it is the panel's encoder (arcade first)
        if f and f.get("ambiguousWith") == "pad":
            h = hints.get(d.get("usb"))
            if h == "pad" or (h is None and has_kb_encoder):
                d["family"] = "ampads-pad" if d.get("usb") in refs["padProfiles"] else "pad"
                d["matchedBy"] += "; a pad here (%s)" % ("input-hints.json" if h else "a keyboard panel carries the players")
        # a joystick that is a gun (AimTrak's "ATRAK Device") is the gun, not a player's stick
        if d["kind"] == "joystick" and not d["family"]:
            g = _gun_kind(d.get("usb"), d.get("name"), refs)
            if g:
                d["family"], d["matchedBy"] = "aimtrak" if "AimTrak" in g["kind"] else "gun4ir", "light-guns.json"
        f = fams.get(d["family"]) if d["family"] else None
        d["role"] = f["role"] if f else _fallback_role(d)
        if d["role"] == "gun":
            d["gunPlayer"] = (_gun_kind(d.get("usb"), d.get("name"), refs) or {}).get("player")
        if d["role"] == "pad" and d["family"] == "pad":
            pf = refs["pads"].get(d.get("usb"), {})
            d["padFamily"] = pf.get("family")
            d["model"] = pf.get("model")
        # a Logitech G29 / other wheel already named by WheelMap's role guess
        if not f and d.get("roleGuess") in ("wheel", "handbrake", "pedals"):
            d["role"] = d["roleGuess"]
    return devs


def _fallback_role(d):
    u = d.get("usb") or ""
    if d["kind"] in ("keyboard", "mouse") and (not u or u[:4] in PC_VENDORS):
        return "pc-" + d["kind"]
    if d["kind"] == "joystick":
        if d.get("type") == "Driving":
            return "wheel"
        if d.get("roleGuess") in ("wheel", "handbrake", "pedals", "stick", "throttle"):
            return {"stick": "flight-stick"}.get(d["roleGuess"], d["roleGuess"])
        if d.get("type") == "Flight":
            return "flight-stick"
        return "unknown"
    if d["kind"] == "keyboard":
        return "unknown-keyboard"
    if d["kind"] == "mouse":
        return "unknown-mouse"
    return "other"


# ---------------------------------------------------------------------------------------------------------- plan
def _layout(catalog, fam):
    return catalog["layouts"].get(fam.get("layout") or "", {}) if fam else {}


def plan(devs, catalog, norm):
    """who plays with what: [player], plus the extra devices and the messages"""
    fams = {f["id"]: f for f in catalog["families"]}
    players, notes, unknown = [], [], []
    kb = [d for d in devs if d["role"] == "keyboard-encoder" and d["kind"] == "keyboard"]
    joyenc = sorted([d for d in devs if d["role"] == "joystick-encoder" and d["kind"] == "joystick"], key=lambda d: d.get("joy", 0))
    sticks = sorted([d for d in devs if d["role"] == "arcade-stick" and d["kind"] in ("joystick", "xinput")], key=lambda d: d.get("joy", 0))
    pads = sorted([d for d in devs if d["role"] == "pad" and d["kind"] in ("joystick", "xinput")], key=lambda d: (d["kind"] != "xinput", d.get("joy", 0)))
    # XInput pads WheelMap counts but DirectInput also lists ("Controller (XBOX 360 For Windows)"): the joystick entry is the pad
    xi_slot = 0
    for d in sorted(pads + sticks, key=lambda d: d.get("joy", 0)):        # XInput slots in the order Windows lists them
        if fams.get(d["family"], {}).get("api") == "xinput":
            d["xinputIndex"] = xi_slot
            xi_slot += 1

    def add(dev, fam, pnum_in_dev, layout_players, kind):
        lp = layout_players.get(str(pnum_in_dev)) or {}
        players.append({"n": len(players) + 1, "dev": dev, "family": fam, "slot": pnum_in_dev, "layout": lp, "input": kind,
                        "confirmed": bool(lp.get("confirmed", _layout(catalog, fam).get("confirmed", False)))})

    if kb:
        # boards in USB-id order (a second I-PAC board carries players 3-4)
        for d in sorted(kb, key=lambda d: d["usb"] or ""):
            fam = fams[d["family"]]
            lay = _layout(catalog, fam).get("players", {})
            for _ in range(d.get("boards", 1)):
                for i in range(1, fam.get("players", 2) + 1):
                    if len(players) >= 4:
                        break
                    n = len(players) + 1
                    add(d, fam, n, lay, "keyboard")      # keys of player n (the layout is per panel player)
        if joyenc or sticks:
            notes.append("joystick encoders / sticks beside the keyboard panel are extra controls, not players: " +
                         ", ".join("%s (%s)" % (d["name"] or d["usb"], d["usb"]) for d in joyenc + sticks))
    else:
        for d in joyenc + sticks:
            fam = fams[d["family"]]
            lay = _layout(catalog, fam).get("players", {})
            for i in range(1, fam.get("players", 1) + 1):
                if len(players) < 4:
                    add(d, fam, i, lay, "xinput" if fam.get("api") == "xinput" else "joystick")
        if not players:
            for d in pads[:4]:
                fam = fams[d["family"]]
                add(d, fam, 1, _layout(catalog, fam).get("players", {}), "xinput" if fam.get("api") == "xinput" or fam.get("padPath") in ("ampads", "dshidmini") else "sdl")
            if pads:
                notes.append("no control panel: the pads are players 1-%d" % min(4, len(pads)))
    native = [d for d in pads if fams.get(d["family"], {}).get("padPath") == "native-sdl"]
    if native:
        # PlayStation / Switch / 8BitDo D-input pads: read natively (SDL) by the emulators, no HidHide, no virtual pad
        notes.append("pads read natively by the emulators (SDL: RetroArch, Dolphin, DuckStation, PCSX2, Ryujinx / Eden, "
                     "Cemu, xemu, Flycast): %s. XInput-only programs (TeknoParrot, many PC games) do not see them - "
                     "for those, add the pad to tools/pad-profiles.json so AmPads gives it an Xbox pad"
                     % ", ".join("%s (%s)" % (d.get("name") or d["family"], d.get("usb")) for d in native))
    for d in devs:
        if d["role"] in ("unknown", "unknown-keyboard", "unknown-mouse"):
            unknown.append("%s %s (%s): %s" % (d["kind"], d.get("name") or d.get("usbName") or "", d.get("usb") or "no usb id", GUIDE))
    for p in players:
        if not p["confirmed"]:
            notes.append("P%d: %s's default layout has not been pressed on a cabinet yet - check it with the Panel Test" % (p["n"], p["family"]["label"]))
    return players, notes, unknown


# ---------------------------------------------------------------------------------------------------------- panel.json
def _player_entry(p, hint_player):
    n, lay = p["n"], p["layout"]
    e = {"position": "P%d" % n}
    keys = {}
    if p["input"] == "keyboard":
        keys = {"P%d%s" % (n, k): v for k, v in (lay.get("keys") or {}).items()}
        btn = max([int(k[1:]) for k in (lay.get("keys") or {}) if re.match(r"^B\d+$", k)] or [0])
    else:
        src = lay.get("joy") or lay.get("xinput") or lay.get("sdl") or {}
        btn = max([int(k[1:]) for k in src if re.match(r"^B\d+$", k)] or [0])
    if hint_player:
        btn = int(hint_player.get("buttons", btn) or btn)
        keys = {k: v for k, v in keys.items() if not re.match(r"^P\d+B(\d+)$", k) or int(re.match(r"^P\d+B(\d+)$", k).group(1)) <= btn}
    e.update({"buttons": btn, "rows": 2 if btn > 3 else 1, "cols": (btn + 1) // 2 if btn > 3 else btn, "start": True, "coin": True})
    for k in ("buttons", "rows", "cols", "start", "coin"):
        if hint_player and k in hint_player:
            e[k] = hint_player[k]
    e["keys"] = keys
    if p["input"] == "keyboard" and lay.get("stick"):
        e["stick"] = dict(lay["stick"])
    d = p["dev"]
    e["input"] = p["input"]
    e["device"] = {k: v for k, v in (("family", p["family"]["id"]), ("label", p["family"]["label"]), ("usb", d.get("usb")),
                                     ("name", d.get("name") or d.get("usbName")), ("guid", d.get("guid")), ("joy", d.get("joy")),
                                     ("xinput", d.get("xinputIndex")), ("slot", p["slot"] if p["input"] != "keyboard" else None),
                                     ("shared", True if p["family"].get("players", 1) > 1 and p["input"] != "keyboard" else None))
                   if v not in (None, "", 0) or k == "xinput" and v == 0}
    for fld in ("joy", "xinput", "sdl"):
        if lay.get(fld):
            e[fld] = {("P%d%s" % (n, k)): v for k, v in lay[fld].items()}
            e[fld]["STICK"] = lay.get("stick")
    e["layoutConfirmed"] = p["confirmed"]
    return e


def build_panel(players, devs, catalog, existing=None, hint=None, machine=""):
    """the new panel.json: existing (learned / hand-made) entries win key by key; hint = the cabinet's hand-made file
    (tools/panels/<machine>.json: how many buttons each player has, the named extras)"""
    out = copy.deepcopy(existing) if existing else {}
    hint = hint or {}
    hint_players = {p.get("position"): p for p in hint.get("players") or []}
    old = {p.get("position"): p for p in (out.get("players") or [])}
    new_players = []
    for p in players:
        e = _player_entry(p, hint_players.get("P%d" % p["n"]))
        o = old.pop(e["position"], None)
        if o:
            merged = copy.deepcopy(o)
            ok = merged.get("keys") or {}
            # learned keys stay; our defaults fill only what is missing - and only up to the buttons this player really
            # has: the 2P's Panel Test found 6 a side, and the encoder's defaults for buttons 7 / 8 (C, J) are its extra
            # control and the Tron stick's second button there (2026-12-06)
            nb = int(o.get("buttons") or 0)
            dk = {k: v for k, v in e["keys"].items()
                  if not (nb and re.match(r"^P\d+B(\d+)$", k) and int(re.match(r"^P\d+B(\d+)$", k).group(1)) > nb)}
            merged["keys"] = dict(dk, **ok) if e["input"] == "keyboard" else ok
            for k, v in e.items():
                if k not in merged or k in ("device", "input", "joy", "xinput", "sdl", "layoutConfirmed"):
                    merged[k] = v
            if e["input"] == "keyboard" and o.get("stick"):
                merged["stick"] = o["stick"]
            e = merged
        new_players.append(e)
    for pos, o in old.items():                                 # a hand-made player we did not detect: kept
        new_players.append(o)
    if new_players:
        out["players"] = sorted(new_players, key=lambda p: int(re.sub(r"\D", "", p.get("position", "P9")) or 9))
    # the extras
    fams = {f["id"]: f for f in catalog["families"]}
    analog = [d for d in devs if d["role"] == "analog-stick" and d["kind"] == "joystick"]
    if analog:
        fs = out.get("flightStick") or copy.deepcopy(hint.get("flightStick")) or {"name": "Analog stick", "buttons": 0}
        fs.setdefault("count", len(analog))
        fs["devices"] = [{"usb": d["usb"], "name": d["name"], "guid": d.get("guid"), "joy": d.get("joy")} for d in analog]
        out["flightStick"] = fs
    mice = _mouse_roles(devs, fams, hint, out)
    for role in ("trackball", "spinner"):
        if mice.get(role):
            m = mice[role]
            t = out.get(role) or copy.deepcopy(hint.get(role)) or {"name": role.capitalize(), "buttons": 0}
            t["usb"], t["raw"], t["rawIndex"], t["detected"] = m["usb"], m["path"], m["rawIndex"], m["why"]
            out[role] = t
    guns = _guns(devs, fams)
    if guns:
        out["guns"] = guns
    wheel = _wheel(devs, fams, catalog)
    if wheel:
        out["wheel"] = wheel
    pads = [d for d in devs if d["role"] == "pad" and d["kind"] in ("joystick", "xinput")]
    if pads:
        out["pads"] = [{"usb": d.get("usb"), "name": d.get("name"), "family": d["family"], "padFamily": d.get("padFamily"),
                        "path": fams[d["family"]].get("padPath"), "joy": d.get("joy"), "xinput": d.get("xinputIndex")} for d in pads]
    for k in ("twinStick", "tronStick", "pinball"):
        if k not in out and k in hint:
            out[k] = copy.deepcopy(hint[k])
    out["inputSetup"] = {"tool": "tools/Set-CabinetInput.ps1", "at": _dt.datetime.now().isoformat(timespec="seconds"),
                         "machine": machine, "catalog": "catalog/input-families.json"}
    return out


def _mouse_roles(devs, fams, hint, existing):
    """trackball / spinner: a device named as one, else the mouse channels of a keyboard panel (I-PAC Ultimate's two
    boards: the first carries the trackball, the second the spinner, when the cabinet has both - a guess the Panel
    Test confirms)"""
    out = {}
    mice = sorted([d for d in devs if d["kind"] == "mouse"], key=lambda d: d.get("rawIndex", 0))
    for d in mice:
        if d["role"] in ("trackball", "spinner") and d["role"] not in out:
            out[d["role"]] = dict(d, why="its own device (%s)" % d["matchedBy"])
    channels = sorted([d for d in mice if d["role"] == "keyboard-encoder" and fams[d["family"]].get("mouseRole")], key=lambda d: d["usb"])
    want = [r for r in ("trackball", "spinner") if r not in out]       # a second channel: the spinner
    for d, r in zip(channels, want):
        out[r] = dict(d, why="the mouse channel of %s (%s) - which channel is which is a guess" % (fams[d["family"]]["label"], d["usb"]))
    return out


def _guns(devs, fams):
    guns = sorted([d for d in devs if d["role"] == "gun" and d["kind"] == "mouse"], key=lambda d: d.get("rawIndex", 0))
    out = []
    for d in guns:
        u = d.get("usb") or ""
        player = d.get("gunPlayer")                           # the gun's own P1 / P2 id (light-guns.json)
        if not player and u.startswith("D209:16"):
            player = int(u[-1], 16) or None                   # AimTrak id 1-8
        out.append({"family": d["family"], "label": fams[d["family"]]["label"], "usb": u, "raw": d.get("path"),
                    "rawIndex": d.get("rawIndex"), "player": player})
    taken = {g["player"] for g in out if g["player"]}
    free = (p for p in range(1, 9) if p not in taken)
    for g in out:
        if not g["player"]:
            g["player"] = next(free)
    return sorted(out, key=lambda g: g["player"])


def _wheel(devs, fams, catalog):
    w = next((d for d in devs if d["role"] == "wheel" and d["kind"] == "joystick"), None)
    if not w:
        return None
    fam = fams.get(w["family"]) if w.get("family") else None
    lay = (_layout(catalog, fam).get("wheel") or {}) if fam else {}
    axes = {}
    if lay and not lay.get("byName"):
        axes = {k: lay[k] for k in ("steering", "gas", "brake", "clutch") if k in lay}
    else:
        for slot, nm in w.get("axes") or []:
            low = nm.lower()
            for role, rx in (("steering", r"wheel|steer"), ("gas", r"accel|gas|throttle"), ("brake", r"brake"), ("clutch", r"clutch")):
                if re.search(rx, low) and role not in axes:
                    axes[role] = slot or nm
        axes.setdefault("steering", "X")
    others = [{"role": d["role"], "usb": d.get("usb"), "name": d.get("name"), "guid": d.get("guid"), "joy": d.get("joy")}
              for d in devs if d["role"] in ("handbrake", "pedals", "shifter") and d["kind"] == "joystick"]
    return {"family": w.get("family"), "usb": w.get("usb"), "name": w.get("name"), "guid": w.get("guid"), "joy": w.get("joy"),
            "ffb": w.get("ffb"), "axes": axes, "buttons": {k: lay[k] for k in ("shiftUp", "shiftDown", "start", "coin") if k in lay},
            "extras": others,
            "next": "the per-game wheel files come from tools/wheelmap/WheelMap.ps1 (-Seed or -Capture, then -Generate / -Apply)"}


# ---------------------------------------------------------------------------------------------------------- writing
class Out:
    """every file a run would write: dry run lists them, a real run backs each one up once (<file>.am-bak) and writes
    only what changed"""

    def __init__(self, root, dry):
        self.root, self.dry, self.done, self.notes = root, dry, [], []

    def write(self, path, data, who):
        b = data.encode("utf-8") if isinstance(data, str) else data
        if os.path.exists(path):
            with open(path, "rb") as f:
                # the same lines with Windows line ends (New-DirectLaunchers writes retroarch-am.cfg in text mode) are
                # not a change
                cur = f.read()
                if cur == b or cur.replace(b"\r\n", b"\n") == b.replace(b"\r\n", b"\n"):
                    self.done.append((who, path, "unchanged"))
                    return
        if self.dry:
            self.done.append((who, path, "would write"))
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path) and not os.path.exists(path + ".am-bak"):
            shutil.copy2(path, path + ".am-bak")
        with open(path, "wb") as f:
            f.write(b)
        self.done.append((who, path, "written"))

    def note(self, who, text):
        self.notes.append("%s: %s" % (who, text))


def _read(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def _emu(root, *names):
    """the first existing <root>/emulators/<name> (case as on disk), or None"""
    base = os.path.join(root, "emulators")
    try:
        have = {n.lower(): n for n in os.listdir(base)}
    except OSError:
        return None
    for n in names:
        if n.lower() in have:
            return os.path.join(base, have[n.lower()])
    return None


def _players(panel, kind=None):
    for p in panel.get("players") or []:
        n = int(re.sub(r"\D", "", p.get("position", "P1")) or 1)
        if kind is None or p.get("input", "keyboard") == kind:
            yield n, p


def _joy_of(p):
    """{slot: 1-based button} for a joystick player: our 'joy' map, or the Panel Test's JOYn_BUTTONk keys"""
    n = int(re.sub(r"\D", "", p.get("position", "P1")) or 1)
    out = {}
    for k, v in (p.get("joy") or {}).items():
        m = re.match(r"^P\d+(B\d+|START|COIN)$", k)
        if m and isinstance(v, int):
            out[m.group(1)] = v
    for k, v in (p.get("keys") or {}).items():
        m = re.match(r"^JOY\d+_BUTTON(\d+)$", str(v))
        mk = re.match(r"^P%d(B\d+|START|COIN)$" % n, k)
        if m and mk:
            out.setdefault(mk.group(1), int(m.group(1)))
    return out


# ---- RetroArch: the panel keys and joystick players go into <manifest>/emulators/retroarch-am.cfg (New-DirectLaunchers'
# retroarch_cfg, appended to every RetroArch start); a one-player joystick encoder also gets an autoconfig file, so it
# keeps its layout whatever port RetroArch gives it
def _new_direct_launchers():
    spec = importlib.util.spec_from_file_location("am_ndl", os.path.join(TOOLS, "New-DirectLaunchers.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def w_retroarch(ctx, out):
    ndl = _new_direct_launchers()
    tmp = tempfile.mkdtemp(prefix="am-ra-")
    try:
        os.makedirs(os.path.join(tmp, "emulators"), exist_ok=True)
        p = ndl.retroarch_cfg(tmp, ctx["panel"], None)
        text = open(p, encoding="utf-8").read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # the file is made in a temporary folder, where New-DirectLaunchers finds no bios folder beside it: the real one's
    # line goes back in (without it a run dropped RetroArch's BIOS folder - PlayStation, Sega CD, Lynx ...; 2P 2026-12-06)
    bios = os.path.join(os.path.dirname(os.path.normpath(ctx["manifest"])), "bios")
    if os.path.isdir(bios) and "system_directory" not in text:
        text = re.sub(r'(?m)^(input_exit_emulator = .*\n)', lambda m: m.group(1) + 'system_directory = "%s"\n' % bios, text, count=1)
    out.write(os.path.join(ctx["manifest"], "emulators", "retroarch-am.cfg"), text, "RetroArch")
    ra = _emu(ctx["root"], "retroarch")
    for n, p in _players(ctx["panel"], "joystick"):
        dev = p.get("device") or {}
        joy = _joy_of(p)
        if not joy or not dev.get("usb") or dev.get("shared"):
            continue
        vid, pid = (int(x, 16) for x in dev["usb"].split(":"))
        lines = ['# ArcadeMaster (tools/Set-CabinetInput.ps1): %s - %s' % (dev.get("label", ""), "do not edit"),
                 'input_device = "%s"' % dev.get("name", ""), 'input_vendor_id = "%d"' % vid, 'input_product_id = "%d"' % pid]
        for pad, slot in PAD.items():
            if slot in joy:
                lines.append('input_%s_btn = "%d"' % (pad, joy[slot] - 1))
        lines += _ra_stick("input_", (p.get("joy") or {}).get("STICK"))
        if not ra:
            out.note("RetroArch", "no emulators\\retroarch here - autoconfig for %s not written" % dev.get("name"))
            continue
        for drv in ("dinput", "xinput"):
            body = "\n".join(['input_driver = "%s"' % drv] + lines) + "\n"
            out.write(os.path.join(ra, "autoconfig", drv, "AM %s %s.cfg" % (dev.get("family"), dev["usb"].replace(":", "-"))), body, "RetroArch")


def _ra_stick(prefix, kind):
    if kind in ("axes", "axes2"):
        a = 0 if kind == "axes" else 2
        return ['%sup_axis = "-%d"' % (prefix, a + 1), '%sdown_axis = "+%d"' % (prefix, a + 1),
                '%sleft_axis = "-%d"' % (prefix, a), '%sright_axis = "+%d"' % (prefix, a)]
    if kind in ("hat", "dpad"):
        return ['%s%s_btn = "h0%s"' % (prefix, d, d) for d in ("up", "down", "left", "right")]
    return []


# ---- the standalone emulators that already read panel.json's keys (PCSX2, xemu, Xenia, Dolphin, PPSSPP, Citra, Yuzu /
# Eden, Flycast, Mesen, DuckStation, Model 2, Supermodel): tools/Set-EmulatorPanelKeys.py, unchanged
def w_panel_keys(ctx, out):
    if not any(True for _ in _players(ctx["panel"], "keyboard")):
        out.note("panel keys", "no keyboard players - Set-EmulatorPanelKeys.py not run")
        return
    emus = os.path.join(ctx["root"], "emulators")
    if not os.path.isdir(emus):
        out.note("panel keys", "no %s - nothing to set" % emus)
        return
    args = [sys.executable, os.path.join(TOOLS, "Set-EmulatorPanelKeys.py"), "--manifest", ctx["panel_dir"], "--emulators", emus]
    if out.dry:
        args.append("--dry-run")
    r = subprocess.run(args, capture_output=True, text=True, timeout=600)
    for line in (r.stdout or "").splitlines():
        line = line.strip()
        if line.startswith("would write "):
            out.done.append(("panel keys", line[len("would write "):], "would write"))
        elif line and os.path.isabs(line):
            out.done.append(("panel keys", line, "written"))
        elif line:
            out.note("panel keys", line)
    if r.returncode:
        out.note("panel keys", "Set-EmulatorPanelKeys.py failed: " + (r.stderr or "").strip()[-400:])


# ---- MAME: a ctrlr file (ctrlr\arcademaster.cfg unless mame.ini names another) with each joystick player's buttons on
# its own device (mapdevice pins JOYCODE_n to the device, whatever order Windows lists it in), the trackball and spinner
# on their own mice (MOUSECODE_n, multimouse on). Keyboard players keep MAME's own default keys.
MAME_STICK = {"axes": {"UP": "YAXIS_UP_SWITCH", "DOWN": "YAXIS_DOWN_SWITCH", "LEFT": "XAXIS_LEFT_SWITCH", "RIGHT": "XAXIS_RIGHT_SWITCH"},
              "axes2": {"UP": "RZAXIS_NEG_SWITCH", "DOWN": "RZAXIS_POS_SWITCH", "LEFT": "ZAXIS_NEG_SWITCH", "RIGHT": "ZAXIS_POS_SWITCH"},
              "hat": {"UP": "HAT1UP", "DOWN": "HAT1DOWN", "LEFT": "HAT1LEFT", "RIGHT": "HAT1RIGHT"}}
MAME_SLOT = {"START": "START%d", "COIN": "COIN%d"}


def mame_device_id(dev):
    """MAME's DirectInput device id: '<name> product_<pid><vid>-0000-0000-0000-504944564944 instance_<guid>' (the form
    MAME prints with -v and DESKTOP-ARCADE's working ctrlr file uses)"""
    vid, pid = dev["usb"].lower().split(":")
    return "%s product_%s%s-0000-0000-0000-504944564944 instance_%s" % (dev.get("name", ""), pid, vid, dev.get("guid", ""))


def w_mame(ctx, out):
    mame = _emu(ctx["root"], "mame")
    if not mame:
        out.note("MAME", "no emulators\\mame - skipped")
        return
    panel = ctx["panel"]
    joyp = [(n, p) for n, p in _players(panel, "joystick") if (p.get("device") or {}).get("guid")]
    mice = [(r, panel[r]) for r in ("trackball", "spinner") if isinstance(panel.get(r), dict) and panel[r].get("raw")]
    if not joyp and not mice:
        out.note("MAME", "keyboard panel and no separate trackball / spinner - MAME's own defaults stay")
        return
    ini = os.path.join(mame, "mame.ini")
    t = _read(ini)
    cname = "arcademaster"
    cpath = "ctrlr"
    if t:
        m = re.search(r"(?m)^ctrlr\s+(\S+)\s*$", t)
        if m and m.group(1).lower() not in ("none", '""'):
            cname = m.group(1)
        m = re.search(r"(?m)^ctrlrpath\s+(.+?)\s*$", t)
        if m:
            cpath = m.group(1).split(";")[0].strip('"')
    cfg = os.path.join(mame, cpath, cname + ".cfg")
    old = _read(cfg)
    try:
        root = ET.fromstring(old) if old else None
    except ET.ParseError:
        out.note("MAME", "%s is not valid XML - left alone" % cfg)
        return
    if root is None:
        root = ET.Element("mameconfig", version="10")
    sysel = root.find("system[@name='default']")
    if sysel is None:
        sysel = ET.SubElement(root, "system", name="default")
    inp = sysel.find("input")
    if inp is None:
        inp = ET.SubElement(sysel, "input")
    owned_ports = set()
    devmap = {}
    for i, (n, p) in enumerate(joyp):
        dev = p["device"]
        key = dev["guid"]
        devmap.setdefault(key, (len(devmap) + 1, dev))
    for n, p in joyp:
        code, dev = devmap[p["device"]["guid"]]
        joy = _joy_of(p)
        for slot, b in joy.items():
            port = ("P%d_BUTTON%s" % (n, slot[1:])) if slot.startswith("B") else MAME_SLOT[slot] % n
            owned_ports.add((port, "JOYCODE_%d_BUTTON%d" % (code, b)))
        for d, tok in MAME_STICK.get((p.get("joy") or {}).get("STICK") or "axes", MAME_STICK["axes"]).items():
            owned_ports.add(("P%d_JOYSTICK_%s" % (n, d), "JOYCODE_%d_%s" % (code, tok)))
    mouse_codes = []
    for i, (r, m) in enumerate(mice, 1):
        mouse_codes.append((i, m))
        if r == "trackball":
            owned_ports.add(("P1_TRACKBALL_X", "MOUSECODE_%d_XAXIS" % i))
            owned_ports.add(("P1_TRACKBALL_Y", "MOUSECODE_%d_YAXIS" % i))
        else:
            owned_ports.add(("P1_DIAL", "MOUSECODE_%d_XAXIS" % i))
    # ours replaced, everything else kept (Set-GunControls' GUNCODE pins, per-port extras someone added)
    for md in list(inp.findall("mapdevice")):
        if re.match(r"^(JOYCODE|MOUSECODE)_\d+$", md.get("controller", "")):
            inp.remove(md)
    names = {p for p, _ in owned_ports}
    for pe in list(inp.findall("port")):
        if pe.get("type") in names:
            inp.remove(pe)
    pos = 0
    for code, dev in sorted(devmap.values(), key=lambda x: x[0]):
        el = ET.Element("mapdevice", device=mame_device_id(dev), controller="JOYCODE_%d" % code)
        inp.insert(pos, el)
        pos += 1
    for i, m in mouse_codes:
        inp.insert(pos, ET.Element("mapdevice", device=m["raw"], controller="MOUSECODE_%d" % i))
        pos += 1
    for port, seq in sorted(owned_ports):
        pe = ET.SubElement(inp, "port", type=port)
        ns = ET.SubElement(pe, "newseq", type="standard")
        ns.text = seq
    ET.indent(root, space="    ")
    text = '<?xml version="1.0"?>\n<!-- ArcadeMaster: tools/Set-CabinetInput.ps1 (joystick panel players, trackball, spinner) -->\n' + ET.tostring(root, encoding="unicode") + "\n"
    out.write(cfg, text, "MAME")
    if t is not None:
        new = t
        for k, v in (("ctrlr", cname), ("multimouse", "1" if len(mice) > 1 or panel.get("guns") else None)):
            if v is None:
                continue
            rx = re.compile(r"(?m)^%s[ \t]+.*$" % k)
            line = "%-26s%s" % (k, v)
            new = rx.sub(line, new) if rx.search(new) else new.rstrip("\n") + "\n" + line + "\n"
        out.write(ini, new, "MAME")
    else:
        out.note("MAME", "no mame.ini - start MAME with -ctrlr %s" % cname)


# ---- Switch: pluggable. "ryujinx" writes Ryujinx's Config.json input_config; the Yuzu family (yuzu, suyu, sudachi,
# citron, eden) already gets the panel from Set-EmulatorPanelKeys.py (w_panel_keys). The emulator agent picks the
# emulator; both are written when both are installed.
RYU_KEY = {"LCONTROL": "ControlLeft", "RCONTROL": "ControlRight", "LALT": "AltLeft", "RALT": "AltRight", "LSHIFT": "ShiftLeft",
           "RSHIFT": "ShiftRight", "SPACE": "Space", "ENTER": "Enter", "TAB": "Tab", "UP": "Up", "DOWN": "Down",
           "LEFT": "Left", "RIGHT": "Right", "COMMA": "Comma", "STOP": "Period", "PERIOD": "Period", "SLASH": "Slash",
           "MINUS": "Minus", "EQUALS": "Plus", "BACKSLASH": "BackSlash", "COLON": "Semicolon", "OPENBRACE": "BracketLeft",
           "CLOSEBRACE": "BracketRight", "QUOTE": "Quote", "BACKSPACE": "BackSpace"}
RYU_XI = {"A": "A", "B": "B", "X": "X", "Y": "Y", "LB": "LeftShoulder", "RB": "RightShoulder", "LT": "LeftTrigger",
          "RT": "RightTrigger", "Start": "Plus", "Back": "Minus"}


def ryu_key(k):
    k = (k or "").upper()
    if not k:
        return "Unbound"
    if k in RYU_KEY:
        return RYU_KEY[k]
    if len(k) == 1 and k.isalpha():
        return k
    if len(k) == 1 and k.isdigit():
        return "Number" + k
    m = re.match(r"^KEYPAD(\d)$", k)
    if m:
        return "Keypad" + m.group(1)
    if re.match(r"^F\d{1,2}$", k):
        return k
    return "Unbound"


def _switch_slots():
    """Switch button -> panel slot, from system_buttons.NATIVE['switch'] (the controls cards say the same)"""
    return {native: PAD[pad] for pad, native in NATIVE["switch"].items()}


# a keyboard player's stick: what panel.json says (the Panel Test saves it), else the I-PAC keys every panel tool assumes
# (Set-EmulatorPanelKeys.py DIRS: P1 arrows, P2 R F D G, P3 / P4 the pedestal's)
DEFAULT_STICK = {1: {"UP": "UP", "DOWN": "DOWN", "LEFT": "LEFT", "RIGHT": "RIGHT"}, 2: {"UP": "R", "DOWN": "F", "LEFT": "D", "RIGHT": "G"},
                 3: {"UP": "EQUALS", "DOWN": "MINUS", "LEFT": "COMMA", "RIGHT": "STOP"}, 4: {"UP": "Y", "DOWN": "N", "LEFT": "V", "RIGHT": "U"}}


def stick_keys(n, p):
    st = {k: v for k, v in (p.get("stick") or {}).items() if k in ("UP", "DOWN", "LEFT", "RIGHT") and not str(v).startswith("JOY")}
    return st if len(st) == 4 else DEFAULT_STICK.get(n, {})


def _ryu_keyboard(n, p):
    k = p.get("keys") or {}
    sw = _switch_slots()
    key = lambda native: ryu_key(k.get("P%d%s" % (n, sw[native]))) if native in sw else "Unbound"
    st = stick_keys(n, p)
    stick = {"stick_up": ryu_key(st.get("UP")), "stick_down": ryu_key(st.get("DOWN")), "stick_left": ryu_key(st.get("LEFT")),
             "stick_right": ryu_key(st.get("RIGHT")), "stick_button": "Unbound"}
    return {
        "left_joycon_stick": stick,
        "right_joycon_stick": {"stick_up": "Unbound", "stick_down": "Unbound", "stick_left": "Unbound", "stick_right": "Unbound", "stick_button": "Unbound"},
        "left_joycon": {"button_minus": key("MINUS"), "button_l": key("L"), "button_zl": key("ZL"), "button_sl": "Unbound", "button_sr": "Unbound",
                        "dpad_up": stick["stick_up"], "dpad_down": stick["stick_down"], "dpad_left": stick["stick_left"], "dpad_right": stick["stick_right"]},
        "right_joycon": {"button_plus": key("PLUS"), "button_r": key("R"), "button_zr": key("ZR"), "button_sl": "Unbound", "button_sr": "Unbound",
                         "button_x": key("X"), "button_b": key("B"), "button_y": key("Y"), "button_a": key("A")},
        "version": 1, "backend": "WindowKeyboard", "id": "0", "controller_type": "ProController",
        "player_index": "Player%d" % n, "enable_dynamic_gamepad_swap": False}


def w_switch_ryujinx(ctx, out):
    ryu = _emu(ctx["root"], "ryujinx")
    if not ryu:
        return False
    cfg = next((p for p in (os.path.join(ryu, "portable", "Config.json"), os.path.join(ryu, "Config.json")) if os.path.exists(p)), None)
    entries = [_ryu_keyboard(n, p) for n, p in _players(ctx["panel"], "keyboard") if n <= 4]
    if not entries:
        out.note("Switch (Ryujinx)", "no keyboard players - its own pad setup (SDL) stays")
        return True
    if not cfg:
        side = os.path.join(ctx["manifest"], "emulators", "ryujinx-input.json")
        out.write(side, json.dumps({"input_config": entries}, indent=2) + "\n", "Switch (Ryujinx)")
        out.note("Switch (Ryujinx)", "no Config.json yet (Ryujinx makes it at its first start) - the panel's input_config is in %s" % side)
        return True
    try:
        data = json.loads(_read(cfg))
    except ValueError:
        out.note("Switch (Ryujinx)", "%s is not valid JSON - left alone" % cfg)
        return True
    keep = [e for e in data.get("input_config") or [] if e.get("backend") != "WindowKeyboard"]
    data["input_config"] = entries + keep
    out.write(cfg, json.dumps(data, indent=2) + "\n", "Switch (Ryujinx)")
    return True


def w_switch_yuzu_family(ctx, out):
    hit = _emu(ctx["root"], "eden", "citron", "sudachi", "suyu", "yuzu")
    if hit:
        out.note("Switch (%s)" % os.path.basename(hit), "panel keys come from Set-EmulatorPanelKeys.py (qt-config.ini player_0_*)")
    return bool(hit)


SWITCH_WRITERS = {"ryujinx": w_switch_ryujinx, "yuzu-family": w_switch_yuzu_family}


def w_switch(ctx, out):
    which = ctx.get("switch") or "auto"
    names = list(SWITCH_WRITERS) if which == "auto" else [which]
    if not any([SWITCH_WRITERS[n](ctx, out) for n in names if n in SWITCH_WRITERS]):
        out.note("Switch", "no Switch emulator in emulators\\ - skipped")


# ---- Demul (Naomi / Atomiswave): padDemul.ini, keyboard players 1-2, DirectInput scan codes (a working file has
# START=2 COIN=8 PUSH1=29: DIK_1, DIK_7, DIK_LCONTROL)
DIK = {"ESC": 1, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10, "0": 11, "MINUS": 12, "EQUALS": 13,
       "BACKSPACE": 14, "TAB": 15, "Q": 16, "W": 17, "E": 18, "R": 19, "T": 20, "Y": 21, "U": 22, "I": 23, "O": 24, "P": 25,
       "OPENBRACE": 26, "CLOSEBRACE": 27, "ENTER": 28, "LCONTROL": 29, "A": 30, "S": 31, "D": 32, "F": 33, "G": 34, "H": 35,
       "J": 36, "K": 37, "L": 38, "COLON": 39, "QUOTE": 40, "TILDE": 41, "LSHIFT": 42, "BACKSLASH": 43, "Z": 44, "X": 45,
       "C": 46, "V": 47, "B": 48, "N": 49, "M": 50, "COMMA": 51, "STOP": 52, "PERIOD": 52, "SLASH": 53, "RSHIFT": 54,
       "LALT": 56, "SPACE": 57, "F1": 59, "F2": 60, "F3": 61, "F4": 62, "F5": 63, "F6": 64, "F7": 65, "F8": 66, "F9": 67,
       "F10": 68, "KEYPAD7": 71, "KEYPAD8": 72, "KEYPAD9": 73, "KEYPAD4": 75, "KEYPAD5": 76, "KEYPAD6": 77, "KEYPAD1": 79,
       "KEYPAD2": 80, "KEYPAD3": 81, "KEYPAD0": 82, "F11": 87, "F12": 88, "RCONTROL": 157, "RALT": 184, "UP": 200,
       "LEFT": 203, "RIGHT": 205, "DOWN": 208}


def _set_ini_sections(text, sections):
    """replace or add key=value lines in [section]s of an INI text (other lines and sections kept)"""
    lines = (text or "").splitlines()
    out, sec, done = [], None, {}

    def flush(s):
        for k, v in sections.get(s, {}).items():
            if k not in done.get(s, set()):
                out.append("%s=%s" % (k, v))
    for ln in lines:
        st = ln.strip()
        if st.startswith("[") and st.endswith("]"):
            if sec in sections:
                flush(sec)
            sec = st[1:-1]
            out.append(ln)
            continue
        if sec in sections and "=" in ln:
            k = ln.split("=", 1)[0].strip()
            if k in sections[sec]:
                out.append("%s=%s" % (k, sections[sec][k]))
                done.setdefault(sec, set()).add(k)
                continue
        out.append(ln)
    if sec in sections:
        flush(sec)
    present = {l.strip()[1:-1] for l in lines if l.strip().startswith("[")}
    for s, kv in sections.items():
        if s not in present:
            out += ["[%s]" % s] + ["%s=%s" % x for x in kv.items()]
    return "\n".join(out) + "\n"


def w_demul(ctx, out):
    dm = _emu(ctx["root"], "demul")
    if not dm:
        out.note("Demul", "no emulators\\demul - skipped")
        return
    secs = {}
    for n, p in _players(ctx["panel"], "keyboard"):
        if n > 2:
            continue
        k = p.get("keys") or {}
        st = stick_keys(n, p)
        v = {}
        for i in range(1, 7):
            c = DIK.get(str(k.get("P%dB%d" % (n, i), "")).upper())
            if c:
                v["PUSH%d" % i] = c
        for slot, name in (("START", "START"), ("COIN", "COIN")):
            c = DIK.get(str(k.get("P%d%s" % (n, slot), "")).upper())
            if c:
                v[name] = c
        for d in ("UP", "DOWN", "LEFT", "RIGHT"):
            c = DIK.get(str(st.get(d, "")).upper())
            if c:
                v["DIGITAL" + d] = c
        for s in ("JAMMA0_%d" % (n - 1), "ATOMISWAVE0_%d" % (n - 1)):
            secs[s] = v
    if not secs:
        out.note("Demul", "no keyboard players - its joystick codes are not decoded, set them in Demul's own menu")
        return
    p = os.path.join(dm, "padDemul.ini")
    out.write(p, _set_ini_sections(_read(p), secs), "Demul")


# ---- Redream (Dreamcast): redream.cfg port0 / profile0 for player 1 on the panel's keys (the format RetroBat's open
# Redream generator writes: "dev:2,desc:keyboard", "name:keyboard0,type:controller,...,a:lctrl,..."). Pads stay
# Redream's own (SDL)
REDREAM_KEY = {"LCONTROL": "lctrl", "RCONTROL": "rctrl", "LALT": "lalt", "RALT": "ralt", "LSHIFT": "lshift", "RSHIFT": "rshift",
               "SPACE": "space", "ENTER": "return", "TAB": "tab", "UP": "up", "DOWN": "down", "LEFT": "left", "RIGHT": "right",
               "EQUALS": "=", "BACKSPACE": "backspace", "ESC": "escape"}


def redream_key(k):
    k = (k or "").upper()
    if k in REDREAM_KEY:
        return REDREAM_KEY[k]
    if len(k) == 1 and k.isalnum():
        return k.lower()
    if re.match(r"^F\d{1,2}$", k):
        return k.lower()
    m = re.match(r"^KEYPAD(\d)$", k)
    return "kp_" + m.group(1) if m else None


def w_redream(ctx, out):
    rd = _emu(ctx["root"], "redream")
    if not rd:
        out.note("Redream", "no emulators\\redream - skipped")
        return
    p1 = next((p for n, p in _players(ctx["panel"], "keyboard") if n == 1), None)
    if not p1:
        out.note("Redream", "player 1 is not on keyboard keys - Redream's own pad setup stays")
        return
    k, st = p1.get("keys") or {}, stick_keys(1, p1)
    dc = {native: PAD[pad] for pad, native in NATIVE["dreamcast"].items()}
    prof = ["name:keyboard0", "type:controller", "deadzone:12", "crosshair:1"]
    for field, native in (("a", "A"), ("b", "B"), ("x", "X"), ("y", "Y"), ("start", "START"), ("ltrig", "L"), ("rtrig", "R")):
        v = redream_key(k.get("P1" + dc[native])) if native in dc else None
        if v:
            prof.append("%s:%s" % (field, v))
    for d in ("up", "down", "left", "right"):
        v = redream_key(st.get(d.upper()))
        if v:
            prof += ["dpad_%s:%s" % (d, v), "ljoy_%s:%s" % (d, v)]
    p = os.path.join(rd, "redream.cfg")
    t = _read(p) or ""
    want = {"port0": "dev:2,desc:keyboard,type:controller", "profile0": ",".join(prof)}
    lines = t.splitlines()
    for key, val in want.items():
        rx = re.compile(r"^%s=" % key)
        hit = [i for i, l in enumerate(lines) if rx.match(l)]
        if hit:
            lines[hit[0]] = "%s=%s" % (key, val)
        else:
            lines.append("%s=%s" % (key, val))
    out.write(p, "\n".join(lines) + "\n", "Redream")


# ---- TeknoParrot: every UserProfile gets XInput binds for the players who play on an Xbox-type pad or stick (P1-P2:
# buttons, start, coin, directions; Test / Service on pad 1's L3 / R3). TeknoParrot keeps XInput binds beside its
# DirectInput / RawInput ones, so a profile on another API is not changed in use; "Input API" is switched to XInput
# only on a cabinet whose player 1 is an XInput device.
XI_CODE = {"Up": 0x0001, "Down": 0x0002, "Left": 0x0004, "Right": 0x0008, "Start": 0x0010, "Back": 0x0020, "LS": 0x0040,
           "RS": 0x0080, "LB": 0x0100, "RB": 0x0200, "A": 0x1000, "B": 0x2000, "X": 0x4000, "Y": 0x8000}
XI_NAME = {"Up": "DPadUp", "Down": "DPadDown", "Left": "DPadLeft", "Right": "DPadRight", "Start": "Start", "Back": "Back",
           "LS": "LeftThumb", "RS": "RightThumb", "LB": "LeftShoulder", "RB": "RightShoulder", "A": "A", "B": "B", "X": "X", "Y": "Y",
           "LT": "LeftTrigger", "RT": "RightTrigger"}


def _xi_block(btn, pad):
    trig = btn in ("LT", "RT")
    vals = [("IsLeftThumbX", "false"), ("IsRightThumbX", "false"), ("IsLeftThumbY", "false"), ("IsRightThumbY", "false"),
            ("IsAxisMinus", "false"), ("IsLeftTrigger", "true" if btn == "LT" else "false"),
            ("IsRightTrigger", "true" if btn == "RT" else "false"), ("ButtonCode", str(0 if trig else XI_CODE[btn])),
            ("IsButton", "false" if trig else "true"), ("ButtonIndex", "0"), ("XInputIndex", str(pad))]
    return vals, "Input Device %d %s" % (pad, XI_NAME[btn])


def w_teknoparrot(ctx, out):
    xp = [(n, p) for n, p in _players(ctx["panel"]) if p.get("input") == "xinput" and p.get("xinput")]
    if not xp:
        out.note("TeknoParrot", "no player on an Xbox-type pad or stick - its XInput binds stay as they are")
        return
    dirs = []
    base = os.path.join(ctx["root"], "emulators")
    for name in (os.listdir(base) if os.path.isdir(base) else []):
        up = os.path.join(base, name, "UserProfiles")
        if name.lower().startswith("teknoparrot") and os.path.isdir(up):
            dirs.append(up)
    if not dirs:
        out.note("TeknoParrot", "no emulators\\TeknoParrot*\\UserProfiles - skipped")
        return
    want = {}
    for n, p in xp[:2]:
        pad = int((p.get("device") or {}).get("xinput") or 0)
        xi = {k[len("P%d" % n):]: v for k, v in p["xinput"].items() if k.startswith("P%d" % n)}
        for i in range(1, 7):
            if xi.get("B%d" % i):
                want["P%dButton%d" % (n, i)] = (xi["B%d" % i], pad)
                want["JvsTwoP%dButton%d" % (n, i)] = (xi["B%d" % i], pad)
        for slot, names in (("START", ("P%dButtonStart" % n, "JvsTwoP%dButtonStart" % n)), ("COIN", ("Coin%d" % n,))):
            for nm in names:
                if xi.get(slot):
                    want[nm] = (xi[slot], pad)
        for d in ("Up", "Down", "Left", "Right"):
            want["P%dButton%s" % (n, d)] = (d, pad)
            want["JvsTwoP%dButton%s" % (n, d)] = (d, pad)
    pad1 = int((xp[0][1].get("device") or {}).get("xinput") or 0)
    want.setdefault("Test", ("RS", pad1))
    want.setdefault("Service1", ("LS", pad1))
    switch_api = xp[0][0] == 1
    for d in dirs:
        for f in sorted(os.listdir(d)):
            if not f.lower().endswith(".xml"):
                continue
            path = os.path.join(d, f)
            t = _read(path)
            if not t or "<JoystickButtons>" not in t:
                continue
            new = t

            def fix(m):
                block = m.group(0)
                im = re.search(r"<InputMapping>([^<]+)</InputMapping>", block)
                if not im or im.group(1) not in want:
                    return block
                btn, pad = want[im.group(1)]
                vals, bind = _xi_block(btn, pad)
                inner = "".join("\n        <%s>%s</%s>" % (k, v, k) for k, v in vals)
                xb = "<XInputButton>%s\n      </XInputButton>" % inner
                if re.search(r"<XInputButton\s*/>|<XInputButton>.*?</XInputButton>", block, re.S):
                    block = re.sub(r"<XInputButton\s*/>|<XInputButton>.*?</XInputButton>", lambda _: xb, block, count=1, flags=re.S)
                else:
                    block = block.replace("<InputMapping>", xb + "\n      <InputMapping>", 1)
                if "<BindNameXi>" in block:
                    block = re.sub(r"<BindNameXi>[^<]*</BindNameXi>|<BindNameXi\s*/>", "<BindNameXi>%s</BindNameXi>" % bind, block, count=1)
                else:
                    block = block.replace("</InputMapping>", "</InputMapping>\n      <BindNameXi>%s</BindNameXi>" % bind, 1)
                return block
            new = re.sub(r"<JoystickButtons>(?:(?!<JoystickButtons>).)*?</JoystickButtons>", fix, new, flags=re.S)
            if switch_api:
                new = re.sub(r"(<FieldName>Input API</FieldName>\s*<FieldValue>)[^<]*(</FieldValue>)", r"\1XInput\2", new)
            if new != t:
                out.write(path, new, "TeknoParrot")


# ---- TeknoParrot games that only offer DirectInput / XInput (Tekken 7, Soulcalibur II, Skullgirls ... - 30 on the 2P):
# DirectInput reads the keyboard too, as the fixed device GUID_SysKeyboard, so the panel's keyboard players are bound
# there (2P, 2026-12-06 - the audit had taken these games for pad-only). TeknoParrot's key number is DirectInput's key
# code + 47 on the main block (Escape 1 -> 48, Left Ctrl 29 -> 76, Space 57 -> 104 - in every bound profile of the
# packs); the arrows have their own numbers there (Up 152, Left 154, Right 155, Down 157) and any other extended key is
# left unbound rather than guessed. Button n = the panel's Bn, as the XInput binds above. Only a profile on DirectInput
# whose player 1 / 2 controls have no DirectInput bind at all is filled: a pack's own layout or someone's pad stays.
TP_KEYBOARD = "6f1d2b61-d5a0-11cf-bfc7-444553540000"
TP_ARROWS = {"UP": (152, "105"), "LEFT": (154, "107"), "RIGHT": (155, "108"), "DOWN": (157, "110")}
TP_KEYNAME = {"LCONTROL": "LeftControl", "RCONTROL": "RightControl", "LALT": "LeftAlt", "LSHIFT": "LeftShift",
              "RSHIFT": "RightShift", "SPACE": "Space", "ENTER": "Return", "RETURN": "Return", "TAB": "Tab", "ESC": "Escape"}


def tp_key(name):
    """(TeknoParrot DirectInput keyboard button, its bind name) for a panel key name, or None"""
    k = str(name or "").upper()
    if k in TP_ARROWS:
        return TP_ARROWS[k]
    code = DIK.get(k)
    if not code or code > 0x58:                      # main block only (see above)
        return None
    nm = TP_KEYNAME.get(k) or ("D" + k if k.isdigit() else k.capitalize() if len(k) > 1 else k)
    return code + 47, nm


def w_teknoparrot_keys(ctx, out):
    kp = [(n, p) for n, p in _players(ctx["panel"]) if p.get("input", "keyboard") == "keyboard" and n in (1, 2)]
    if not kp:
        out.note("TeknoParrot keys", "no keyboard player on the panel - DirectInput binds stay as they are")
        return
    want = {}
    for n, p in kp:
        k = p.get("keys") or {}
        for i in range(1, 7):
            want["P%dButton%d" % (n, i)] = k.get("P%dB%d" % (n, i))
            want["JvsTwoP%dButton%d" % (n, i)] = k.get("P%dB%d" % (n, i))
        want["P%dButtonStart" % n] = k.get("P%dSTART" % n)
        want["JvsTwoP%dButtonStart" % n] = k.get("P%dSTART" % n)
        want["Coin%d" % n] = k.get("P%dCOIN" % n)
        for d, key in stick_keys(n, p).items():
            want["P%dButton%s" % (n, d.capitalize())] = key
            want["JvsTwoP%dButton%s" % (n, d.capitalize())] = key
    want = {slot: tp_key(key) for slot, key in want.items() if tp_key(key)}
    base = os.path.join(ctx["root"], "emulators")
    dirs = [os.path.join(base, d, "UserProfiles") for d in (os.listdir(base) if os.path.isdir(base) else [])
            if d.lower().startswith("teknoparrot") and os.path.isdir(os.path.join(base, d, "UserProfiles"))]
    filled = []
    for d in dirs:
        for f in sorted(os.listdir(d)):
            if not f.lower().endswith(".xml"):
                continue
            path = os.path.join(d, f)
            t = _read(path)
            if not t or "<JoystickButtons>" not in t:
                continue
            api = re.search(r"<FieldName>Input API</FieldName>\s*<FieldValue>([^<]*)</FieldValue>", t)
            if not api or api.group(1) != "DirectInput":
                continue
            if re.search(r"<AnalogType>(Wheel|Gas|Brake)</AnalogType>", t):
                continue                              # a driving game: its binds come from the wheel setup (WheelMap)
            blocks = re.findall(r"<JoystickButtons>(?:(?!<JoystickButtons>).)*?</JoystickButtons>", t, re.S)
            player = [b for b in blocks if re.search(r"<InputMapping>(JvsTwo)?(P[12]Button|Coin[12]<)", b)]
            if not player or any("<JoystickGuid>" in b for b in player):
                continue                              # nothing for a player here, or already bound: left as it is

            def fix(m):
                block = m.group(0)
                im = re.search(r"<InputMapping>([^<]+)</InputMapping>", block)
                if not im or im.group(1) not in want or "<DirectInputButton>" in block:
                    return block
                btn, nm = want[im.group(1)]
                di = ("<DirectInputButton>\n        <Button>%d</Button>\n        <IsAxis>false</IsAxis>\n"
                      "        <IsAxisMinus>false</IsAxisMinus>\n        <IsFullAxis>false</IsFullAxis>\n"
                      "        <PovDirection>0</PovDirection>\n        <IsReverseAxis>false</IsReverseAxis>\n"
                      "        <JoystickGuid>%s</JoystickGuid>\n      </DirectInputButton>\n      " % (btn, TP_KEYBOARD))
                block = block.replace("<InputMapping>", di + "<InputMapping>", 1)
                names = "<BindNameDi>Keyboard Button %s</BindNameDi>\n      <BindName>Keyboard Button %s</BindName>" % (nm, nm)
                block = re.sub(r"<BindNameDi\s*/>|<BindNameDi>[^<]*</BindNameDi>", "", block)
                block = re.sub(r"<BindName\s*/>|<BindName>[^<]*</BindName>", "", block)
                if re.search(r"<AnalogType>[^<]*</AnalogType>", block):
                    block = re.sub(r"(<AnalogType>[^<]*</AnalogType>)", lambda mm: mm.group(1) + "\n      " + names, block, count=1)
                else:
                    block = block.replace("</InputMapping>", "</InputMapping>\n      " + names, 1)
                return block
            new = re.sub(r"<JoystickButtons>(?:(?!<JoystickButtons>).)*?</JoystickButtons>", fix, t, flags=re.S)
            if new != t:
                out.write(path, new, "TeknoParrot")
                filled.append(os.path.splitext(f)[0])
    if filled:
        out.note("TeknoParrot keys", "panel keys bound through DirectInput for %d game(s): %s" % (len(filled), ", ".join(sorted(set(filled)))))


# ---- Supermodel (Model 3) light guns: each gun its own mouse (raw input), gun 1 / 2 by the guns' player numbers
def w_supermodel_guns(ctx, out):
    guns = ctx["panel"].get("guns") or []
    sm = _emu(ctx["root"], "supermodel")
    if not guns:
        out.note("Supermodel", "no light guns - gun lines stay")
        return
    if not sm:
        out.note("Supermodel", "no emulators\\supermodel - skipped")
        return
    p = os.path.join(sm, "Config", "Supermodel.ini")
    t = _read(p)
    if t is None:
        out.note("Supermodel", "no Config\\Supermodel.ini - skipped")
        return
    # Supermodel counts raw-input mice the way Windows lists them: MOUSE<n> = raw-input mouse n (1-based)
    want = {"InputSystem": "rawinput"}
    for g in guns[:2]:
        m = g["rawIndex"] + 1
        suf = "" if g["player"] == 1 else "2"
        want.update({"InputGunX" + suf: "MOUSE%d_XAXIS" % m, "InputGunY" + suf: "MOUSE%d_YAXIS" % m,
                     "InputTrigger" + suf: "MOUSE%d_LEFT_BUTTON" % m, "InputOffscreen" + suf: "MOUSE%d_RIGHT_BUTTON" % m})
    new = t
    for k, v in want.items():
        rx = re.compile(r'(?m)^%s\s*=.*$' % re.escape(k))
        line = '%s = "%s"' % (k, v) if k != "InputSystem" else "%s = %s" % (k, v)
        if rx.search(new):
            new = rx.sub(lambda _: line, new, count=1)
        else:
            new = re.sub(r"(?m)^\[ ?Global ?\]\s*$", lambda m: m.group(0) + "\n" + line, new, count=1)
    out.write(p, new, "Supermodel")


WRITERS = [("panel keys", w_panel_keys), ("RetroArch", w_retroarch), ("MAME", w_mame), ("Switch", w_switch),
           ("Demul", w_demul), ("Redream", w_redream), ("TeknoParrot", w_teknoparrot), ("TeknoParrot keys", w_teknoparrot_keys),
           ("Supermodel", w_supermodel_guns)]


# ---------------------------------------------------------------------------------------------------------- run
def live_roots(manifest=None):
    """the folders of a configured live install (ArcadeMaster.config.json beside a manifest folder), resolved"""
    out = []
    try:
        sys.path.insert(0, HERE)
        import am_guard
        cands = list(am_guard._config_candidates(manifest))
    except Exception:
        cands = []
    for c in cands:
        if os.path.exists(c):
            base = os.path.dirname(str(c))
            out += [os.path.realpath(base)] + [os.path.realpath(os.path.join(base, s)) for s in ("emulators", "manifest", "frontend")]
    return [os.path.normcase(x) for x in out]


def refuse_live(path, manifest=None):
    rp = os.path.normcase(os.path.realpath(path))
    for r in live_roots(manifest):
        if rp == r or rp.startswith(r.rstrip("\\/") + os.sep):
            return r
    return None


def run(snapshot, root, manifest, dry=False, hint_path=None, switch="auto", only=None, catalog=None, refs=None, use_existing=True):
    catalog = catalog or load_catalog()
    refs = refs or load_refs()
    norm = normalize(snapshot)
    hints = _json(os.path.join(manifest, "input-hints.json"), {}) or {}
    norm["hints"].update({k.upper(): v for k, v in hints.items() if not k.startswith("_")})
    devs = classify(norm, catalog, refs)
    players, notes, unknown = plan(devs, catalog, norm)
    existing = _json(os.path.join(manifest, "panel.json")) if use_existing else None
    hint = _json(hint_path) if hint_path else None
    panel = build_panel(players, devs, catalog, existing, hint, norm.get("machine", ""))
    panel["inputSetup"]["notes"] = notes
    panel["inputSetup"]["unrecognised"] = unknown
    out = Out(root, dry)
    tmp = None
    if dry:
        tmp = tempfile.mkdtemp(prefix="am-input-")
        panel_dir = tmp
        with open(os.path.join(tmp, "panel.json"), "w", encoding="utf-8") as f:
            json.dump(panel, f, indent=1)
        out.done.append(("panel", os.path.join(manifest, "panel.json"), "would write"))
    else:
        panel_dir = manifest
        out.write(os.path.join(manifest, "panel.json"), json.dumps(panel, indent=1) + "\n", "panel")
    ctx = {"root": root, "manifest": manifest, "panel_dir": panel_dir, "panel": panel, "devices": devs, "switch": switch}
    try:
        for name, fn in WRITERS:
            if only and name.lower() not in only:
                continue
            try:
                fn(ctx, out)
            except Exception as e:                            # one emulator's trouble never stops the others
                out.note(name, "failed: %s: %s" % (type(e).__name__, e))
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    report = {"machine": norm.get("machine"), "dryRun": dry, "root": root, "manifest": manifest,
              "devices": [{k: d.get(k) for k in ("kind", "usb", "name", "usbName", "family", "matchedBy", "role", "joy", "rawIndex", "padFamily")} for d in devs],
              "players": [{"position": p.get("position"), "input": p.get("input"), "device": (p.get("device") or {}).get("label"),
                           "keys": p.get("keys"), "joy": p.get("joy"), "xinput": p.get("xinput"), "sdl": p.get("sdl")} for p in panel.get("players", [])],
              "notes": notes + out.notes, "unrecognised": unknown,
              "files": [{"writer": w, "path": p, "action": a} for w, p, a in out.done]}
    if not dry:
        out.write(os.path.join(manifest, "input-setup.json"), json.dumps(report, indent=1) + "\n", "report")
        if snapshot.get("directinput") or snapshot.get("pnp"):
            out.write(os.path.join(manifest, "input-devices.json"), json.dumps(snapshot, indent=1) + "\n", "report")
    return panel, report
