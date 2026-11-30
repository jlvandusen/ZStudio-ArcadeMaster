r"""Settings every cabinet's emulators must have (catalog/emulator-settings.json), put back at every start.

Run by tools/Start-ArcadeMaster.ps1 for both emulator folders. For each entry: every named emulator folder that exists
under --emulators, every file matching the entry's patterns inside it, the values set in the file's own format. Only
what differs is written; the first change of a file keeps <file>.am-settings-bak; an emulator that is running (a
process whose program lives in that folder) is left alone - it would write its own settings back when it closes.

  python tools/Set-EmulatorSettings.py --emulators D:\ArcadeMaster\frontend\CORE-am\emulators [--dry-run]
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))


def running_programs():
    try:
        o = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-Process | Where-Object Path | ForEach-Object Path"],
                           capture_output=True, text=True, timeout=60).stdout
        return [l.strip().lower() for l in o.splitlines() if l.strip()]
    except Exception:
        return []


def read(p):
    raw = open(p, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    return raw[3:].decode("utf-8", errors="replace") if bom else raw.decode("utf-8", errors="replace"), bom


def set_ini(text, values, section=None):
    """key = value lines; inside [section] when given (matched with the brackets' inner text as written)."""
    lines = text.splitlines(); out = []; sec = None; done = set(); nl = "\r\n" if "\r\n" in text else "\n"
    for l in lines:
        hm = re.match(r"^\s*\[([^\]]*)\]", l)   # a section header, a trailing "; comment" allowed (Supermodel.ini)
        if hm:
            sec = hm.group(1)
        elif "=" in l and (section is None or sec == section):
            k = l.split("=", 1)[0].strip()
            hit = next((x for x in values if x.lower() == k.lower()), None)
            if hit:
                m = re.match(r"^(\s*[^=]*?\s*=\s*)", l)
                out.append(m.group(1) + values[hit]); done.add(hit); continue
        out.append(l)
    # a key that is not there yet is added at the end of the section (or the file)
    missing = [k for k in values if k not in done]
    if missing:
        add = ["%s = %s" % (k, values[k]) for k in missing]
        if section is not None:
            idx = None; cur = None
            for i, l in enumerate(out):
                hm = re.match(r"^\s*\[([^\]]*)\]", l)
                if hm:
                    if cur == section and idx is None:
                        idx = i
                    cur = hm.group(1)
            if cur == section and idx is None:
                idx = len(out)
            if idx is None:
                out += ["", "[%s]" % section] + add
            else:
                while idx > 0 and not out[idx - 1].strip():
                    idx -= 1
                out[idx:idx] = add
        else:
            out += add
    return nl.join(out) + (nl if text.endswith(("\n", "\r")) else "")


def set_mameini(text, values, only_present):
    nl = "\r\n" if "\r\n" in text else "\n"; out = []; done = set()
    for l in text.splitlines():
        m = re.match(r"^(\s*)(\S+)(\s+)(\S.*?)?\s*$", l)
        if m and not l.lstrip().startswith("#") and m.group(2).lower() in values:
            k = m.group(2).lower(); out.append(m.group(1) + m.group(2) + m.group(3) + values[k]); done.add(k); continue
        out.append(l)
    if not only_present:
        out += ["%-25s %s" % (k, v) for k, v in values.items() if k not in done]
    return nl.join(out) + (nl if text.endswith(("\n", "\r")) else "")


def set_cfg(text, values):
    nl = "\r\n" if "\r\n" in text else "\n"; out = []; done = set()
    for l in text.splitlines():
        m = re.match(r'^\s*([A-Za-z0-9_]+)\s*=', l)
        if m and m.group(1) in values:
            out.append('%s = "%s"' % (m.group(1), values[m.group(1)])); done.add(m.group(1)); continue
        out.append(l)
    out += ['%s = "%s"' % (k, v) for k, v in values.items() if k not in done]
    return nl.join(out) + nl


def set_xml(text, values):
    """<a>...<b>value</b>...</a> by path 'a/b': the first <b> inside the first <a> (no new elements are made)."""
    for path, v in values.items():
        parts = path.split("/")
        start, end = 0, len(text)
        for tag in parts[:-1]:
            m = re.search(r"<%s(\s[^>]*)?>" % re.escape(tag), text[start:end])
            if not m:
                start = -1; break
            close = text.find("</%s>" % tag, start + m.end())
            start, end = start + m.end(), (close if close > 0 else end)
        if start < 0:
            continue
        leaf = parts[-1]
        m = re.search(r"(<%s(\s[^>]*)?>)([^<]*)(</%s>)" % (re.escape(leaf), re.escape(leaf)), text[start:end])
        if m:
            a, b = start + m.start(3), start + m.end(3)
            text = text[:a] + v + text[b:]
    return text


def set_yaml2(text, values):
    """two-level YAML ('Player 1/Coin': value): the 'Coin:' line inside the top-level 'Player 1:' block"""
    lines = text.splitlines(); nl = "\r\n" if "\r\n" in text else "\n"
    for path, v in values.items():
        top, key = path.split("/", 1)
        inside = False
        for i, l in enumerate(lines):
            if l and not l[0].isspace():
                inside = l.rstrip().rstrip(":").strip() == top
                continue
            m = re.match(r"^(\s+)%s:\s*(.*)$" % re.escape(key), l)
            if inside and m:
                lines[i] = "%s%s: %s" % (m.group(1), key, v)
    return nl.join(lines) + (nl if text.endswith(("\n", "\r")) else "")


def reset_mamecfg(text, ports):
    """drop <port type="X"> ... </port> overrides (MAME's defaults apply again)"""
    for t in ports:
        text = re.sub(r'[ \t]*<port type="%s"[^>]*>.*?</port>[ \t]*\r?\n?' % re.escape(t), "", text, flags=re.S)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emulators", required=True)
    ap.add_argument("--catalog", default=os.path.join(os.path.dirname(HERE), "catalog", "emulator-settings.json"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cat = json.load(open(a.catalog, encoding="utf-8-sig"))
    runs = None   # asked for only when a file has to change (a normal start changes nothing: no 1-2 s process list)
    written, skipped = [], []
    for e in cat.get("settings", []):
        roots = set()
        for name in e.get("emulators", []):
            root = os.path.join(a.emulators, name)
            # names differing only in case (PPSSPP / ppsspp) are one folder on Windows
            if not os.path.isdir(root) or os.path.normcase(os.path.realpath(root)) in roots:
                continue
            roots.add(os.path.normcase(os.path.realpath(root)))
            real = os.path.realpath(root).lower()
            for pat in e.get("files", []):
                for p in glob.glob(os.path.join(root, pat)):
                    if not os.path.isfile(p):
                        continue
                    text, bom = read(p)
                    f = e.get("format")
                    if f == "ini":
                        new = set_ini(text, e["set"], e.get("section"))
                    elif f == "mameini":
                        new = set_mameini(text, {k.lower(): v for k, v in e["set"].items()}, e.get("onlyIfPresent", False))
                    elif f == "cfg":
                        new = set_cfg(text, e["set"])
                    elif f == "xml":
                        new = set_xml(text, e["set"])
                    elif f == "yaml2":
                        new = set_yaml2(text, e["set"])
                    elif f == "mamecfg-reset":
                        new = reset_mamecfg(text, e.get("reset", []))
                    else:
                        skipped.append("%s: unknown format %s" % (p, f)); continue
                    if new == text:
                        continue
                    if runs is None:
                        runs = running_programs()
                    if any(r.startswith(real + os.sep) or r.startswith(root.lower() + os.sep) for r in runs):
                        skipped.append("%s is running - left for the next start" % p); continue
                    if a.dry_run:
                        written.append("would set " + p); continue
                    if not os.path.exists(p + ".am-settings-bak"):
                        shutil.copy2(p, p + ".am-settings-bak")
                    data = new.encode("utf-8")
                    open(p, "wb").write((b"\xef\xbb\xbf" if bom else b"") + data)
                    written.append(p)
    for w in written + skipped:
        print("  " + w)
    print("emulator settings: %d file(s)%s" % (len(written), " (dry run)" if a.dry_run else ""))


if __name__ == "__main__":
    main()
