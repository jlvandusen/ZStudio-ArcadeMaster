# Set Up This PC

Set up this PC finds your emulators and games and makes ArcadeMaster's menus, launchers, keys, art and lights from
them. It opens at the end of the install. Open it again at any time: right-click the ArcadeMaster icon by the clock,
then **Set up this PC...**.

## 1. CHECK THIS PC (looks only)

Nothing changes. Its report shows:

- every emulator and RetroArch core on your local drives;
- the game folders for each system, with how many games each holds;
- your RetroBat, if you have one. With several, the one with the most games is used, and the report names the others;
- the game lists, launchers and folder links it would make.

Tick **scan the drives again** to look afresh (it is ticked by itself the first time).

## 2. SET IT UP

Read the report, press **2. SET IT UP** and answer **Yes**. It takes a few minutes. It:

- **makes a game list for each system** that has games and an emulator, grouped under the makers: Nintendo, Sega,
  Sony, Microsoft, Atari, NEC, SNK, Computers, Arcade Boards, Other Systems;
- **makes each list launch its emulator directly**, with no other frontend in between. RetroArch consoles get a bezel
  round the picture;
- **sets your panel's keys in every emulator**, in the button layout the on-screen controls card shows;
- **links your other frontend's folders** (emulators, BIOS, saves, game folders) into the ArcadeMaster folder. Nothing
  is moved, so the other frontend keeps working. Tick **move folders in instead of linking** to move them instead
  (see [Where Things Are Kept](Where-Things-Are-Kept));
- **downloads the emulators this PC is missing** (for example xemu, Xenia-Edge, Flycast, PCSX2, RPCS3, MAME) from
  their own release pages, and gives each one the BIOS files it needs from your `bios` folder;
- **draws the art from your games**: system controls cards, backdrops, the hero main menu, game tiles and the search
  index;
- **sets the button lights** for every game and system;
- **finishes with a health check.**

It is safe to run again whenever you add emulators or games. Your existing settings stay.

## Importing one folder

To add a single emulator, one system's games, or a folder of system folders, use **Import a folder...** in the tray
menu instead. See [Emulators and Adding Games](Emulators-and-Adding-Games).

## Log

`manifest\first-run.log`.
