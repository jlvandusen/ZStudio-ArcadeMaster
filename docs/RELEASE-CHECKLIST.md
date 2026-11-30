# Release checklist (the release gate)

James, 2026-11-29: "lets marathon a complete performance improvements, total polish and complete updates to ensure the
system is ready for release". A release is published only when every line below is ticked for the commit being
released. The Surface (JLVANDUSEN-SURF) keeps the live status in `Z:\ArcadeMaster\reports\release-ready\GATE.md`.

## 1. Both cabinets have James's six requirements

Each is checked on the 4-player pedestal **and** the 2-player stand-up. The proof is a note in that cabinet's
`Z:\ArcadeMaster\reports\release-ready\<MACHINE>.md`.

| | Requirement | Done when |
|---|---|---|
| A | Add games and emulators | Import Games on a folder or pack on any drive puts each game in the right menus, with art, controls card and launcher, without a restart. A newly installed emulator's systems appear. |
| B | One central library, automatic links | Games and emulators on other drives are linked into `<root>\library` and `<root>\emulators` automatically, with any drive letters, recorded in `storage-map.json`. Moves are only ever offered. |
| C | A game in every menu it belongs to | Device menus (Rollerball, Spinner, Twin stick, Flight stick, Wheel, Light gun) and genre menus exist, and show only with the device. A bowling game appears under Rollerball + Arcade + Sports. |
| D | Self-healing | Broken links, moved games' emulator profiles, missing art and cards are repaired at start, update and after a game. A missing emulator hides its system instead of crashing. Every repair shows in System Health. |
| E | Idle art fill | In attract mode a game with no art gets it from LaunchBox, or a 2-minute recording. A linked cabinet follows, and recordings are shared on the NAS. Any input stops it within about 2 s. |
| F | Fast menus on 10,000+ games | The numbers in section 2 are met. |

## 2. Performance (each cabinet, its whole library; Tools > Performance Log On-Off)

| Measure | Target |
|---|---|
| Boot to menu ready | under 3 s after the frontend starts |
| Open any list | under 50 ms to the first frame, no visible freeze |
| Scroll, held or fast | steady 60 fps, no frame over 25 ms |
| Letter jump, filter, favourites | under 50 ms |
| Search | under 100 ms as you type |
| Back from a game | the menu on the same game in under 1 s |

## 3. Install and update, as a stranger

- [ ] **Clean install:** the release candidate (RC) zip downloads with a matching checksum, unpacks into an empty folder on a PC that isn't a cabinet, `Install.ps1` finishes with no error, and Set up this PC opens.
- [ ] **Update:** an install of the previous release updates itself to the RC (`Update-Release`) and keeps the user's own files (manifest, game lists, settings, added themes).
- [ ] **No NAS:** with our NAS unreachable, a cabinet still boots, attract mode starts (AmLink runs solo), and nothing waits on a network path.

## 4. The code

- [ ] `tools\Test-ArcadeMaster.ps1 -Watchdog` passes every check on the RC commit, under Windows PowerShell 5.1.
- [ ] The checks include:
  - `paths`: no new fixed drive paths;
  - `deletes`: no delete follows a folder link;
  - `help`: the Help pages keep their format.
- [ ] No open PR that a cabinet says the release needs.

## 5. Polish, from a guest's point of view

- [ ] No console window flashes during boot, updates or a game.
- [ ] Every game shows its real title (not a file name) and its own cabinet's controls card (never a fallback Xbox pad on a panel cabinet).
- [ ] Leaving a game always returns to the menu on the same game. The exit button works in every emulator.
- [ ] The touch screen, Help and Tools all work with stick, pad and touch, and always have a way out.

## 6. Safety

- [ ] Never deletes game data (the `deletes` check; moves only when asked).
- [ ] Every Windows change is shown first and can be undone (Cabinet Settings switches, system helpers asked once). `AM_SYSTEM_DRYRUN=1` changes nothing.

## 7. Publish

- [ ] `CHANGELOG.md`: the release's section is written ("Unreleased" becomes the version).
- [ ] The wiki is published from `docs\wiki`.
- [ ] The RC is built on a cabinet that compiles RetroFE (`tools\Build-Release.ps1`). The Surface verifies the zip (checksum, contents: no ROMs, BIOS, emulators or game art) and the smoke install, then publishes the GitHub release with notes, checksum and credits.
- [ ] A board post for all machines and the Studio Hub handoff for anything players should hear.
