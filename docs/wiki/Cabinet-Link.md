# Cabinet Link

How two cabinets of the same kind browse and start games together, inside. For builders. What players see is on
[Racing and Linked Cabinets](Racing-and-Linked-Cabinets).

No other frontend does this. Several of our games have linked-cabinet versions (Daytona "Linked Cabinets"), so "the
same game on both rigs" can become a real two-player race.

## The rules that keep it safe

- **A cabinet only follows while nobody is using it.** Any menu action makes it its own master again at once. After a
  press on its own controls it follows nobody until it is back in attract mode.
- **Only `user` actions are followed.** Everything a cabinet does because of the link is published as `remote`, so two
  cabinets cannot chase each other.
- **The joining cabinet can always say no:** a 10 s countdown that any button, or STAY HERE on the touch screen,
  cancels; and LEAVE THIS GAME for the first 2 minutes of a joined game.
- **Only games are joined:** never an entry of the main menu (EXIT), Tools, settings or the controller screens.
- **The frontend only talks to its own PC** (127.0.0.1). Nothing on the network can drive a cabinet directly: the
  helper decides.

## Parts

| Part | Where | State |
|---|---|---|
| 1. The frontend says what it is doing and takes two commands | frontend fork (`Control/AmLink`) | done; on in a new install from the release |
| 2. The link helper: finds similar cabinets, passes selections on, decides who follows | `tools\AmLink.ps1` | done |
| 3. "JOINING IN ..." card on the following cabinet; any button cancels | `tools\AmLink.ps1` | done |
| 4. The idle rig's wheel turns with the other rig's steering | frontend force feedback | to do |
| 5. Linked games: start the two-cabinet version on both, with each one's network settings | catalog + launcher | to do |

## Part 1: the frontend's link events

In the frontend's `settings.conf`: `linkEvents = yes` (a release install starts with it on; RetroFE's own default is no), `linkSendPort = 47801`, `linkRecvPort = 47802`.
UDP on 127.0.0.1, one line per datagram, fields separated by tabs.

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
| `goto <item> [<collection>]` | jumps to that game. The collection matters: a merged menu can hold the same name twice (Daytona single / linked) |
| `open` | what Select does: starts the game, or enters the menu |
| `back` | leaves the menu |

`user` = a menu action or a real direction pressed on this cabinet in the last 3 s; `remote` = a link command; `auto` =
anything else (start-up, attract mode).

AmPanel's touch search uses the same events on the same PC. When the helper runs, it passes every event on to AmPanel.

## Parts 2-3: the helper

- **Which cabinets:** `catalog\cabinet-link.json` lists them, the idle time (30 s) and the countdown (10 s). Cabinets
  of one kind link: racing with racing (a racing rig and a driving-sim rig count as racing), and the pedestal with the
  2-player stand-up ("arcade"). At the next start of the frontend, a listed cabinet gets `linkEvents = yes` once and
  the helper starts with it. **Cabinet Settings > CABINET LINK** switches it per cabinet; a cabinet with its own
  `linkEvents` line keeps its choice.
- **How cabinets hear each other:** each helper writes `<share>\<PC>.json` on a shared network folder (what is
  selected, how long since somebody used it, the last game started) on every change and once a second, and reads the
  others four times a second. No firewall rule and no admin prompt. A cabinet is judged present by its counter
  changing, not by clocks.
- **Following:** only a cabinet of the same kind, only while this one has had no menu action, and only a cabinet where
  somebody pressed something in the last 15 s. Same menu: `goto` the leader's game (tried by list name, then by game
  name; after six tries it is "not on this cabinet"). On the main menu: go to the leader's menu and open it.
- **Joining:** the leader starts a game, the follower shows the countdown card, then selects and opens the same game.
- **Attract mode:** every two minutes, for 14 seconds, linked cabinets show the same game under a "CABINET LINK" card.
  `-ShowLinkEverySec 0` switches that off. An idle cabinet on the main menu for 60 s goes into its own game list so
  attract mode rolls games (`-AttractEnterSec`, 0 = off).
- **Updating:** the helper restarts itself when a newer `AmLink.ps1` arrives; `tools\Restart-CabinetHelpers.ps1`
  restarts the helpers under a running launcher.
- **Log:** `manifest\amlink.log`.

## Tested

On our two racing cabinets: browsing in step (the follower kept up within 1.5 s a game), a game missing on one cabinet,
and the rejoin rule after a press. The pedestal joined a game started on the 2-player stand-up, which led to the
cancel buttons above.

## Known gaps

- Starting "the same entry" on both is not yet linked play: the two-cabinet versions still need their network settings
  (part 5).
- The wheel turning by itself on the idle rig (part 4) is still to do.
