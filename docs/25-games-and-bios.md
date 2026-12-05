# 25. Games and BIOS: where everything goes

James, 2026-12-04: "provide staging for all games, with a robust guide on where to place games and BIOS".

This page is for the person setting up a cabinet. It says where each system's games go, which BIOS files each one
needs, how to check them, and what to run afterwards. `<root>` is the ArcadeMaster folder (`C:\ArcadeMaster` on a new
install, `R:\ArcadeMaster` on the pedestal).

Everything here comes from one list, **`catalog\staging.json`**. The tools, the folder READMEs and the guide page are
all made from it, so they always agree.

## The folders

| Folder | What goes there |
|---|---|
| `<root>\library\roms\<system>` | The games. There is one folder per system (the table at the end). Each folder has a `_README.txt` that says what it takes. |
| `<root>\bios` | BIOS, firmware and keys, named exactly as in the table. RetroArch reads this folder directly. The other emulators get their copies from it. |
| `<root>\bios\BIOS-CHECKLIST.txt` | Every BIOS file, with its MD5, whether it is needed, and where it ends up. |
| `<root>\saves` | Game saves. `saves\xbox` holds the Xbox hard disk image. |
| `<root>\emulators` | The emulators. Set up this PC downloads them; you do not put files here. |
| `<root>\GAMES-AND-BIOS.html` | This guide for this cabinet, with its real paths. |

The folder names are the ones the pedestal's lists already use. Do not rename them: the lists, launchers and art
point at these names. A few look unusual: `lynx` (not atarilynx), `n3ds`, `wonderswan` / `wonderswancolor`,
`mame-more` (More Arcade Boards), `amiga500`, `msx1`.

## Making the folders: New-GameStaging

```
powershell -ExecutionPolicy Bypass -File <root>\repo\tools\New-GameStaging.ps1 -Root <root> [-BiosFrom <BIOS kit>]
```

- It makes `library\roms\<system>` for every system, each with its `_README.txt`. The README gives the file types, an
  example file name, the emulator and the BIOS that system needs.
- It makes `bios` (with its subfolders `dc`, `neocd`, `switch\firmware`, `wiiu`, `3ds`), `bios\BIOS-CHECKLIST.txt`,
  `saves\xbox` and `GAMES-AND-BIOS.html`.
- **`-BiosFrom <kit>`** fills `bios` and `saves\xbox` from a BIOS kit (below). It copies only files that are not
  there yet.
- **Safe to run again.** It never changes or deletes a file that is not its own:
  - Its own files (the READMEs, the checklist and the guide) carry a "made by New-GameStaging" line. They are
    rewritten only when the list changes.
  - A file with the same name but without that line is left alone.
  - A second run on the same root reports "0 written, 60 unchanged".

## Bringing games in: three ways

1. **Copy them in.**
   - Put each system's games in its folder, for example
     `<root>\library\roms\snes\Super Mario World (USA).sfc`.
   - Keep arcade set names (`sf2.zip`, `daytona.zip`) exactly as they are: the emulator finds a game by its set name.
   - **Multi-disc games** (PlayStation, Saturn, Dreamcast, PC Engine CD, Neo Geo CD, Amiga, C64, MSX, Amstrad):
     keep the discs in the folder and add one `<game>.m3u`. It is a text file with the disc file names, one per line,
     so the list shows the game once.
2. **Import a game pack.** A pack is a list's games, art and emulator in one folder (docs/24-game-packs.md). Run it as
   a dry run first, then with `--apply`:
   ```
   python <root>\repo\tools\Import-GamePack.py --pack "<packs>\Sega Genesis" --retrofe <root>\frontend\<build> --manifest <root>\manifest --apply
   ```
   - `--packs <folder>` takes every pack in a folder.
   - `--repoint` points a list you already have at the pack.
   - `--undo` takes the pack back out.
3. **Point at a collection on another drive.** Nothing is copied: the folders are linked in.
   - On the PC: tray icon > **Import a folder...**. On the cabinet: Tools > **Import Games**.
   - Pick one system's games, a folder of system folders, or another frontend's install.
   - From a command line:
     ```
     powershell -ExecutionPolicy Bypass -File <root>\repo\tools\Invoke-FirstRun.ps1 -RetroFE <root>\frontend\<build> -ManifestDir <root>\manifest -ImportFolder "<drive>:\Games\snes" -ImportSystem snes -Apply
     ```
   - The links keep working when a drive changes letter. `tools\Update-Storage.ps1` repairs them by itself at every
     start (docs/23-storage-layout.md).

## After adding games

Make the lists, launchers, art, controls and lights with **Set up this PC** (tray icon > Set up this PC... > 2. SET IT
UP). That button runs:

```
powershell -ExecutionPolicy Bypass -File <root>\repo\tools\Invoke-FirstRun.ps1 -RetroFE <root>\frontend\<build> -ManifestDir <root>\manifest -Apply
```

- It finds the new games and makes a list for each new system.
- It sets up direct launchers, the panel's keys in every emulator, the art (`Update-CabinetContent.ps1 -Force`) and the
  lights.
- Add `-NoEmulatorDownloads` to skip the emulator downloads.
- It is safe to run again, and your settings stay. Restart the frontend afterwards.

## BIOS

### Check them: Test-Bios

```
powershell -ExecutionPolicy Bypass -File <root>\repo\tools\Test-Bios.ps1 -Root <root> [-ManifestDir <manifest>] [-All] [-Json] [-Strict]
```

It checks every BIOS, firmware and key file by MD5 against the standard known-good dumps: libretro's `System.dat` and
Batocera's BIOS list. Then it says per system:

| State | Meaning |
|---|---|
| **ready** | Every needed file is there and matches a known-good dump, or the system needs none. |
| **unverified** | The file is there, but it is a zip or dump whose hash is not on the list (another MAME version, for example). It may still work. |
| **wrong** | A needed file is there but matches no known-good dump. Replace it. |
| **missing** | A needed file is not there. |

- Each line names the lists a missing file affects and how many games they hold.
- **Where it looks:** in `<root>\bios` first, then where an emulator keeps its own copy (`emulators\pcsx2\bios`,
  `emulators\<yuzu>\user\keys`, `emulators\cemu\portable\keys.txt` ...).
- **The report** for the installer and AmPanel goes to `<manifest>\bios-report.json` (default `<root>\manifest`). Its
  `text` field is the one-line summary.
- **Exit code:** 0, because a missing BIOS is information, not a failure. With `-Strict` it exits 1 when a system that
  has games is not ready.
- **Keys and firmware** (Switch keys and firmware, Wii U `keys.txt`, 3DS `aes_keys.txt`, `PS3UPDAT.PUP`, the Xbox hard
  disk) have no standard hash. For these it only checks that the file is there.
- **No MD5 here is made up.** Every one comes from those two lists. A file with no standard hash is checked for being
  there, never against a guessed value.

### Give the emulators their copies: Set-EmulatorBios

```
powershell -ExecutionPolicy Bypass -File <root>\repo\tools\Set-EmulatorBios.ps1 -Root <root> -Apply
```

Set up this PC runs this step too. A copy is a hard link when the emulator is on the same drive (no extra space), or
a plain copy otherwise. It never replaces a file that is already there.

| Emulator | Gets |
|---|---|
| RetroArch | nothing to copy: its `system_directory` is `<root>\bios` |
| Flycast | `bios\dc\*` (dc_boot.bin, naomi.zip, awbios.zip ...) into `emulators\flycast\data` |
| PCSX2 | every PS2 BIOS (and its .MEC / .NVM) from `bios` or `bios\pcsx2\bios` into `emulators\pcsx2\bios` |
| DuckStation | the 512 KB PS1 BIOS files into `emulators\duckstation\bios` |
| Mesen 2 | syscard3.pce, gecard.pce, gba_bios.bin, bios.col, disksys.rom into `emulators\mesen2\Firmware` |
| xemu | `xemu.toml`: bootrom, flash, hard disk, EEPROM and screenshots, all pointed into `<root>`. A path that is missing or points outside `<root>` (a RetroBat folder) is rewritten, so a fresh cabinet needs nothing from RetroBat. |
| RPCS3 | `bios\PS3UPDAT.PUP`, installed into `dev_flash` by RPCS3 itself |
| yuzu / Eden / Citron | `bios\switch\prod.keys` and `title.keys` into `user\keys`, `bios\switch\firmware\*` into `user\nand\system\Contents\registered` |
| Ryujinx | the Switch keys into `portable\system` (when it runs portable). Install the firmware from its Tools menu. |
| Cemu | `bios\wiiu\keys.txt` into `portable\keys.txt` (or beside Cemu.exe) |
| Azahar / Citra | `bios\3ds\aes_keys.txt` into `user\sysdata` |

The per-emulator copies come from `place` entries in `catalog\staging.json`. A new emulator that needs a file only
needs a new entry there.

### The BIOS kit (your own cabinets)

`tools\Export-BiosKit.ps1` copies a working cabinet's checked BIOS files into a kit folder in the same layout
(`bios\...`, `saves\xbox\...`). It also writes `kit-manifest.json` (every file's size and MD5) and a README.

```
powershell -ExecutionPolicy Bypass -File <root>\repo\tools\Export-BiosKit.ps1 -Root <working cabinet root> -KitDir <kit folder> -Apply
```

- **What it takes:** only files that check out (a known-good hash, a file with no standard hash, or a zip from another
  MAME version). A wrong dump is left out and named.
- **Where it takes them from:** `<root>\bios` first, else an emulator's own copy. Its source is only read.
- **The kit is never overwritten:** a file already in the kit is left as it is.

A new cabinet then needs just:

```
New-GameStaging.ps1 -Root <root> -BiosFrom <kit folder>
Set-EmulatorBios.ps1 -Root <root> -Apply
Test-Bios.ps1 -Root <root>
```

James's kit is `Z:\ArcadeMaster\installer\bios-kit` on the NAS. It was made from the pedestal on 2026-12-04: 605
files, 849 MB.
- **Left out:** the pedestal's `bios\scph1001.bin`. It matches no known PS1 dump (md5 dc2b9bf8...). The other six PS1
  BIOS files are good.
- **Replaced:** the pedestal's `bios\dc\naomi.zip` is not on the known-good list. The kit holds the pedestal's other
  copy, `bios\naomi.zip`, which matches Batocera's list, as `bios\dc\naomi.zip`.

BIOS files are copyrighted. The kit is only for the owner's own cabinets: never share, upload or download BIOS files.

### Notes per system

- **MAME (More Arcade Boards):** romsets must match MAME 0.289. A set's BIOS (`neogeo.zip`, `naomi.zip`, `pgm.zip`
  ...) goes in the same games folder.
- **FinalBurn Neo:** sets must match the core's list. Neo Geo games need `neogeo.zip`, in `bios` or beside the games.
- **NAOMI / Atomiswave:** MAME-style sets. GD-ROM games need their `.chd` in a folder named after the set.
- **Switch:** needs `prod.keys` and the firmware from your own console. Put them in `bios\switch\prod.keys` and
  `bios\switch\firmware\` (the .nca files). Updates and DLC are installed in the emulator.
- **Wii U:** `.wua` (or a folder with `code\*.rpx`) runs as it is. `.wud` / `.wux` disc images need `bios\wiiu\keys.txt`.
- **Xbox:** xemu plays XISO images (made with extract-xiso). It needs `mcpx_1.0.bin`, `Complex_4627.bin` and a
  formatted hard disk image, `saves\xbox\xbox_hdd.qcow2`. xemu's site offers a blank one.
- **PS2:** any real PS2 BIOS dump (4 MB) works. PCSX2 lets you pick one when several are there.
- **PS3:** `bios\PS3UPDAT.PUP` (Sony's system software update). RPCS3 installs it.
- **Sega CD:** the list takes `.chd` only. Convert `.cue` / `.bin` with chdman.
- **PC Engine CD:** Mesen 2 opens `.cue` only; `.chd` games run on RetroArch.

## Every system

58 systems: the pedestal's 57 game lists, plus PS3, which has an emulator but no list yet. "needed" means the system
does not start without it.

| System | Folder | File types | Emulator | BIOS (in `<root>\bios`) |
|---|---|---|---|---|
| FinalBurn Neo arcade | `fbneo` | fba zip chd 7z bin | RetroArch (fbneo core) | optional: `neogeo.zip` |
| More Arcade Boards (MAME 0.289) | `mame-more` | zip | MAME 0.289 | none |
| Sammy Atomiswave | `atomiswave` | bin lst zip 7z | RetroArch (flycast core) | **needed**: `dc\awbios.zip` |
| Sega Model 2 | `model2` | zip | Model 2 Emulator 1.1a | none |
| Sega Model 3 | `model3` | zip | Supermodel | none |
| Sega NAOMI | `naomi` | bin dat lst zip 7z | RetroArch (flycast core) | **needed**: `dc\naomi.zip` |
| TeknoParrot (PC-based arcade) | `teknoparrot` | xml | TeknoParrot | none |
| Atari 2600 | `atari2600` | 7z a26 bin gz rom zip | RetroArch (stella core) | none |
| Atari 5200 | `atari5200` | rom xfd atr atx cdm cas bin a52 xex zip 7z | RetroArch (a5200 core) | **needed**: `5200.rom` |
| Atari 7800 | `atari7800` | a78 bin zip 7z | RetroArch (prosystem core) | optional: `7800 BIOS (U).rom`, `7800 BIOS (E).rom` |
| Atari 800 / XL / XE | `atari800` | rom xfd atr atx cdm cas bin a52 xex zip 7z | RetroArch (atari800 core) | **needed**: `ATARIXL.ROM`, `ATARIBAS.ROM`, `ATARIOSA.ROM`, `ATARIOSB.ROM` |
| Atari Jaguar | `jaguar` | zip 7z cue cdi j64 jag rom abs cof bin prg squashfs | RetroArch (virtualjaguar core) | none |
| Atari Jaguar CD | `jaguarcd` | cue cdi zip 7z squashfs | BigPEmu | none |
| Atari Lynx | `lynx` | lnx zip o 7z | RetroArch (handy core) | **needed**: `lynxboot.img` |
| Amstrad CPC | `amstradcpc` | dsk kcr sna tap cdt voc m3u zip 7z | RetroArch (cap32 core) | none |
| Commodore 64 | `c64` | crt d64 g64 nib prg t64 m3u zip 7z | RetroArch (vice_x64sc core) | none |
| Commodore Amiga | `amiga500` | adf uae ipf dms adz lha rp9 hdf m3u zip 7z | RetroArch (puae core) | **needed**: `kick34005.A500`<br>optional: `kick37175.A500`, `kick40068.A1200` |
| MSX | `msx1` | zip 7z rom ri mx1 mx2 col dsk cas wav ogv sg sc m3u | RetroArch (bluemsx core) | **needed**: `Machines\`, `Databases\` |
| MSX2 | `msx2` | zip 7z rom ri mx1 mx2 col dsk cas wav ogv sg sc m3u | RetroArch (bluemsx core) | **needed**: `Machines\`, `Databases\` |
| Sinclair ZX Spectrum | `zxspectrum` | tzx tap z80 rzx scl trd zip 7z | RetroArch (fuse core) | none |
| Microsoft Xbox | `xbox` | xbe iso | xemu | **needed**: `mcpx_1.0.bin`, `Complex_4627.bin`<br>**needed**: `..\saves\xbox\xbox_hdd.qcow2`<br>optional: `..\saves\xbox\eeprom.bin` |
| Microsoft Xbox 360 | `xbox360` | iso xex xcp zar m3u xbox360 | Xenia-Edge | none |
| NEC PC Engine / TurboGrafx-16 | `pcengine` | pce bin zip 7z wad squashfs | RetroArch (mednafen_pce_fast core) | none |
| NEC PC Engine CD / TurboGrafx-CD | `pcenginecd` | pce cue ccd iso cso img bin chd m3u zip 7z squashfs | RetroArch (mednafen_pce_fast core) | **needed**: `syscard3.pce`<br>optional: `gexpress.pce` |
| NEC SuperGrafx | `supergrafx` | pce zip 7z fba | RetroArch (mednafen_pce core) | none |
| Nintendo 3DS | `n3ds` | 3ds 3dsx elf axf cci cxi app m3u zip 7z squashfs | Azahar / Citra | optional: `3ds\aes_keys.txt` |
| Nintendo 64 | `n64` | v64 z64 n64 wad zip 7z | RetroArch (mupen64plus_next core) | none |
| Nintendo DS | `nds` | nds bin zip 7z | RetroArch (melonds core) | optional: `bios7.bin`, `bios9.bin`, `firmware.bin` |
| Nintendo Entertainment System / Famicom | `nes` | fds nes wad zip 7z | RetroArch (mesen core) | optional: `disksys.rom` |
| Nintendo Game Boy | `gb` | gb zip 7z | RetroArch (gambatte core) | optional: `gb_bios.bin` |
| Nintendo Game Boy Advance | `gba` | gba zip 7z | RetroArch (mgba core) | optional: `gba_bios.bin` |
| Nintendo Game Boy Color | `gbc` | gbc zip 7z | RetroArch (gambatte core) | optional: `gbc_bios.bin` |
| Nintendo GameCube | `gamecube` | dol gcz iso ciso wbfs wad rvz wia m3u zip 7z squashfs | Dolphin | none |
| Nintendo Switch | `switch` | nso nro nca xci nsp kip | yuzu / Eden / Citron | **needed**: `switch\prod.keys`<br>optional: `switch\title.keys`<br>**needed**: `switch\firmware\` |
| Nintendo Wii | `wii` | gcz iso ciso dol wbfs wad rvz wia zip 7z squashfs | Dolphin | none |
| Nintendo Wii U | `wiiu` | iso rpx wud wux wua m3u | Cemu | optional: `wiiu\keys.txt` |
| Super Nintendo | `snes` | smc fig sfc gd3 gd7 dx2 bsx swc rom wad zip 7z | RetroArch (snes9x core) | none |
| 3DO Interactive Multiplayer | `3do` | cue iso chd | RetroArch (opera core) | **needed**: `panafz10.bin` or `panafz1.bin` or `goldstar.bin` |
| Bandai WonderSwan | `wonderswan` | zip | RetroArch (mednafen_wswan core) | none |
| Bandai WonderSwan Color | `wonderswancolor` | zip | RetroArch (mednafen_wswan core) | none |
| ColecoVision | `colecovision` | rom ri mx1 mx2 col dsk cas sg sc m3u zip 7z | RetroArch (gearcoleco core) | **needed**: `colecovision.rom` |
| Ports (games built as RetroArch cores) | `ports` | libretro | RetroArch (one core per game) | none |
| SNK Neo Geo | `neogeo` | zip wad neo 7z | RetroArch (fbneo core) | **needed**: `neogeo.zip` |
| SNK Neo Geo CD | `neogeocd` | m3u cue iso cso chd zip 7z | RetroArch (neocd core) | **needed**: `neocdz.zip` or `neocd\neocd_z.rom` or `neocd\neocd_sz.rom` or 8 more |
| SNK Neo Geo Pocket | `ngp` | ngp ngc zip 7z | RetroArch (mednafen_ngp core) | none |
| SNK Neo Geo Pocket Color | `ngpc` | ngp ngc zip 7z | RetroArch (mednafen_ngp core) | none |
| Sega 32X | `sega32x` | 32x smd bin md zip 7z | RetroArch (picodrive core) | optional: `32X_G_BIOS.BIN`, `32X_M_BIOS.BIN`, `32X_S_BIOS.BIN` |
| Sega CD / Mega CD | `segacd` | chd | RetroArch (genesis_plus_gx core) | **needed**: `bios_CD_U.bin` or `bios_CD_E.bin` or `bios_CD_J.bin` |
| Sega Dreamcast | `dreamcast` | mds mdf cue cdi gdi chd m3u | RetroArch (flycast core) | **needed**: `dc\dc_boot.bin`<br>optional: `dc\dc_flash.bin` |
| Sega Game Gear | `gamegear` | gg bin zip 7z | RetroArch (genesis_plus_gx core) | optional: `bios.gg` |
| Sega Genesis / Mega Drive | `megadrive` | 68k sgd smd bin gen md sg wad zip 7z | RetroArch (genesis_plus_gx core) | none |
| Sega Master System | `mastersystem` | bin sms wad zip 7z | RetroArch (genesis_plus_gx core) | optional: `bios_U.sms`, `bios_E.sms`, `bios_J.sms` |
| Sega SG-1000 | `sg1000` | sms gg sg bin rom zip 7z | RetroArch (genesis_plus_gx core) | none |
| Sega Saturn | `saturn` | zip cue toc m3u ccd chd iso cso mds squashfs | RetroArch (mednafen_saturn core) | **needed**: `mpr-17933.bin` or `sega_101.bin` or `saturn_bios.bin`<br>optional: `mpr-18811-mx.ic1`, `mpr-19367-mx.ic1` |
| Sony PSP | `psp` | iso cso pbp elf prx chd zip 7z squashfs | PPSSPP | none |
| Sony PlayStation | `psx` | cue img mdf pbp toc cbn m3u ccd chd zip 7z iso cso squashfs | RetroArch (swanstation core) | **needed**: `scph5501.bin` or `scph1001.bin` or `scph7001.bin` or 14 more |
| Sony PlayStation 2 | `ps2` | iso cso bin mdf gz chd m3u zip 7z squashfs | PCSX2 | **needed**: any PS2 BIOS (4 MB) |
| Sony PlayStation 3 | `ps3` | iso pkg m3u | RPCS3 | **needed**: `PS3UPDAT.PUP` |

Lists that come with the frontend build itself are not staged here: Arcades and Fight (the frontend's own MAME 0.196
in `emulators\mame\roms`), Laser Disc, Pinball FX3, Doom II and Amiga (Pipmick).

## For developers

- **`catalog\staging.json`:**
  - `systems[]`: folder, name, maker, launcher, emulator, alternatives, extensions, m3u, bios (group ids), example,
    note, lists.
  - `bios{}`: groups with `title`, `need` (required / optional) and `rule` (all / any), and `files[]`.
  - Each file has `path` (relative to `<root>`), `kind` (file / folder / match), `md5[]` (each with its source) and
    `check`. `check` is either `present` (no standard hash) or `md5-or-present` (a zip or dump that varies).
  - Also on each file: `also` (other places it may already be, `*` allowed), `to` (where it ends up, for people) and
    `place` (what Set-EmulatorBios copies where).
- **`tools\lib\AmStaging.ps1`:** the shared functions: `Get-AmStaging`, `Test-AmBiosFile`, `Test-AmBiosGroup`,
  `Test-AmBiosSystem`.
- **Adding a system:**
  - Add it to `systems` with the folder name its list uses (`launchers.windows\AM_DL_<id>` and New-DirectLaunchers).
  - Add its BIOS group, with hashes taken from System.dat or Batocera's list only.
  - Run New-GameStaging again.
