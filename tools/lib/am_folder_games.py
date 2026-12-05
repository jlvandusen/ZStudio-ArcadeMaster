r"""Folder games: systems whose games are folders, not files (PlayStation 3: <Game>\PS3_GAME\USRDIR\EBOOT.BIN).

The frontend (RetroFE) only lists FILES: CollectionInfoBuilder::ImportRomDirectory adds a file of the list folder whose
name ends in one of list.extensions, and goes into sub folders only with list.romHierarchy (then it lists the files in
them, which for a PS3 game would be "EBOOT"). A folder is never an item. So a folder system's list names its games in
the list's include.txt (one folder name per line) with list.includeMissingItems = true: RetroFE then shows every
name in include.txt as an item, file or no file (CollectionInfoBuilder::ImportDirectory, the same way More Arcade
Boards lists its sets). The launcher gets the folder as %ITEM_DIRECTORY%%ITEM_NAME% (the list folder with its
separator, then the name). The list makers (tools/New-ListsFromDiscovery.py, tools/New-DirectLaunchers.py) write
include.txt again on every Rebuild Game Menus, so a game copied into the folder shows up.
"""
import os
import re

# system -> the boot file inside a game folder, first match wins (disc games, then a PSN-style folder)
FOLDER_GAMES = {
    "ps3": (os.path.join("PS3_GAME", "USRDIR", "EBOOT.BIN"), os.path.join("USRDIR", "EBOOT.BIN")),
}
# RetroBat / ES-DE name a PS3 game folder "<Game>.ps3": the menu shows "<Game>", the launcher helper tries both
SUFFIX = {"ps3": ".ps3"}
# list.extensions must not be empty (RetroFE's launcher stops with "No file extensions configured")
EXTENSIONS = {"ps3": "ps3"}


def is_folder_system(system):
    return (system or "").lower() in FOLDER_GAMES


def boot_file(game_dir, system):
    """the boot file of one game folder, or None"""
    for rel in FOLDER_GAMES.get((system or "").lower(), ()):
        p = os.path.join(game_dir, rel)
        if os.path.isfile(p):
            return p
    return None


def game_names(folder, system):
    """the menu names of the game folders in a list folder (sorted; a "<Game>.ps3" folder is "<Game>")"""
    system = (system or "").lower()
    try:
        entries = os.listdir(folder)
    except OSError:
        return []
    suf = SUFFIX.get(system, "")
    names = set()
    for d in entries:
        if not os.path.isdir(os.path.join(folder, d)) or not boot_file(os.path.join(folder, d), system):
            continue
        if "#" in d:
            continue        # RetroFE reads '#' in include.txt as a comment: such a name cannot be listed
        names.add(d[:-len(suf)] if suf and d.lower().endswith(suf) else d)
    return sorted(names, key=str.lower)


def write_include(col_dir, folder, system, dry_run=False):
    """collections\\<list>\\include.txt = the game folders of the list folder. Returns (names, changed)."""
    names = game_names(folder, system)
    p = os.path.join(col_dir, "include.txt")
    text = "\r\n".join(names) + ("\r\n" if names else "")
    try:
        old = open(p, encoding="latin-1", newline="").read()
    except OSError:
        old = None
    if old == text:
        return names, False
    if not dry_run:
        os.makedirs(col_dir, exist_ok=True)
        with open(p, "w", encoding="latin-1", errors="replace", newline="") as f:
            f.write(text)
    return names, True


def settings_for_folders(text, system):
    """a list's settings.conf text with list.includeMissingItems = true (and list.extensions set if empty)"""
    if re.search(r"^[ \t]*list\.includeMissingItems[ \t]*=", text, re.M):
        text = re.sub(r"^([ \t]*list\.includeMissingItems[ \t]*=[ \t]*)[^\r\n]*", r"\g<1>true", text, count=1, flags=re.M)
    else:
        text = text.rstrip("\r\n") + "\nlist.includeMissingItems = true\n"
    ext = EXTENSIONS.get((system or "").lower(), "")
    m = re.search(r"^[ \t]*list\.extensions[ \t]*=([^\r\n]*)", text, re.M)
    if ext and (not m or not m.group(1).strip()):
        if m:
            text = text[:m.start()] + "list.extensions = %s" % ext + text[m.end():]
        else:
            text = text.rstrip("\r\n") + "\nlist.extensions = %s\n" % ext
    return text
