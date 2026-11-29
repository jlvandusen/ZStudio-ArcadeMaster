# Licence and Credits

What licence ArcadeMaster is under, what it ships and what it does not, and who it thanks.

## Licence

ArcadeMaster is free software under the **GNU General Public License v3.0**
([LICENSE](https://github.com/jlvandusen/ZStudio-ArcadeMaster/blob/main/LICENSE)). The licence is inherited from
RetroFE, which the frontend is built on.

- **Source:** https://github.com/jlvandusen/ZStudio-ArcadeMaster
- **The frontend:** our fork of RetroFE, https://github.com/jlvandusen/ZStudio-retrofe (GPL-3.0)

## What a release contains

Our code, tools, layouts and our own art. **Never ROMs, BIOS files, emulator builds or game art** (logos, videos, box
art): ArcadeMaster finds those on your own PC and draws its menus and cards from them.

## Third-party parts

| Part | Notes |
|---|---|
| RetroFE (CoinOPS build) | The frontend's base. GPL-3.0. |
| Ultimarc SDK DLLs (`PacDrive32.dll`, `UltraStik32.dll`) | The drivers' published interface; copied from the cabinet's own install, not shipped in the repo. |
| LEDBlinky | Not used at run time when AmPanel drives the lights. Its documented command line and config files are read; it is never disassembled. |
| hidapi 0.16.0 | Used by the Stream Deck helper, under its BSD licence. |
| OpenSans | Apache-2.0. |
| GStreamer | The frontend's video runtime. |

The Real Z Studios logo is the studio's own mark.

## Credits

Thanks to the **RetroFE** and **CoinOPS** teams, whose work ArcadeMaster builds on, and to the authors of every
emulator it runs. Made by **The Real Z Studios**.
