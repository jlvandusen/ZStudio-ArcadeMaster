"""Keep the settings of catalog/emulator-tuning.json right in a cabinet's emulators (controls audit 2026-11-29).

Each entry names files, a kind and the values. Only what differs is changed; each changed file is backed up once per
run as <file>.tune-<time>.bak. A file that is missing is skipped, and so is a file whose emulator is running (it is
read at the emulator's start and some write it back on exit). Dry run unless --apply.

  python tools/Set-EmulatorTuning.py --retrofe R:/ArcadeMaster/frontend/LEGENDS-am
  python tools/Set-EmulatorTuning.py --retrofe R:/ArcadeMaster/frontend/LEGENDS-am --apply
"""
import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def running_names():
    try:
        out = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return set()
    names = set()
    for line in out.splitlines():
        m = re.match(r'"([^"]+)"', line)
        if m:
            names.add(os.path.splitext(m.group(1))[0].lower())
    return names


def expand(p, roots):
    for k, v in roots.items():
        p = p.replace('{' + k + '}', v)
    return os.path.normpath(p)


def read_text(f):
    with open(f, 'rb') as h:
        raw = h.read()
    bom = raw.startswith(b'\xef\xbb\xbf')
    text = raw[3:].decode('utf-8', errors='surrogateescape') if bom else raw.decode('utf-8', errors='surrogateescape')
    return text, bom


def write_text(f, text, bom):
    data = text.encode('utf-8', errors='surrogateescape')
    with open(f, 'wb') as h:
        h.write((b'\xef\xbb\xbf' if bom else b'') + data)


def set_mame_ini(text, values):
    """'key   value' lines; the value column is kept where it was."""
    changes = []
    lines = text.split('\n')
    seen = set()
    for i, line in enumerate(lines):
        m = re.match(r'^(\s*)([A-Za-z0-9_]+)(\s+)(.*?)(\r?)$', line)
        if not m or m.group(2) not in values:
            continue
        key = m.group(2)
        seen.add(key)
        if m.group(4).strip() != values[key]:
            changes.append(f'{key}: {m.group(4).strip()} -> {values[key]}')
            lines[i] = f'{m.group(1)}{key}{m.group(3)}{values[key]}{m.group(5)}'
    for key in values:
        if key not in seen:
            changes.append(f'{key}: (missing) -> {values[key]}')
            lines.append(f'{key:<26}{values[key]}')
    return '\n'.join(lines), changes


def set_retroarch(text, values):
    """'key = "value"' lines (RetroArch cfg and core options)."""
    changes = []
    lines = text.split('\n')
    seen = set()
    for i, line in enumerate(lines):
        m = re.match(r'^\s*([^\s=#]+)\s*=\s*"?(.*?)"?\s*(\r?)$', line)
        if not m or m.group(1) not in values:
            continue
        key = m.group(1)
        seen.add(key)
        if m.group(2) != values[key]:
            changes.append(f'{key}: {m.group(2)} -> {values[key]}')
            lines[i] = f'{key} = "{values[key]}"{m.group(3)}'
    eol = '\r' if lines and lines[0].endswith('\r') else ''
    if lines and lines[-1] == '':
        lines.pop()
        tail = ['']
    else:
        tail = []
    for key in values:
        if key not in seen:
            changes.append(f'{key}: (missing) -> {values[key]}')
            lines.append(f'{key} = "{values[key]}"{eol}')
    return '\n'.join(lines + tail), changes


def retroarch_values(src, players):
    text, _ = read_text(src)
    out = {}
    for line in text.splitlines():
        m = re.match(r'^\s*(input_player(\d)_[a-z0-9_]+)\s*=\s*"(.*)"\s*$', line)
        if m and int(m.group(2)) in players:
            out[m.group(1)] = m.group(3)
    return out


def set_xml_text(text, values):
    changes = []
    for tag, val in values.items():
        def sub(m):
            if m.group(2) != val:
                changes.append(f'{tag}: {m.group(2)} -> {val}')
            return f'{m.group(1)}{val}{m.group(3)}'
        text = re.sub(rf'(<{tag}>)([^<]*)(</{tag}>)', sub, text)
    return text, changes


def set_mame_ports(text, values):
    root = ET.fromstring(text)
    inp = root.find("./system[@name='default']/input")
    if inp is None:
        sysn = root.find("./system[@name='default']")
        if sysn is None:
            sysn = ET.SubElement(root, 'system', {'name': 'default'})
        inp = ET.SubElement(sysn, 'input')
    changes = []
    for ptype, seq in values.items():
        port = inp.find(f"./port[@type='{ptype}']")
        if port is None:
            port = ET.SubElement(inp, 'port', {'type': ptype})
        ns = port.find("./newseq[@type='standard']")
        old = ' '.join((ns.text or '').split()) if ns is not None else '(default)'
        if old != seq:
            if ns is None:
                ns = ET.SubElement(port, 'newseq', {'type': 'standard'})
            ns.text = seq
            changes.append(f'{ptype}: {old} -> {seq}')
    if not changes:
        return text, changes
    ET.indent(root, space='    ')
    return '<?xml version="1.0"?>\n<!-- This file is autogenerated; comments and unknown tags will be stripped -->\n' + \
        ET.tostring(root, encoding='unicode') + '\n', changes


def set_m2_input(path, e):
    """Model 2 CFG\\<rom>.input: one little-endian DWORD per control slot (the game's slot order), then a 2-DWORD
    trailer. 'codes' = the slot's code (DirectInput scan code for a key), null = keep; 'ifEmpty' = codes used only
    where the slot holds 0 (nothing bound)."""
    raw = bytearray(open(path, 'rb').read())
    n = len(e['codes'])
    if len(raw) != (n + 2) * 4:
        return None, [f'{len(raw) // 4 - 2} slots, not {n} - left alone']
    changes = []
    for i, want in enumerate(e['codes']):
        cur = struct.unpack_from('<I', raw, i * 4)[0]
        if want is None:
            want = e.get('ifEmpty', [None] * n)[i] if cur == 0 else None
        if want is not None and cur != want:
            struct.pack_into('<I', raw, i * 4, want)
            changes.append(f'slot {i + 1} ({e["slotNames"][i]}): {cur:#x} -> {want:#x}')
    return bytes(raw), changes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--retrofe', required=True)
    ap.add_argument('--catalog', default=os.path.join(REPO, 'catalog', 'emulator-tuning.json'))
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    fe = os.path.abspath(a.retrofe)
    roots = {'frontend': fe, 'am': os.path.dirname(os.path.dirname(fe)),
             'retrobat': os.path.join(os.path.splitdrive(fe)[0] + os.sep, 'RetroBat')}
    cat = json.load(open(a.catalog, encoding='utf-8'))
    run = running_names()
    stamp = time.strftime('%Y%m%d-%H%M%S')
    backed = set()
    total = 0
    for e in cat['entries']:
        busy = [n for n in e.get('running', []) if n.lower() in run]
        values = dict(e.get('set', {}))
        if e['kind'] == 'retroarch-copy':
            src = expand(e['from'], roots)
            if not os.path.isfile(src):
                print(f'- {e["why"]}: no {src}, skipped')
                continue
            values = {**retroarch_values(src, set(e['players'])), **values}
        files = [expand(p, roots) for p in e['files']]
        if e.get('games'):
            files = [f.replace('{game}', g) for f in files for g in e['games']]
        for f in files:
            if not os.path.isfile(f):
                continue
            if busy:
                print(f'- {f}: {"/".join(busy)} is running, left alone')
                continue
            if e['kind'] == 'm2-input':
                data, changes = set_m2_input(f, e)
                if data is None:
                    print(f'- {f}: {changes[0]}')
                    continue
                if not changes:
                    continue
                total += len(changes)
                print(f'{"SET" if a.apply else "WOULD SET"} {f}  ({e["why"]})')
                for c in changes:
                    print(f'    {c}')
                if a.apply:
                    if f not in backed:
                        shutil.copy2(f, f'{f}.tune-{stamp}.bak')
                        backed.add(f)
                    with open(f, 'wb') as h:
                        h.write(data)
                continue
            text, bom = read_text(f)
            fn = {'mame-ini': set_mame_ini, 'retroarch-cfg': set_retroarch, 'retroarch-copy': set_retroarch,
                  'xml-text': set_xml_text, 'mame-ports': set_mame_ports}[e['kind']]
            new, changes = fn(text, values)
            if not changes:
                continue
            total += len(changes)
            print(f'{"SET" if a.apply else "WOULD SET"} {f}  ({e["why"]})')
            for c in changes:
                print(f'    {c}')
            if a.apply:
                if f not in backed:
                    shutil.copy2(f, f'{f}.tune-{stamp}.bak')
                    backed.add(f)
                write_text(f, new, bom)
    print(f'emulator tuning: {total} setting(s) {"changed" if a.apply else "to change (dry run; --apply writes)"}')


if __name__ == '__main__':
    sys.exit(main())
