# Where Things Are Kept

The folders of a release install, and how to move linked folders in for real.

| Folder | What |
|---|---|
| `C:\ArcadeMaster\frontend\ArcadeMaster` | the frontend: lists (`collections`), launchers (`launchers.windows`), themes (`layouts`), `settings.conf`, `controls.conf`, its `log.txt` |
| `C:\ArcadeMaster\manifest` | ArcadeMaster's data and logs: `panel.json`, `discovery.json`, lights, search index, `*.log` |
| `C:\ArcadeMaster\emulators`, `bios`, `saves`, `library\roms`, `decorations` | folder links to your other frontend's folders |
| `C:\ArcadeMaster\STORAGE.md` | every folder link, and where it really points |
| `C:\ArcadeMaster\repo` | ArcadeMaster's tools |
| `C:\ArcadeMaster\ArcadeMaster.exe`, `AmPanel.exe` | the launcher and the panel service |
| `C:\ArcadeMaster\ArcadeMaster.config.json` | the launcher's settings (for example `ReleaseUpdate`) |
| `C:\ArcadeMaster\version.txt` | the installed release |

An update replaces the engine, `repo`, our themes and AmPanel, and never touches `manifest`, your game lists,
launchers or settings. See [Updates](Updates).

## Some files in manifest

| File | What |
|---|---|
| `panel.json` | your control panel ([Your Control Panel](Your-Control-Panel)) |
| `input-capture.json` | what each Panel Test step received, and from which device |
| `cabinet.json` | the detected hardware ([Controllers](Controllers)) |
| `controller-picks.json` | the last "which controller?" choice per game |
| `game-options.json` | every change made in Game Options |
| `wii-remotes.json`, `wii-players.json` | live Wii Remote slots, and who plays with each |
| `music\` | Menu Music playlists |
| `ui.json` | look-and-feel choices from Cabinet Settings |

## Moving the linked folders in for real

To own the folders outright (so you can delete the other frontend), run Set up this PC with **move folders in instead
of linking** ticked. A move on the same drive is instant. To undo the links or moves:

```
python C:\ArcadeMaster\repo\tools\Move-OffRetroBat.py --retrobat <RetroBat folder> --dest C:\ArcadeMaster --retrofe C:\ArcadeMaster\frontend\ArcadeMaster --manifest C:\ArcadeMaster\manifest --undo
```
