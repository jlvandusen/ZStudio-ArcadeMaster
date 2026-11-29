# AmPanel Command Line and Pipe

The two ways other programs talk to [AmPanel](AmPanel): its LEDBlinky-compatible command line (what the frontend
calls) and its named-pipe JSON API (for tools, scripts and tests). For builders and anyone scripting a cabinet.

## The command line (LEDBlinky-compatible)

`AmPanel.exe` accepts LEDBlinky's documented command line, so a frontend that calls LEDBlinky works unchanged. RetroFE
calls it through the `LEDBlinky.exe` shim. A second start hands its arguments to the running AmPanel and exits.

| Arguments | Event |
|---|---|
| (none) or `1` | frontend start |
| `2` | frontend quit |
| `<rom> [emulator]` | game start |
| `4` | game stop |
| `5` / `6` | screensaver start / stop |
| `8 [emulator]` | list change |
| `9 <rom> [emulator]` | game selected (RetroFE sends this on every scroll: `9 "bzone" "mame"`) |
| `<anim>.lwax [S] [N]`, `11 [N]` | animation start / stop |
| `12 <ctrlr file>` | load a MAME controller file |
| `13 [map]` | UltraStik map: `joy2way`, `joy4way`, `joy8way`, `joydiag`, `vjoy2way`, `analog` |
| `14 <port>,<intensity>\|...` | set LED ports: a label, a colour name, `board:port`, or a plain port number (97 and up continue on board 2) |
| `15 [rom] [emulator]` | light a game's controls only |
| `16` / `17` | game pause / unpause (the game's colours dim) |
| `setup` | open Set up this PC |

Example:

```
AmPanel.exe 9 "pacman" "mame"
```

## The pipe: `\\.\pipe\ArcadeMaster.Panel`

One JSON object per line in, one JSON line back. A request without `cmd` is `status`. Replies carry `"ok": true` or
`"ok": false` with an `error`.

PowerShell example:

```powershell
$p = New-Object IO.Pipes.NamedPipeClientStream('.', 'ArcadeMaster.Panel', 'InOut'); $p.Connect(1500)
$w = New-Object IO.StreamWriter($p); $w.AutoFlush = $true; $w.WriteLine('{"cmd":"status"}')
(New-Object IO.StreamReader($p)).ReadLine(); $p.Dispose()
```

### State and devices

| Request | Does |
|---|---|
| `{"cmd":"status"}` | The full state: frontend, selected game, playing, boards, guns, sticks, marquee, Wii Remotes ... |
| `{"cmd":"boards"}` | Reads the LED boards again and returns them |
| `{"cmd":"guns"}` | The light guns plugged in |
| `{"cmd":"devicechange"}` | Acts as if a controller was plugged in (hot-plug refresh) |
| `{"cmd":"keylog"}` | The last 200 key events the cabinet's controls sent |
| `{"cmd":"args","args":["9","pacman","mame"]}` | Any command-line event, through the pipe |

### Lights

| Request | Does |
|---|---|
| `{"cmd":"light","rom":"sf2"}` | Lights a game's controls now |
| `{"cmd":"off"}` | All LEDs off |
| `{"cmd":"colors","rom":"sf2"}` | Every button's colour for that game, after this cabinet's changes |
| `{"cmd":"setcolor","rom":"sf2","label":"P1B1","rgb":[0,48,0]}` | Sets one button's colour for a game (leave out `rgb` to go back to the game's own) |
| `{"cmd":"animate","kind":"chase"}` | Plays an animation now: `chase`, `breathe`, `audio` or `stop` |
| `{"cmd":"attract","kind":"audio"}` | The idle animation from now on |
| `{"cmd":"buttons"}` | Opens the Buttons window on the cabinet |

### Sticks

| Request | Does |
|---|---|
| `{"cmd":"sticks"}` | Status and the list of maps |
| `{"cmd":"sticks","map":"Joy4Way"}` | Loads a map onto every UltraStik now |
| `{"cmd":"sticks","rom":"pacman"}` | Loads that game's map now |

### Game outputs

| Request | Does |
|---|---|
| `{"cmd":"outputs"}` | The live emulator outputs: `{"connected":true,"outputs":{"led0":1,...}}` |
| `{"cmd":"simulate","output":"lamp0","value":1,"game":"sf2"}` | A game output, as if MAME sent it |
| `{"cmd":"describe","output":"led0","game":"asteroid"}` | What that output does now |
| `{"cmd":"saverule","output":"led0","game":"asteroid","do":"led","target":"P1START","color":"Red"}` | Saves a rule (`"do":"default"` removes it) |

### Marquee

| Request | Does |
|---|---|
| `{"cmd":"marquee","text":"INSERT COIN","color":"yellow"}` | Scrolls a text |
| `{"cmd":"marquee","game":"pacman","system":"mame"}` | Shows a game's marquee |
| `{"cmd":"marquee","intro":"punch","game":"dkong","system":"mame","title":"Donkey Kong"}` | Previews a game-start intro (direct driver) |
| `{"cmd":"marquee","path":"/v2/info"}` | One raw request to the Pixelcade listener |

### Screens and games

| Request | Does |
|---|---|
| `{"cmd":"choose","game":"centiped","collection":"Arcades","seconds":8}` | Asks "which controller?" for a game; answers when the player picks |
| `{"cmd":"capture"}` | Opens Panel Test (`{"buttons":6}` sets buttons per player; `{"only":"TRON"}` runs only those steps) |
| `{"cmd":"endgame"}` | Ends the game in front now, as the exit key does |

## State file

AmPanel also writes its state to `<manifest>\panel-state.json` (what is lit, the restrictor mode, the devices), for
the frontend and the Tools screens.
