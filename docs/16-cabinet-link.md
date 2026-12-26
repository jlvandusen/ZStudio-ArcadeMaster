# 16. Cabinet link: similar cabinets browse and start games together

James, 2026-11-26: "see if a similar cab is online and attract mode sync with it. When a player is picking games on
one race cabinet, the other race cabinet moves its choices in unison and suggests starting the same game; if that
person doesn't answer in a 5 s countdown, start the game there too." None of Big Box, Batocera / RetroBat or CoinOPS
does this. Several of our games are linked-cabinet versions (Daytona "Linked Cabinets"), so "the same game on both
rigs" can be a real two-player race.

## The rule that keeps it safe
**A cabinet only follows while nobody is using it.** Any menu action on a cabinet makes it its own master again at
once; any button cancels the countdown. RetroFE itself only ever talks to 127.0.0.1, so nothing on the network can
drive a cabinet directly: the helper decides.

**The joining cabinet can always say no** (James, 2026-11-28, after the pedestal joined the stand-up's Pokken: the
other system must be able to cancel the sync):
- The countdown is 10 s (was 5 s). Besides any panel button, a touch on the card or on the big **STAY HERE** button
  on the touch screen (every screen but the main one) cancels it.
- A game the cabinet joined shows **LEAVE THIS GAME** on the touch screen for its first 2 minutes (`-LeaveSec`). A tap
  ends the game here through AmPanel's exit guard (`{"cmd":"endgame"}` on the `ArcadeMaster.Panel` pipe) and the menu
  comes back. The cabinet that started the game plays on.

## Parts
| Part | Where | State |
|---|---|---|
| 1. RetroFE says what it is doing and takes two commands | fork patch 0017 (`Control/AmLink`) | **done**, off by default |
| 2. Link helper: finds similar cabinets, passes selections on, decides who follows | `tools\AmLink.ps1` | **done**, on for RACE1 and RACE2 |
| 3. "Joining in 5 4 3 2 1" card on the following cabinet, any menu button cancels | `tools\AmLink.ps1` | **done** |
| 4. The idle rig's wheel turns with the other rig's steering (force-feedback spring centre) | fork patch, `Control/Haptics` | to do, after 2-3 |
| 5. Linked games: start the two-cabinet version on both, with the network settings each needs | catalog + launcher | to do |

## Part 1: what RetroFE does (patch 0017)
`settings.conf`: `linkEvents = yes` (default no), `linkSendPort = 47801`, `linkRecvPort = 47802`. UDP on 127.0.0.1,
one line per datagram, fields separated by tabs.

Out (to the helper):
| Line | When |
|---|---|
| `hello <menu> <ms since somebody used this cabinet>` | every second while a menu is shown (none while a game runs) |
| `select <user\|remote\|auto> <menu> <playlist> <item> <item's collection> <game\|menu>` | the selection changed |
| `launch <user\|remote> <menu> <item> <item's collection>` | a game is starting |
| `miss <item>` | a `goto` for a game this menu does not have |

In (from the helper), acted on only while the menu stands still:
| Line | Does |
|---|---|
| `goto <item> [<collection>]` | jumps to that game (the "random game" path, to a named game). The collection matters: a merged menu can hold the same name twice (Daytona single / linked) |
| `open` | what Select does: starts the game, or enters the menu |

`user` = a menu action or a real direction was pressed on this cabinet in the last 3 s; `remote` = a link command;
`auto` = anything else (start-up, attract mode). Raw button events are not used: an H-shifter left in gear is a held
button and reports itself as a press.

### Found on the way: menus skipped their first games
On RACE1 up and down both read as held for about 250 ms after a menu is entered (the pedal axes are bound to up / down,
and are read as pressed right after the input states are reset). RetroFE resolved "both" as down, so the list moved:
Racing opened on its third game. Patch 0017 makes opposite directions cancel. Racing now opens on 1 / 91.

### Tested (RACE1, a script standing in for the helper)
- `goto Tools` on the main menu, `open` (enters Tools), `goto 0a Menu Buttons`, `open` (starts it):
  `select remote ...` each time, then `launch remote Tools 0a Menu Buttons`.
- Entering by `open` leaves the selection on the first entry and the idle clock untouched (no phantom "user").
- Real keys: Enter opens Racing on American Truck Simulator (1 / 91); Down x3 and Up move one game each, all `user`.
- Test keys must be sent as extended keys (arrow keys): without that flag Windows reads them as number-pad keys.

## Part 2-3: the helper (`tools\AmLink.ps1`)
**Where it is on:** `catalog\cabinet-link.json` lists the cabinets (`DESKTOP-RACE1`, `DESKTOP-RACE2`), the idle time
(30 s) and the countdown (10 s). At the next start of the frontend Start-ArcadeMaster adds `linkEvents = yes` to that
cabinet's settings.conf once and starts the helper (hidden; it ends with the launcher). **Cabinet Settings > CABINET
LINK** switches it off or on for one cabinet; a cabinet that has its own `linkEvents` line keeps its choice.

**Attract on the game list (2026-11-26):** when nobody is at the cabinet and nobody is browsing on a twin, a cabinet
that has sat on the main menu for 60 s (`-AttractEnterSec`, 0 = off; never in the first 60 s after start) is taken
into its own game list: racing / simulation -> Racing, flight -> Flight, lightgun -> Lightgun, stand-up / pedestal ->
Arcade, when the main menu has that entry. Attract mode then rolls the games and their videos (patch 0029) instead of
Racing / Tools / Exit.

**How cabinets hear each other:** each helper writes `<share>\<HOST>.json` on `\\ds-mce\downloads\ArcadeMaster\link`
(what is selected, how long since somebody used it, the last game started) on every change and once a second, and
reads the others 4 times a second. No firewall rule and no admin prompt; AmPanel is not involved (it only talks on its
own PC, through a named pipe). "Is that cabinet there?" is judged by its counter changing, not by clocks.

**What it does**
- Follows only a cabinet of the same type (`cabinet-mode.json`: racing with racing), only while this one has had no menu
  action for 30 s, and only a cabinet where somebody pressed something in the last 15 s.
- Same menu: `goto` the leader's game (name + collection, so Daytona single and linked stay apart). On the main menu:
  goes to the leader's menu and opens it. In another menu: sends `back` (RetroFE answers that from patch 0018 on;
  until then the cabinet stays where it is).
- The leader starts a game (`launch user`): a card on top of RetroFE, "RACE2 is starting / <title> / JOINING IN 5 - any
  button to stay". A menu action here cancels ("STAYING HERE"). No action: the same game is selected and opened here.
  A game this cabinet does not have: "not on this cabinet".
- Everything this cabinet does because of the link is published as `remote`; only `user` actions are followed, so two
  cabinets cannot chase each other.
- Log: `manifest\amlink.log`.

**Tested on RACE1 (2026-11-26) against a script acting as a second racing rig (a `DESKTOP-FAKE.json` peer file)**
- From the main menu it followed into Tools and Racing and onto each selected game (Daytona 3 single / linked by
  collection, Daytona USA, Sega Rally 2).
- Leader "starts" Menu Buttons: countdown card, then RACE1 started it itself (`launch remote`).
- Leader "starts" Daytona USA, a real key pressed on RACE1 during the countdown: "countdown cancelled here", no game,
  no emulator process.
- Through the real start-up path (the Startup shortcut): link switched on from the list, helper started, followed with
  the 30 s rule.
**Not tested yet:** two real cabinets. RACE2 gets it at its next frontend start after pulling main.

**First real try, RACE1 + RACE2 (2026-11-26 08:40) and what it showed**
- RACE2 followed RACE1 onto Batman, but did not start it. RACE1's presses on the main menu's EXIT entry had started "joining EXIT" on RACE2; RACE2 could not go back to the main menu (no `back` yet), stayed busy for 15 s, and the Batman start fell into that time.
- Fixed: only games are joined - never an entry of the first menu (EXIT) or of Tools / SETTINGS / Controller, and a cabinet is not followed into those; a newer start replaces one still counting or joining; `open` is sent once.
- The helper restarts itself when a newer AmLink.ps1 arrives (checked every 30 s), and `tools\Restart-CabinetHelpers.ps1` restarts the helpers under a running launcher.

**Known gaps**
- The follower cannot leave a menu (`back`) until RetroFE patch 0018.
- After a joined game starts, it runs until somebody exits it at that cabinet (the in-game menu, A3, is the place to
  end it when the leader's game ends).
- Starting "the same entry" is not yet linked play: the two-cabinet versions still need their network settings (part 5).

## Part 4: the wheel turning by itself
The G29's motor can turn the rim: RetroFE's frontend force feedback (`Control/Haptics`) already runs a centring
spring, and its constant-force "clicks" stepped the rim round (which is why they are off by default). Moving the
spring's centre makes the wheel go to an angle and hold it. Limits: gentle force, a small angle (it cannot know
whether a hand is on the rim), only on an idle cabinet, and released the moment somebody touches a control.

## 2026-11-27: following by name, attract sync, stand-up cabinets

- **Following stopped after one game.** A cabinet names the game and the list it took it from. RACE1 keeps some
  TeknoParrot games in a list RACE2 does not have, so RACE2 went to the first game and then stood still. The helper now
  tries twice with the list name, then by the game's name alone. After six tries the game is not on that cabinet and
  it waits for the next one.
- **Attract mode shows the link.** With nobody at any cabinet each one rolls its own games. Every two minutes, for 14
  seconds, linked cabinets show the same game and a card at the top of the screen says so: "CABINET LINK - RACE1 +
  RACE2 - pick a game here and the other cabinet follows - start it and it joins". The window comes from the clock, so
  the cabinets are in it together; the cabinet whose name sorts first shows its game and the others go to it.
  `-ShowLinkEverySec 0` switches it off.
- **Stand-up cabinets link too.** The 4-player pedestal and the 2-player stand-up count as one kind ("arcade"), like a
  racing rig and a driving-sim rig count as "racing". `catalog/cabinet-link.json` now has all four cabinets.
- **Tested on RACE1** against a stand-in second cabinet (a `DESKTOP-FAKE.json` file on the share): it followed a game
  named from a list RACE1 does not have, and in the attract window it went to the stand-in's game and showed the card.
  **Not tested yet:** two real cabinets with the new helper, and the pedestal with the 2-player cabinet.
- **A cabinet that was used stops following until it is back in attract mode** (James, 2026-11-27: "if someone else
  moves it on the other cab it should break sync till it's in attract mode"). After a press on a cabinet's own controls
  it follows nobody for the frontend's `attractModeTime` (60 s, the shared value; 90 s on the racing rigs until 2026-11-29); `-IdleSec` is only the floor. The
  join countdown follows the same rule. The cabinet where somebody is browsing still leads the idle ones. Tested on
  RACE1: 45 s after a press it stayed put while a stand-in cabinet browsed; at 100 s it followed.

## 2026-11-27: first test on two real cabinets (RACE1 + RACE2)

- **Browsing in step works.** RACE1 scrolled five games about 2 s apart; RACE2 followed four within 1.5 s each (Arctic
  Thunder, Auto Modellista, Ballistics, Batman - RACE2's screen grabs show the right card and title). The fifth, Battle
  Gear 4 Tuned, is not on RACE2: it stayed on Batman and went back to rolling its own games.
- **The rejoin rule works.** After one press on RACE2's own controls it ignored RACE1 (26 s later) and followed again
  later (103 s after the press). RACE2's wait in that test was 30 s, not RACE1's 90: its attract mode was set to start
  after 20 s. James then chose 90 s on both racing rigs (PR 320: `catalog/frontend-settings/racing.conf`).
- **Model 3 on RACE1 checked after RACE2's Dirt Devils report** (its Supermodel.ini had every control on the handbrake
  lever's number): RACE1 has 23 controls on the wheel (JOY1) and only the handbrake on the lever (JOY2); Start is
  Options, Coin is Share.
- **A game the follower does not have** now shows a card at the top for a few seconds: "RACE1 picked / <title> / not on
  this cabinet". The title travels with the selection, because a cabinet without the game cannot look it up.
- **A broken helper file no longer takes the link down.** The helper restarts itself when its script changes; it now
  parses the new file first and keeps running when the file has syntax errors (RACE1's link went off twice that way
  while this was being written).

## Part 5: linked games - Model 3 first (2026-11-27)

James ran Dirt Devils on both racing rigs through the link: both started, but "they don't seem to see each other". Each
rig ran its own copy; Supermodel's net board was off on both (`Network = 0`), and RACE2's `AddressOut` was its own
address, left over from the DRIVE copy.

- `tools\Set-SupermodelLink.ps1 -Peer <other cabinet>` switches the net board on towards the other rig (`-Off` back to
  single play). Dry run unless `-Apply`. The rig whose name sorts first listens on 1970 and sends to 1971, the other
  the other way round. The other rig is looked up by name at every run, because both get their address from the
  router (DHCP): RACE1 192.168.1.3, RACE2 192.168.1.4 today.
- Both rigs run the same Supermodel build (the DRIVE copy's, 2022-03-31). Keep it that way: an update goes on both.
- Still to do, with James at the cabinets:
  1. One rig with the net board on, the game played alone: does it start and play normally? If yes, the boot turns
     the net board on whenever the twin is in `catalog\cabinet-link.json`; if not, it goes on only for a joined start.
  2. The first networked start raises the Windows firewall prompt for Supermodel on each rig; James allows it
     (an administrator's change).
  3. Each linked game is set to 2-machine link play in its own test menu, with the cabinet number (1 = RACE1, 2 = RACE2).
- **Works: RACE1 and RACE2 raced each other in Dirt Devils (James, 2026-11-27: "It works!").** What it takes:
  1. `Set-SupermodelLink -Peer <twin> -Apply` on both rigs (Start-ArcadeMaster now does it at every start, from
     `model3Pairs` in `catalog\cabinet-link.json`). Supermodel reads the file only when it starts, so a game already
     running keeps its old settings until it is started again.
  2. Once per game, in its own test menu (Test = the G29's **+**, Service = **-**, or keypad +/-): RACE1 = MASTER,
     RACE2 = SLAVE. Both on MASTER gives a duplicate-master warning. The game keeps it in its NVRAM and restarts itself.
  3. Each Supermodel listens on its port and keeps trying to connect out to the other's; when both directions are
     up the games leave CHECKING NETWORK. Start order does not matter.
  4. **Never test the ports by hand (Test-NetConnection, telnet) while a game runs.** A Supermodel accepts exactly one
     connection on its port; a probe used RACE2's up, its partner could then never get in, and both games sat on
     CHECKING NETWORK until RACE2's game was started again.
  Timeline of the working start (RACE2's side): 14:03:23 Supermodel starts and listens on 1971; 14:03:30 RACE1
  connects in; 14:03:38 RACE2 connects out to RACE1:1970.
- A game played alone with the net board on starts and plays normally (RACE2, Dirt Devils, RACE1 not listening), so
  the net board can stay on. Windows Firewall is off on both rigs, so no prompt came up.
- **Model 2 (Daytona USA, Sega Rally, Indy 500, Over Rev ...): `tools\Set-Model2Link.ps1 -Peer <twin>`.** The Model 2
  emulator links while a file named `m2network.ini` sits next to `EMULATOR.INI` (RxPort, NextIP = the other rig,
  NextPort; 1978 on both). `-Off` renames it to `m2network.ini.am-off`. The DRIVE copy's `_m2network.ini` is not read
  by the emulator and is left alone. Tested on RACE2 (2026-11-27): Daytona USA started alone with the link on reaches
  PUSH START BUTTON and listens on UDP 1978. UDP, so a stray port probe cannot use the link up as it did in
  Supermodel. The emulator exits with 0xC00000FD when its window is closed, with or without the link: nothing to do
  with the link. Each game still needs MASTER (RACE1) / SLAVE (RACE2) in its test menu (Test = the G29's **+**).
- **Daytona USA linked works (James, 2026-11-28: "Network checking", then "Worked").** Both rigs start through the
  menu, RACE1 is MASTER and RACE2 SLAVE in the test menu (**+** opens it and picks, **-** moves). Each EMULATOR owns
  UDP 1978. On the way there, four things had to be fixed, each of which can catch a new cabinet:
  1. **The list's launcher name must match the launcher file's case.** `collections\Sega Model 2\settings.conf` said
     `launcher = %ITEM_COLLECTION_NAME%` ("Sega Model 2"), the file is `SEGA Model 2.conf`: "Launcher executable not
     found". RACE1's PR 397 repairs that trap at every start.
  2. **The controls must point at the wheel.** RACE2's `CFG\*.input` came with the DRIVE copy, every control on joy 2
     (the handbrake on RACE2), start on Enter, test / service on F2 / F1. Both rigs now have the same six files; the
     gas slot was corrected to axis 1 (RACE1 2026-11-28: WheelMap had put it on axis 3, the clutch). Repair-EmulatorDevices
     puts steering back on the wheel and Set-CoinStartButtons puts start / coin / test / service on Options / Share /
     Plus / Minus at every start.
  3. **The emulator writes its controls back into `CFG\<rom>.input` when it closes.** A file changed while a game runs
     is overwritten at its exit; change them with the emulator closed (the start-up tools skip it while it runs).
  4. **Esc only drops it into a window.** AmPanel's exit guard closes it (exit-rules.json: EMULATOR = close); the guard
     only works when the menu tells AmPanel a game started (settings.conf `LEDBlinkyDirectory` to the shim - missing on
     RACE1 until PR 402).
- **Sega Touring Car does not link** (2026-11-28): both rigs' EMULATOR listen on UDP 1978, the firewalls are off, the
  game shows "CHECKING NETWORK - THIS IS MASTER SITE" / "SLAVE SITE" and never leaves it. Emulator 1.1a's notes name
  network fixes for Daytona, Sega GT 24h and Over Rev only; Touring Car's link is most likely not emulated.
- **Mario Kart Arcade GP DX (TeknoParrot MKDX) linked works (James, 2026-11-28: "Worked great").** What it takes:
  1. TeknoParrot's Network / Gateway = the router (192.168.1.1 on both rigs); the firewalls are off.
  2. In the game's test menu (**+**), Game Settings: a different Cabinet ID per rig - RACE1 1, RACE2 2 - and leave
     through the menu's own save line. The game keeps it in `<game>\FTestMode	estmode_*.bin` (and GTestMode): byte
     114 is the cabinet number counted from 0. The first try was not saved on either rig and both stayed on the same
     number, so they did not see each other.
  3. The "Use your BANAPASSPORT card" notice before every race: `SkipNoticeScreen = 1` and the Mario Button on Cross
     (catalog/emulator-fixes.json, applied at every start).
- **Sega World Drivers Championship (SWDC)** does not run on either rig (fatal error after waiting on its online
  login); it is on the link's no-join list. Offline Mode = 1 is set on both, not yet tried.
- Not linked yet: the other TeknoParrot games. Each emulator has its own network settings; Model 3 is the
  first because Supermodel has them in one file.

## California Speed through TeknoParrot (2026-12-25)

TeknoParrot's TeknoVegas runs California Speed from MAME's ROM files (`tools\Add-TPGame.ps1`, PR 622) and links
cabinets over the LAN itself: no Npcap (MAME's network card needs it), no extra software.

- **TeknoParrot settings** (Game Settings > Network, or `UserProfiles\calspeed.xml`): Network Port the same non-zero
  number on both rigs (7400), Cabinet Id different on each (RACE2 1, RACE1 2), Network Interface `auto`. The rigs then
  talk on multicast `239.255.84.71:7400` (`TeknoVegas.exe --list-network-interfaces` shows the adapter).
- **The game's own link number** is set once in the game's test menu (wheel + in TeknoParrot), different on each rig
  and with link on. Cabinet Id only picks TeknoParrot's save slot (`TeknoVegas\nvram\calspeed-cab<N>.nvram`), it
  does not change the game's number.
- **The save** has the same format as MAME's (`MAME\nvram\calspeed\nvram`), so James's MAME settings (link on, free
  play) carried over by copying the file. RACE1 got a copy of RACE2's, so its link number still says 1.
- **Tested 20:11** with both rigs on the title screen: each logged `network-clock: 1 locked peer` (clocks within
  0.02 s, about 560 beacons each way, no firewall prompt). The game line stayed `0 peers tx=0`: race data starts only
  once both sides have their own link number and a race is being set up.
- **Left for James at RACE1:** set link number 2 in the test menu, then coin + start on both rigs. RACE1's NVIDIA
  driver has no Vulkan, so TeknoVegas draws in software there (still full speed).
