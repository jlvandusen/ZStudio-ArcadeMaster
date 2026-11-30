r"""The launcher lock and the guard rails every tool that writes a list's launcher goes through (James 2026-11-30: "WE DO
NOT WANT TO USE RETROBAT"; "this regression shite needs protection measures").

<manifest>\launchers-lock.json records, per collection, the launcher it uses. A tool may not change a locked
collection's `launcher =` line (it prints "locked: <collection> keeps <launcher>") unless it runs with --relock, which
also writes the new launcher into the lock. The lock is written only by --relock (seed / update it by hand with
  python tools/lib/am_launchers.py --retrofe <frontend> --manifest <manifest> --relock
which records every collection's launcher as it is now).

Refused outright, --relock or not:
  * a launcher .conf whose text runs RetroBat's emulatorLauncher.exe
  * a list pointed at an AM_RB_* launcher (RetroBat's emulatorLauncher, the old first-run importer)
The PowerShell side is tools\lib\AmLaunchers.ps1 (same file, same rules).
"""
import argparse
import json
import os
import re
import shutil
import time

LOCK_NAME = "launchers-lock.json"
FORBIDDEN_TEXT = re.compile(r"emulatorLauncher", re.I)
FORBIDDEN_NAME = re.compile(r"^AM_RB_", re.I)
LAUNCHER_LINE = re.compile(r"^[ \t]*launcher[ \t]*=[ \t]*([^\r\n]*?)[ \t]*\r?$", re.M)


class LauncherRefused(Exception):
    pass


def am_root(retrofe):
    """the ArcadeMaster root: two levels above the frontend folder (<root>\\frontend\\<build>)"""
    return os.path.dirname(os.path.dirname(os.path.normpath(retrofe)))


def default_manifest(retrofe):
    """<root>\\manifest, for a tool that is given only the frontend folder"""
    return os.path.join(am_root(retrofe), "manifest")


def in_retrobat(path):
    """a path inside a folder named RetroBat (any level)"""
    parts = re.split(r"[\\/]+", os.path.normpath(path or ""))
    return any(p.lower() == "retrobat" for p in parts)


def lock_path(manifest):
    return os.path.join(manifest, LOCK_NAME)


def read_lock(manifest):
    """{collection: launcher} - empty when there is no lock yet"""
    try:
        d = json.load(open(lock_path(manifest), encoding="utf-8-sig"))
        return dict(d.get("collections") or {})
    except (OSError, ValueError):
        return {}


def write_lock(manifest, lock, by):
    p = lock_path(manifest)
    data = {"written": time.strftime("%Y-%m-%d %H:%M:%S"), "by": by,
            "note": "the launcher each list uses; tools change a locked one only with --relock (tools/lib/am_launchers.py)",
            "collections": dict(sorted(lock.items(), key=lambda kv: kv[0].lower()))}
    if os.path.exists(p):
        shutil.copy2(p, p + ".bak")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    return p


def launcher_of(settings_text):
    m = LAUNCHER_LINE.search(settings_text or "")
    return m.group(1) if m else None


def check_name(launcher):
    """a list may never be pointed at RetroBat's launcher"""
    if launcher and FORBIDDEN_NAME.match(launcher):
        raise LauncherRefused("refused: %s is a RetroBat (emulatorLauncher) launcher - lists use direct launchers" % launcher)


def check_conf(text, name=""):
    """a launcher .conf may never run RetroBat's emulatorLauncher"""
    if FORBIDDEN_TEXT.search(text or "") or (name and FORBIDDEN_NAME.match(os.path.basename(name))):
        raise LauncherRefused("refused: launcher %s would run RetroBat's emulatorLauncher.exe" % (os.path.basename(name) or "?"))


def write_conf(path, text, encoding="latin-1", newline=None, backup=None):
    """write a launchers.windows\\<name>.conf after the guard; backup(path) is called first when given"""
    check_conf(text, os.path.splitext(os.path.basename(path))[0])
    if backup:
        backup(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding=encoding, newline=newline) as f:
        f.write(text)
    return path


def may_set(manifest, collection, launcher, relock=False, say=print):
    """True when <collection> may be pointed at <launcher>. A locked collection keeps its launcher unless relock;
    with relock the lock is updated. Never True for an AM_RB_ launcher."""
    check_name(launcher)
    lock = read_lock(manifest)
    cur = lock.get(collection)
    if cur is None or cur.lower() == launcher.lower():   # Windows names; the health check fixes the exact case
        return True
    if not relock:
        say("locked: %s keeps %s" % (collection, cur))
        return False
    lock[collection] = launcher
    write_lock(manifest, lock, "relock (%s -> %s)" % (cur, launcher))
    say("relocked: %s now %s (was %s)" % (collection, launcher, cur))
    return True


def set_launcher(text, launcher):
    """settings.conf text with its launcher line set (added when it has none)"""
    check_name(launcher)
    if LAUNCHER_LINE.search(text):
        return LAUNCHER_LINE.sub(lambda m: m.group(0)[:m.start(1) - m.start(0)] + launcher + m.group(0)[m.end(1) - m.start(0):], text, count=1)
    return text.rstrip("\r\n") + ("\r\n" if "\r\n" in text else "\n") + "launcher = %s\n" % launcher


def collection_launchers(retrofe):
    """{collection: launcher as written} for every collection with a launcher line"""
    out = {}
    cols = os.path.join(retrofe, "collections")
    for c in sorted(os.listdir(cols)) if os.path.isdir(cols) else []:
        sc = os.path.join(cols, c, "settings.conf")
        try:
            t = open(sc, encoding="latin-1").read()
        except OSError:
            continue
        ln = launcher_of(t)
        if ln:
            out[c] = ln
    return out


def relock_all(retrofe, manifest, by="relock"):
    """the lock = every collection's launcher as it is now"""
    lock = collection_launchers(retrofe)
    return write_lock(manifest, lock, by), lock


def audit(retrofe, manifest):
    """problems: [(collection, launcher, why, locked launcher or None)]"""
    out = []
    lock = read_lock(manifest)
    lw = os.path.join(retrofe, "launchers.windows")
    for c, ln in collection_launchers(retrofe).items():
        name = ln.replace("%ITEM_COLLECTION_NAME%", c)
        want = lock.get(c)
        if want is not None and want.lower() != ln.lower():
            out.append((c, ln, "launcher %s differs from the lock (%s)" % (ln, want), want))
        if FORBIDDEN_NAME.match(name):
            out.append((c, ln, "uses RetroBat's launcher %s" % name, want))
        conf = os.path.join(lw, name + ".conf")
        try:
            t = open(conf, encoding="latin-1").read()
        except OSError:
            continue
        if FORBIDDEN_TEXT.search(t):
            out.append((c, ln, "%s.conf runs RetroBat's emulatorLauncher.exe" % name, want))
        for m in re.finditer(r"^\s*(executable|currentDirectory)\s*=\s*(.+?)\s*$", t, re.M):
            if in_retrobat(m.group(2)):
                out.append((c, ln, "%s.conf %s is inside a RetroBat folder (%s)" % (name, m.group(1), m.group(2)), want))
        for m in re.finditer(r'-L\s+"([^"]+)"', t):
            if in_retrobat(m.group(1)):
                out.append((c, ln, "%s.conf core is inside a RetroBat folder (%s)" % (name, m.group(1)), want))
    return out


def main():
    ap = argparse.ArgumentParser(description="the launcher lock: show problems, or --relock to record every list's launcher as it is now")
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--relock", action="store_true", help="write the lock from the launchers the lists use now")
    a = ap.parse_args()
    if a.relock:
        p, lock = relock_all(a.retrofe, a.manifest, "am_launchers.py --relock")
        print("lock written: %s (%d lists)" % (p, len(lock)))
        return 0
    probs = audit(a.retrofe, a.manifest)
    for c, ln, why, _ in probs:
        print("  %s: %s" % (c, why))
    print("launcher lock: %d list(s) locked, %d problem(s)" % (len(read_lock(a.manifest)), len(probs)))
    return 1 if probs else 0


if __name__ == "__main__":
    raise SystemExit(main())
