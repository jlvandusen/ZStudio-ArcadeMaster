# Reporting a Problem

How to report a bug or ask for a feature so it can be fixed quickly.

## Where

Open an issue on GitHub: https://github.com/jlvandusen/ZStudio-ArcadeMaster/issues

Problems that are clearly in the frontend itself (drawing, menus, video) can also go to the fork:
https://github.com/jlvandusen/ZStudio-retrofe/issues

## What to include

- **What you did, what you expected, what happened.** One problem per issue.
- **The version:** the first line of `C:\ArcadeMaster\version.txt` (a release install), or the commit you run.
- **The cabinet:** Windows version, the cabinet type (Tools > Cabinet Type), and the hardware involved (Tools > Detect
  Controllers shows it; a photo of the page is fine).
- **The game and system**, and which emulator runs it (the controls card's **RUNS ON** line).
- **The logs** from `C:\ArcadeMaster\manifest\` that match the problem (see [Troubleshooting](Troubleshooting)), and
  the frontend's `frontend\ArcadeMaster\log.txt`. A frontend crash logs an address that the developers can turn into
  a file and line.

## Please do not attach

ROMs, BIOS files, emulator builds or copyrighted game art. ArcadeMaster never ships them, and the issue tracker is
public.

## Contributing a fix

See [Building from Source](Building-from-Source): branch, run `tools\Test-ArcadeMaster.ps1 -Watchdog`, open a pull
request with the result.
