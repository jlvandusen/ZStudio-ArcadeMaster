# 24. Game packs: a list's games, art and emulator in one folder

James, 2026-11-30: "let's start making these into packs. So based on ROM set or tab or arcade type, etc., let's build a
pack that has all of its artwork and the ROMs and the emulator itself all packaged nicely so that our AM panels, aka
Arcade Master, can find it and import it." And: "I'm ok pointing to another drive just needs to be a single or maybe
two drives and using the dirlinks thus we can format the abandoned drives."

A pack is a plain folder. It can be moved, copied to the NAS, or put on another cabinet, and the frontend reads it in
place through folder links (docs/23). Once every list on a drive reads from packs on the combined drives, nothing points
at that drive any more and it can be formatted.

## Layout

```
<packs>\<list name>\
    pack.json          what the pack is (below)
    roms\              the games
    media\<type>\      every kind of art the list has: logo, cover, fanart, marquee, video, am_video,
                       am_controls, am_story, bezels ...
    system_artwork\    the list's own picture, logo, video, story
    launchers\         games with a launcher of their own
    playlists\         the list's playlists
    list\              settings.conf, info.conf, include / exclude.txt, launcher.conf (without the cabinet's
                       game hooks), meta.xml (the game info: names, years, makers, genres)
<packs>\_emulators\<emulator>\   each emulator once; a pack names the one it needs
```

There is one pack per frontend list: Sega Genesis, Naomi, TeknoParrot Racing Games and so on. Emulators sit beside
the packs rather than inside each one, because one RetroArch runs about 40 lists.

## pack.json

```json
{
  "format": 1, "id": "sega-genesis", "title": "Sega Genesis",
  "kind": "system",                       // system | arcade | pc-arcade | lightgun
  "list": { "name": "Sega Genesis", "extensions": ["zip", "md", "bin", "7z"],
            "manufacturer": "Sega", "year": "1988", "genre": "Console" },
  "games": 830,
  "bytes": { "games": 2090251625, "total": 10890880129 },
  "emulator": { "name": "retroarch", "exe": "retroarch.exe",
                "arguments": "-L cores\\genesis_plus_gx_libretro.dll \"%ITEM_FILEPATH%\"",
                "pack": "_emulators/retroarch" },
  "built": { "by": "DESKTOP-ARCADE", "at": "2026-11-30T07:46:19",
             "from": { "roms": "F:\\ArcadeMaster\\library\\roms\\megadrive", "list": "...", "launcher": "..." } }
}
```

## Making a pack: `tools/New-GamePack.py`

- Takes one list (`--list`, which can be given more than once) or `--all`, from the frontend's `collections\<list>`.
  Every link is followed.
- A file becomes a **hard link** when the pack is on the same drive (no extra space), or a copy otherwise.
- A file already in the pack is left alone, so a stopped run can simply be run again.
- Backups (`*.am-bak-*`) are left out.
- Nothing outside the pack is changed.
- `--apply` counts the files and bytes that arrived against what it set out to copy.
- Dry run by default. It says how much would be copied and whether the packs drive has room.

## Taking a pack in: `tools/Import-GamePack.py`

- **A list the cabinet doesn't have:** the import makes `collections\<list>` (settings and info copied) and links
  `roms`, `system_artwork` and each `medium_artwork\<type>` to the pack. It adds the launcher and the game info if
  they're missing.
- **A list the cabinet has:** only with `--repoint`. Its roms link and art folders are pointed at the pack. Whatever
  was there is renamed `<name>.am-bak-pack`, never deleted.
- **Emulator:** `emulators\<name>` is linked to `_emulators\<name>`, unless the frontend already has its own.
- **Record:** every change goes into `<manifest>\packs.json`. `--undo` removes the links and puts each renamed folder
  back.
- **After an import:** Tools > Rebuild Game Menus (or the next start) adds the list to the menus, with its hooks and
  lights.

Art written later (recorded game clips, fetched art) goes into the pack, because the art folders are links to it.

## First pack (2P stand-up, 2026-11-30)

Sega Genesis: 830 games, 7,065 files, 10.9 GB, plus RetroArch (1.7 GB, copied off the failing D:) in
`H:\ArcadeMaster\packs`. It was copied, since the games were on F:, and took 7 minutes. The 2P's Genesis list was
re-pointed at it (17 links), undone, then re-pointed again.

## Next

- **Combined drive(s):** James picks one or two drives from the storage survey. Then the packs are built list by list,
  each list is re-pointed, and the old copies stay until a check shows nothing points at their drive.
- **Discovery:** Update-Storage looks for `pack.json` on a new drive and offers the import.
- **BIOS:** the RetroArch `system` folder goes with the RetroArch emulator pack. A pack doesn't list its BIOS yet.
- **Transport:** zip or VHDX of a pack folder for the NAS (docs/04 section 3).
