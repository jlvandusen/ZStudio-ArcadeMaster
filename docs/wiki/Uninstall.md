# Uninstall

How to remove ArcadeMaster and leave your other frontend's files exactly where they were.

> **Do step 2 before step 3.** Deleting the folder while the folder links are still there could delete the real
> emulators, BIOS files and saves they point to.

1. Close ArcadeMaster (**F8**) and AmPanel (tray > **Quit**).
2. Remove the folder links (this leaves your other frontend's files where they were):
   ```
   python C:\ArcadeMaster\repo\tools\Move-OffRetroBat.py --retrobat <RetroBat folder> --dest C:\ArcadeMaster --retrofe C:\ArcadeMaster\frontend\ArcadeMaster --manifest C:\ArcadeMaster\manifest --undo
   ```
   The same command also moves back folders that Set up this PC moved in.
3. Delete `C:\ArcadeMaster`, and `ArcadeMaster.lnk` from your Startup folder.
4. Remove the **ArcadeMaster GPU Reset** and **ArcadeMaster USB Heal** tasks in Task Scheduler.

Windows switches you turned on in **Cabinet Settings > Windows** (quiet startup, no pop-ups, screen always on ...)
put the old Windows values back when you turn them off. Do that before step 1 if you want them back.
