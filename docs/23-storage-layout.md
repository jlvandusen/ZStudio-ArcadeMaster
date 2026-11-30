# 23. Storage layout: one ArcadeMaster tree, links to what others own

James, 2026-11-27: "This format ... with the links to the folders for each emulator and rom is good", "when it does a
discovery of a new system first run it can then find all the stuff and do the same thing to each thus not effecting
another frontend etc.. or give the user option to move it all if wanted", "document them so we can combine them all
when time comes".

## The tree

Every ArcadeMaster launcher, list and config names paths in its own tree, never another frontend's:

| Path | What |
|---|---|
| `<root>\emulators\<emulator>` | each emulator a direct launcher uses (RetroArch, Cemu, PCSX2, TeknoParrot ...) |
| `<root>\library\roms\<system>` | each system's games (Move-ToLibrary filled most of it; the rest are links) |
| `<root>\bios`, `<root>\saves` | BIOS files and saves |
| `<root>\decorations` | bezel art (RetroBat's decoration sets) |
| `<root>\frontend\<build>` | the frontend (our RetroFE fork) and its own TeknoParrot install |
| `<root>\manifest` | generated data: discovery.json, search index, lights, `storage-map.json` |

`<root>` is `R:\ArcadeMaster` on ARCADE-PEDESTAL.

## Links first, moves when asked

Files another frontend owns (RetroBat on the pedestal) stay where they are. ArcadeMaster gets a **folder link**
(an NTFS junction: no admin rights, no extra space) at its own path. The other frontend keeps working unchanged.
ArcadeMaster's files point at the link, so a later move changes nothing for ArcadeMaster.

- `tools/Move-OffRetroBat.py` (dry run by default; `--apply`):
  - finds every RetroBat path that ArcadeMaster's launchers, lists, TeknoParrot profiles and manifest configs name;
  - links each folder into the tree;
  - rewrites ArcadeMaster's own files to the tree paths, with a backup of each.
- A folder that already exists in the tree with other content (`library\roms\teknoparrot`) gets one link per missing
  entry. Nothing that is already there is replaced.
- `--mode move` moves the real folders in their place: a rename on the same drive, which is instant. It also rewrites
  the configs inside the moved emulators. After that, RetroBat can be deleted.
- `--undo` removes the links, moves folders back and restores every backed-up file (`<root>\_off-retrobat\undo.json`).
- `--map` writes the record of every link:
  - `<root>\STORAGE.md` for people;
  - `<manifest>\storage-map.json` for tools.

## Drives that come, go or change letter (2026-11-29)

`tools/Update-Storage.ps1` keeps the tree's links right by itself. It runs when AmPanel sees a drive arrive, leave or
change letter, in the deferred half of the health check at every boot, after a game whose library link was broken,
and by hand (`-NoFix` only reports).

- **Links re-pointed:** a link whose folder is gone is pointed at the same folder on another drive letter
  (`R:\CP78\RetroBat\roms\model2` -> `S:\CP78\RetroBat\roms\model2`), or at where `storage-map.json` last saw it. Only
  the link is removed and made again; what it pointed at is never touched. Tested 2026-11-29 with a folder that moved
  from C: to E:.
- **New drives:** a drive not in `<manifest>\drives.json` (label + size) is looked over, two folders deep, for
  `roms` / `library\roms` / `emulators` folders (a RetroBat, a CoinOPS build, another cabinet's tree). Each system or
  emulator the tree does not have yet gets a link: `<root>\library\roms\<system>`, `<root>\emulators\<emulator>`
  (an emulator needs an .exe). Nothing already there is replaced. The first run on a cabinet only learns its drives.
  Tested with a test folder on E:; it also found the CoinOPS LEGENDS 4 build's 14 emulators there.
- **Record:** `storage-map.json` (now with `drives`, `broken` and `offers`) and `STORAGE.md` are written again
  whenever a link changed, and at least once a day.
- **Moves are offered, never done:** the map and System Health say how many linked folders sit on the tree's own drive
  (`Move-OffRetroBat.py --mode move`: an instant rename) and how many on other drives (a copy, when there is room).
- **Missing emulator:** a system whose emulator went with a drive is hidden from the menus, and comes back when the
  emulator is found again (`tools/lib/AmSystems.ps1`, `<manifest>\hidden-systems.json`).
- **System Health:** "Storage links" and "Systems without an emulator".

## Combining later

Each cabinet's `storage-map.json` lists every link and its real folder. To bring a cabinet's files together:
- **On the same drive:** `--mode move`.
- **On another drive:** copy each real folder, then replace its link with the copy.

The paths ArcadeMaster uses never change, so nothing else needs editing.

## Next (docs/BACKLOG 1a)

- **First run:** discovery, then link everything found, whatever frontend owns it. The wizard offers "keep links" or
  "move everything in".
- **Import:** point at a folder (an emulator, a system's games, one game). It is linked or moved in, and its list,
  launcher, art, lights and search entry are made.
