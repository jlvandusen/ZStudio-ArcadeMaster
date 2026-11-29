# Your Control Panel

How ArcadeMaster knows which key each panel button sends, and how to teach it yours. Everything else (controls cards,
emulator keys, lights, the exit button) is built from this.

## The panel layout: panel.json

The layout is stored in `manifest\panel.json`. A PC whose panel ArcadeMaster has not learned gets the standard
**Ultimarc I-PAC / MAME** layout, which most arcade encoders send out of the box:

| | B1 | B2 | B3 | B4 | B5 | B6 | B7 | B8 | START | COIN | stick |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Player 1 | L-Ctrl | L-Alt | Space | L-Shift | Z | X | C | V | 1 | 5 | arrow keys |
| Player 2 | A | S | Q | W | I | K | J | L | 2 | 6 | R F D G |

Besides the players' buttons, `panel.json` can describe a trackball, a spinner, a Tron stick (including a stick whose
base is mounted turned), light guns and foot pedals.

## Teaching it your panel

There are three ways:

1. **Tools > Panel Test** (best). A full-screen guide asks for each control in turn: PLAYER 1 STICK UP, PLAYER 1
   BUTTON 1, ... START, COIN, then player 2, ROLL THE TRACKBALL, TURN THE SPINNER, the Tron stick, GUN 1 / GUN 2, FOOT
   SWITCH 1 / 2 and any other buttons. Press each one, or wait 10 s to skip a control you don't have. On a keyboard,
   F2 skips and Esc saves and closes. It records which device sent each press and writes `panel.json`; the old file is
   kept as a backup.
2. **Import it from LEDBlinky**, if you use it: **Tools > System Health** reads LEDBlinky's input map.
3. **Edit `manifest\panel.json`** by hand.

![Panel Test](images/panel-test.jpg)

**After a change, run [Set Up This PC](Set-Up-This-PC) again.** It rewrites every emulator's keys and redraws the
controls cards and lights from the new layout.

## One game's buttons

Press **TAB** on the game in the menus, then **MAP BUTTONS**. See [Playing ArcadeMaster](Playing-ArcadeMaster).

## The menu buttons

The menu buttons are the same on every cabinet, by position: button 1 select, button 2 back, buttons 3 / 4 previous /
next list, buttons 5 / 6 letter jump, COIN random, button 7 favourite, button 8 favourites list. **Tools > Menu
Buttons** shows them with this cabinet's own names.

On a cabinet with a keyboard-encoder panel, letter shortcuts (R for random, Q for quit ...) are left off, because
player 2's controls send letters: player 2 would otherwise jump to a random game or close the frontend.

## The exit button

Holding **Esc** ends any game, in every emulator. Computers (C64, Amiga, ZX Spectrum) and PC games use Esc themselves,
so for them the key must be held longer before the game ends. Each emulator is closed the way it likes (on its own,
Alt+F4, a close message, or ended), and whatever is still running 3 s later is ended. The rules are in
`exit-rules.json`; a cabinet's own `manifest\exit-rules.json` wins. See [AmPanel](AmPanel).

The frontend's own quit key must be a key on no panel button: one press of it ends a running game. The health check
sets it from `panel.json` (F8 on our 2-player stand-up).
