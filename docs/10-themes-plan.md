# Themes: plan

The goal is to switch the whole look of a cabinet. Themes can come from the existing CoinOPS / Core builds, and BigBox themes should be supported too. `tools/Survey-Frontends.ps1` already lists what each machine has; run it on the pedestal first, because that's where most of the themes are.

## 1. CoinOPS / Core themes: direct import

A CoinOPS theme is a RetroFE layout, and our fork is CoinOPS-compatible, so these import almost unchanged.

`tools/Import-RetroFETheme.ps1 -Source <coinops root> -Layout <name>` will:
- **Copy the layout.** `layouts/<name>` → `layouts/CO-<name>`, with fonts, images, sounds, videos and per-collection layouts. It's a copy, not a link, and the source is never touched.
- **Check compatibility.** Compare the art types the layout reads (`artwork_front`, `artwork_3d`, `bezel`, `story`, `video`, …; the survey already extracts them) against what our collections have, and report the gaps per collection, e.g. "Racing: layout wants `artwork_3d`, 0 of 103 games have it".
- **Fill gaps where safe.** Use our `fanart` / `logo` as a fallback type, or generate missing art. It never deletes art.
- **Fix the known traps.** `layout - N.xml` gets `monitor="N"`; it was missing in ours, which made the second screen draw over the main one. A font path relative to the layout root is resolved too.
- **Make a preview.** Launch RetroFE on the theme for a moment and screenshot it into `themes/<name>/preview.png`.

`themes.json` then lists the installed themes, each with source, preview and a compatibility score.

## 2. Theme picker (Tools → Themes)

- The same visual picker as Cabinet Type: preview cards, with the wheel / stick / tap to choose and a button to apply.
- Cabinet default (`layout =`), plus optional per-collection overrides, e.g. Racing in one theme and Flight in another.
- "Random theme each boot" option, handled by `Start-ArcadeMaster`.
- ArcadeMaster stays the fallback. **Done (2026-11-22):** at boot, a theme that is missing its `layout.xml` is reset by the health check. In a crash loop, the watchdog first restores the last-known-good settings. If RetroFE still crashes, it sets `layout = ArcadeMaster` (keeping `settings.conf.before-theme-fallback`) and tries again before giving up. Tested with a fake frontend that always crashes.

## Safe theme change: keep it or it reverts (2026-11-24)

A theme that looks wrong, or can't be read on the cabinet, puts itself back after 15 s.

1. **Applying** (Tools → Themes, or a Stream Deck theme key): before anything changes, `manifest\theme-pending.json` records the previous `layout`, the previous `cabinetTheme.<mode>` (or that there was none), the previous `skins.json` text, the new choice and the time. If a second change comes before the first was confirmed, the file keeps the state from before the first one, the last confirmed look. Picking the theme already in use records nothing.
2. **Asking:** `Start-ArcadeMaster`'s watchdog checks for the file once a second. RetroFE has to be up for 8 s with nothing it started still open (no Tools page or game) for 6 s. The Tools path reboots RetroFE inside the same process, and the Stream Deck path restarts it, so both are covered. Then `tools\Confirm-ThemeChange.ps1` shows a topmost, borderless prompt over the frontend: **"KEEP THIS THEME?"**, the theme's name, "Press START or button 1 to keep — reverting in 15", a big countdown and a bar.
   - It is DPI-aware (per-monitor v2, sized in real pixels of the display `screenNum0` is on), so it is sharp and large on a 4K TV at 200 %.
   - It takes the focus while counting: it borrows the foreground window's input queue (AttachThreadInput), with F24 as the "last input" fallback. Alt can't be used for that, because it is RetroFE's back key. Afterwards it gives the focus back to RetroFE.
   - Keys are also read with GetAsyncKeyState, so they count even if Windows refuses to hand over the focus. Keys already held when the prompt opens don't count.
3. **Keep:** Return, Left Ctrl (button 1), 1 (START), Space (the panel's keys, `panel.json`, and controls.conf `select`), or a short press of any joystick or wheel button. The pending file is deleted.
4. **Revert:** Escape, or no answer in 15 s. The previous layout, `cabinetTheme.<mode>` and style are put back, with one-key edits (`lib\AmSettings.ps1`). The ArcadeMaster slots are re-dealt if the style changed, the intro is redrawn, and the pending file is deleted. Then `restart.request` is written and RetroFE is closed (CloseMainWindow, then ended after 6 s), and the watchdog starts it again with the old theme.
5. **Crash or exit during the countdown:** the watchdog sees RetroFE gone while the change is still unconfirmed. It reverts it itself, then goes on with its normal crash handling, so the next start already uses the old theme. The 3-minute last-known-good snapshot is never taken while a theme is unconfirmed.
6. **Manual fallback:** Tools → **Reset Theme**, or `tools\Reset-Theme.ps1 -RetroFE <root> -ManifestDir <manifest> [-Restart]`. It sets `layout = ArcadeMaster`, removes every `cabinetTheme.<mode>` override, removes `skins.json` (a copy is kept as `skins.json.am-bak`), so the original style is back, clears a waiting change and redraws the art. `-Restart` also restarts a running frontend, for use from the desktop or a remote session.

Every step goes to `<root>\arcademaster-launcher.log` ("theme change to … waits for a confirm", "asking to keep", "kept" / "not kept (no answer in 15 s) - back to: …", "restarting the frontend with the previous theme").

Tests: `tools\Test-ArcadeMaster.ps1 -Watchdog` runs both cases against a fake frontend in a temp folder: nobody answers, and the frontend dies before the prompt. `Start-ArcadeMaster -ThemeConfirmSec / -ThemeSettleSec`, `AM_THEME_CONFIRM_NOUI=1` (no window; the countdown runs out) and `AM_THEME_NOART=1` (settings only) exist for tests.

## Styles: many looks, no speed cost (2026-11-23)

The ArcadeMaster layout has picture slots: the centre wheel or yoke, two dials and their needle, the flight horizon and HUD sight, and the select flash. A **style** is a different set of pictures for those slots, at the same sizes. The layout, its layers and animations don't change, so every style loads and draws exactly as fast as the original.

| Racing | Flight |
|---|---|
| Neon Night (original) | Classic Cockpit (original) |
| Rally Stage: cream dials, orange needles, gravel spray | Fighter HUD: green head-up display, side stick |
| GT Carbon: carbon-fibre dials, red needles | Warbird: brass and olive 1940s instruments, bomber wheel |
| Pit Wall: LED shift-light dials, teal | Glass Cockpit: airliner flight display, magenta guidance |
| Tokyo Drift: violet neon, tyre smoke | Starfighter: violet space horizon, star streaks |
| Vintage Chrome: ivory dials, brass needles | Night Ops: night-vision green |
| Le Mans Night: night-lit green dials, rain | |
| Dragstrip: white dials, shift light, flames | |

- **Making them:** `tools\New-ThemeSkins.ps1` draws them (System.Drawing with Segoe UI, original art) into `images\skins\` and registers them in `themes.json` (`themes` and `skins`). All 12 styles together take 3.2 MB.
- **Left out:** soft effects are drawn at half size. `am_drift` has no element in any layout, so no style makes a picture for it.
- **Picking:** Tools → Themes lists the styles for the cabinet's mode first, then **Surprise me** (a different style every start), then the whole layouts (imported themes). The choice is stored per family in `manifest\skins.json`.
- **Real wheel:** every racing style keeps the cabinet's real wheel in the centre (`New-RealWheelArt`, from Logitech G HUB's picture). The centre wheel on the main menu and on the game list turns with the real wheel (`liveSteer`, patch 0007).

## Arcade layouts: five new arrangements (2026-11-24)

Styles change the pictures; these change the **arrangement**. Each is a complete RetroFE layout in `layouts\AM-<Name>\` that shows the same per-game media as ArcadeMaster: `am_video`, `am_backdrop`, `am_controls`, `am_hint`, `am_story`, logo, marquee, the playlist banner and the list position (`collectionIndexSize`). The placement ideas come from the CoinOPS and CORE layouts on R:. Their pictures, logos and names are not used: every picture is drawn by one script, `tools\New-ArcadeThemes.py` (Pillow).

| Layout | Idea | Borrowed from |
|---|---|---|
| **AM-Wall** (Tile Wall) | A staggered two-column wall of logo tiles on the left. The chosen game opens big on the right: video, title bar, controls card, hint, and the story after 6 s. | CoinOPS Wall / Night Wall |
| **AM-Marquee** (Cabinet) | The screen is a cabinet: a lit marquee lightbox on top (`type="marquee"`), the video in a clean screen frame, the controls card on the control-panel deck. Logos are on the left side panel; title and story are on the right one. | CoinOPS Marquee / Marquee + Bezel |
| **AM-Wheel** (Spin Wheel) | Logos on a curved, tilted wheel at the right, over a neon arc. The video is big on the left, and the story runs as a ticker along the bottom. | CoinOPS Wheel Ani, CORE TYPE R |
| **AM-Poster** (Box Art) | A box-art (`cover`) carousel with tilted neighbours along the bottom, over the game's full-bleed backdrop. The video is top right and the controls card top left. | CoinOPS Poster / Bottom Spin |
| **AM-Neon** (Neon Lite) | A centred neon **text** list under one huge logo. It has no list pictures to load and the fewest layers, so it's the theme for weak PCs. | CoinOPS Vertical / Fast |

- **Backgrounds are the game's own art** (James, 2026-11-22: "something related to each game as the background"):
  - Every theme draws the game's `am_backdrop`, with its `fanart` over it where the game has one.
  - The only generated base is a plain dark gradient behind them.
  - No theme has generated scenes, synthwave, stars, grid floors, scanlines or CRT effects. AM-Marquee's screen frame is a clean modern frame, with no CRT glass.
  - Neon is used only on frame edges and selection highlights.
- **Keys:** every game-list menu is `orientation="vertical"`, so UP / DOWN move through the games and LEFT / RIGHT stay on the playlists. This holds even where the items are laid out sideways (Poster, Wall): there, UP / DOWN mean previous / next. The main-menu row stays horizontal like ArcadeMaster's, so the wheel steers it.
- **Speed:**
  - Every generated picture is made at the size the layout draws it.
  - Full-screen layers are the plain pre-scaled gradient JPEG, the game's `am_backdrop`, and its `fanart` only where it has one. The game art is darkened by its alpha, not by a scrim layer, and has no resize animation.
  - The tile wall is baked into one picture; only the logos move between the fixed tiles.
  - The video has one fixed size (`width` + `maxHeight`, so 4:3 and 16:9 both fit), and only its alpha animates.
  - Each theme's own art is 0.1 to 0.9 MB.
- **Each folder also has:**
  - `layout - 1.xml`, the second screen (`monitor="1"`): the marquee in the theme's frame, the logo under it and ArcadeMaster's touch bar.
  - The main menu, `collections\Main\layout\layout.xml` and its `layout - 1.xml`.
  - ArcadeMaster's Tools screen, boot intro, sounds, font and collection logos.
  - `theme.json`, with the label, idea and keys.
- **Install** with `python tools\New-ArcadeThemes.py --install <RetroFE root> --manifest <manifest dir>`. This:
  - copies each folder to `<RetroFE>\layouts\AM-<Name>`. It refuses E: and never replaces a folder it did not make.
  - adds the cabinet's own playlist banners and intro card.
  - draws a preview mock-up from sample media into `<manifest>\themes\AM-<Name>.png`.
  - registers each theme in `<manifest>\themes.json` and scores its artwork coverage with `Import-RetroFETheme.ps1` (in place, `-NoPreview`), so Tools → Themes lists it.
  - It does not touch `settings.conf`.
- **Tested** on the LEGENDS-am copy (2026-11-24): RetroFE started on each theme with `firstCollection = Arcades` and loaded every layout file with no errors in `log.txt`. `settings.conf` was restored byte for byte afterwards. One quirk on that machine: the 4K primary is display 0 at 200 %, and parts of the second-screen layout show on the primary. Stock ArcadeMaster does the same, so the new layouts don't cause it.

## Drive-In and Big Type, and animations for every theme (2026-11-29)

Two more arrangements from `tools\New-ArcadeThemes.py`, the two idea mock-ups that had no theme yet
(`Z:\ArcadeMaster\reports\themes\2026-11-27-ideas\theme-4-drive-in`, `theme-6-big-type`):

| Layout | What you see |
|---|---|
| **AM-DriveIn** (Drive-In) | The video on a big outdoor screen (a steel frame on two posts, NOW SHOWING on top) over the game's own art. The list is a row of tickets along the bottom; the chosen game sits in a marquee sign whose bulbs chase round it. Every 12 s an INTERMISSION card slides over the screen with the controls card, then the film comes back. Logo, year, maker, genre and players on the left; the story on a board on the right. |
| **AM-BigType** (Big Type) | The games' names are the list, in big bold words (DejaVu Sans Bold, free licence, `fonts\LICENSE_DEJAVU`) that glide as you scroll; the chosen one sits over a faint poster-size copy of itself that drifts slowly. The logo slides in from the right, the year rises in huge type, then players, genre and the controls card, one after another. Very long names are cut at the edge of the list. |

Both have the main menu (the shared hero show; Drive-In puts the chosen collection in a marquee sign with chasing
bulbs, Big Type writes its name poster-size behind the show; their characters flicker on like a projector lamp /
glide up), the boot intro, the second screen and every piece of per-game media the other themes show.

**Animations added everywhere** (`build_extras` for the AM-* themes, the same pieces in `layouts\ArcadeMaster`):
- attract mode: two black cinema bars slide in with PRESS ANY BUTTON TO PLAY (`onAttractEnter` / `onAttractExit`);
- the chosen list item breathes (its own `onIdle`, alpha only);
- easings: the fork knows linear, quadratic, cubic, quartic, quintic, sine, exponential and circular (in / out /
  in-out). `easeOutBack`, `easeInBack` and `easeOutBounce`, used in 595 places, silently ran LINEAR; they are now
  `easeOutQuintic` / `easeInCubic`.

**Rules learnt on the real build** (Surface, `D:\ArcadeMaster\build\retrofe-surface`):
- `onMenuIdle` is not an event. It is what a component plays when it has nothing to do and no `onIdle`, and it
  replays for as long as the list stands still. A `from=` in it restarts the fade every cycle (things blink); keep
  the start state in the attributes and in `onMenuScroll`. A component that has `onIdle` never plays `onMenuIdle`.
- `<set delay="..">` holds the start values while it waits.
- An `<item>`'s `onMenuEnter` does not play when a list opens (the page settles before the first frame), so a
  staggered list entrance is not possible that way; an `<item>`'s `onIdle` does play.
- `onAttract` is sent every frame during attract mode, so an animation there never gets past its first frame; use
  `onAttractEnter` / `onAttractExit`.
- A component on **layer 20 or higher is never drawn** (the log says "Component layer too large"); keep layers 0-19
  (the pedestal, 2026-11-29).
- **`useTextureCache="true"` only on short lists** (playlist banners, system tiles), never on a game list. The cache
  (`Image::textureCache_`) is one global table with no limit, emptied only when a game starts, at shutdown or on a
  theme reload. Browsing, and attract mode running all night without starting a game, keep adding every picture shown:
  on an 11,000-game list, gigabytes of graphics memory. A cap needs reference counting, because pictures on screen
  borrow the cached texture directly. It does remove the short stall when a list's covers load (the pedestal's Gallery:
  87-135 ms down to 0 ms), so it is worth it where the list is short.

**Tested** on a demo frontend made with `tools\New-FrontendSkeleton.py` and 30 made-up games with generated art and
colour-bar clips (nothing from the cabinets): main menu, game list, scrolling, the intermission, attract mode and
launch, at 1920x1080 and 1280x720. With `perfLog = 2` on the Surface (i7-11370H, RTX 3050 Ti, 60 Hz): p50 16.7 ms,
p95 at most 19 ms while scrolling and idling, and one frame over 25 ms in about 30 s (26-30 ms, the same as the
default layout's own odd spike).

## 3. BigBox themes: two routes

BigBox themes are WPF / XAML, which RetroFE can't run.

| Route | What it is | Cost |
|---|---|---|
| **A. BigBox as an alternative frontend mode** | Tools → "Frontend: RetroFE / BigBox". `Start-ArcadeMaster` launches `BigBox.exe` with the chosen theme (`LaunchBox\Data\BigBoxSettings.xml → Theme`), using the LaunchBox install already on D: and its platform data. Our wheel mapping, Dolphin switching, system settings and intro still apply. | small; themes run natively |
| **B. Port a BigBox theme's look into RetroFE** | Pull the theme's backgrounds, fonts and colour palette (Themes\<name>\Images, Fonts, XAML colour resources) into an ArcadeMaster skin. The layout structure (wheel / list / grid) is rebuilt per theme family, because XAML views don't translate one-to-one. | medium per theme family |

Recommendation: do 1 and 2 first, since that's direct reuse; then route A for BigBox, which is quick. Port individual favourites with route B where the look is worth it.

## Designing a theme with the frontend open (2026-11-27, docs/21 phase 4)

- Add `layoutHotReload = yes` to the frontend's `settings.conf` and start it. From then on, saving any `.xml`, `.png`,
  `.jpg`, `.txt` or `.conf` under the active layout's folder (`<frontend>\layouts\<layout>`) rebuilds the open page
  within about a second. The selected game, the filter and the scroll position stay.
- Leave it off on a cabinet in normal use: it is a look at the layout folder once a second, only worth it while designing.
- Without the setting, the cabinet link's `reload` command does the same once (a UDP text `reload` to 127.0.0.1:47802).
- The updater copies the repo's `layouts\ArcadeMaster` into the frontend only while the frontend is closed. While
  designing, edit the files under the frontend's own `layouts` folder, then copy what you keep back into the repo.
- Measured on RACE1 (GTX 1650, 1080p): a changed text in `layout.xml` was on screen 0.4 s after it was noticed.
## Game list views (2026-11-27)

The default game list (one game at a time, big video) stays the default. Four more views of the same lists can be
chosen in Cabinet Settings > MENUS > GAME LIST VIEW, or with `tools\Set-GameListView.ps1 -View <name>`:

| View | What you see | Folder |
|---|---|---|
| `wall` | fifteen picture tiles, the chosen game playing in the middle | `layouts\AM-GameWall` |
| `pitwall` | the preview fills the screen, the list is a timing tower down the left | `layouts\AM-PitWall` |
| `split` | the game on the left, the list down the middle, what it is and how often it was played here on the right | `layouts\AM-Split` |
| `cockpit` | the preview in the windscreen, a row of logos, the speedo, rev counter and wheel on a dash | `layouts\AM-Cockpit` |

A view changes the game lists only; the main menu, Tools and Settings keep the theme's look. `-View default` takes it
away again. With the frontend open the page is rebuilt at once.

**Per-system lists (2026-12-05).** The setting above covers the merged lists (the ones with `*.sub` files). A system's
own list keeps the default view unless Cabinet Settings > SYSTEM LISTS > VIEWS ON SYSTEM LISTS is on (off by default);
then every system has its own line that steps through the views. The switch and each system's choice are kept in
`manifest\game-list-views.json`. By hand: `tools\Set-GameListView.ps1 -SystemLists` lists the systems, and
`-Lists "Sega Model 2" -View cockpit` gives one of them a view.

**A logo in a white box with grey squares.** Some logos were saved from a picture site's preview, with the
"see-through" squares painted in. `python tools\Repair-CheckerLogos.py --retrofe <frontend>` lists them; add `--apply`
to take the squares out. The original is kept in `medium_artwork\logo_before_squares`.
## Three more themes: Orbit, Gallery, Cinema (2026-11-29)

James, 2026-11-29: "Beauty of themes and graphics. Surprise me with more themes and animations." Three more complete
layouts, made by `tools\New-MarathonThemes.py`. It loads `New-ArcadeThemes.py` read-only for the drawing kit, the
shared parts (hero main menu, touch second screen, Tools, intro, sounds) and the install / registry steps.

| Layout | Idea | What moves |
|---|---|---|
| **AM-Orbit** | The logos ride a glowing ring in perspective along the bottom, with the chosen game at the front. The video floats above the ring in a glass frame. The marquee, year and maker are on the left; the controls card and story on the right. | 13 slots on an ellipse whose size, brightness and layer follow depth, so turning the ring is the menu's own motion. A light runs round the ring every 9 s. The front glow breathes and flares on each scroll, the frame edge pulses, and a shine crosses the marquee. On a playlist change every layer slides at its own distance (parallax), with a light wipe across the screen. |
| **AM-Gallery** | A gallery wall: the video hangs as a framed painting (ivory mat, black and brass frame) under a spotlight. The details are on a museum label, and the box art stands on a glossy floor. | Box row: the chosen box stands tall and its neighbours step down and dim. Each box has a real mirror reflection (`reflection="bottom"`) that the floor fades out. A shine crosses the chosen box, the spotlight breathes, and the painting and label slide on playlist changes. |
| **AM-Cinema** | The video fills the whole screen, and the logos run along a ticker strip at the bottom. A big title block sits bottom left. The marquee is lit up top. | Shutters close to the middle and reopen on a playlist change (a scene cut) and close on launch. The title and controls card slide in when you stop, the underline under the chosen logo breathes and flares, a shine crosses the marquee, and the backdrop drifts until the video starts. After 8 s the story scrolls on a glass panel at the right. |

- **Fonts** (SIL Open Font License, files and licences in `tools\theme-fonts\`, copied into each theme's `fonts\`):
  Rajdhani (Orbit, plus the small text in Gallery and Cinema), DM Serif Display (the Gallery label), Bebas Neue (the
  Cinema title). Each theme's `README.md` has a CREDITS section.
- **Ideas only** came from open-source frontends: the Attract-Mode "Orbit" layout (slot size and brightness follow
  depth), ES-DE "Art Book Next" (focus pop with dimmed neighbours), Pegasus "gameOS" (short out-quart moves) and
  Attract-Mode pan-and-scan (the slow drift). They are GPL-3.0 or CC-BY-NC-SA, so none of their code or art is in here.
- **Long titles** use `reloadableScrollingText type="title" direction="horizontal"`. It stands still when the title
  fits and scrolls slowly when it does not. `showParenthesis = yes` keeps "(Data East set 1)" in titles, and a plain
  `reloadableText` would cut it off part-way, because `maxWidth` cuts text rather than shrinking it.

**Fork facts learned while building them** (worth knowing for any layout):
- **Layers are 0 to 19.** A component with `layer="20"` or higher is not drawn; the log says "Component layer too large".
- **Only these easings exist** (`Tween.cpp`): linear, and easeIn / easeOut / easeInOut of Quadratic, Cubic, Quartic,
  Quintic, Sine, Exponential and Circular. `easeOutBack` and `easeOutBounce` are *not* in the fork: they silently
  run as linear. The shared hero main menu uses them 60 times, so they are linear everywhere today. The new themes
  replace them with real easings in their own copies. ArcadeMaster's own copy is left to its owner.
- **`additive="true"`** on an `<image>` draws it as light (SDL add blending). That is right for glows, shines and wipes,
  and costs nothing extra.
- **`reflection="bottom"`** (with `reflectionDistance`, `reflectionScale`, `reflectionAlpha`) mirrors any picture, menu
  items included, at the cost of one more draw of the same texture.
- **Playlist events have a direction:** `onPlaylistNextEnter` / `onPlaylistPrevEnter` run *before* the switch,
  `onPlaylistNextExit` / `onPlaylistPrevExit` after it, then `onPlaylistEnter`. The fork waits for each step to end
  (`pageIdle`), so keep them short (0.12 s out, 0.34 s in), or the playlist key feels slow.
- **`useTextureCache="true"` on the `<menu>`** keeps the item pictures. In Gallery it took a playlist switch from 87 to
  135 ms of cover loading down to 0 ms.
- Soft pictures (gradients, glows, the spotlight) are drawn small (for example 480x270) and stretched to full screen
  by the GPU. They look the same and load in a fraction of the time. Each theme's own art is 0.06 to 0.19 MB.

**Tested** (2026-11-29, pedestal, in a test copy at `C:\am-work\themes-test` with 22 Arcades games, the cabinet's own
RetroFE build, 4K output). Scrolling 70 games fast, switching playlists both ways, a launch and a return were each run
with `perfLog = 2`. The ArcadeMaster layout in the same test copy is the baseline:

| Layout | Frames | Worst frame | Frames over 33 ms | 2 s windows with a frame over 25 ms |
|---|---|---|---|---|
| ArcadeMaster (baseline) | 2540 | 237 ms (list start) | 14 | 19 / 22 |
| AM-Orbit | 2580 | 62 ms (playlist switch, video restart) | 6 | 2 / 22 |
| AM-Gallery (texture cache) | 2570 | 31 ms | 0 | 2 / 22 |
| AM-Cinema | 2594 | 29 ms | 0 | 6 / 22 |

Orbit's first run had a single 420 ms step while the logos were first read from disk; it did not come back when the
run was repeated. The remaining 25 to 30 ms frames come with a new preview video starting and appear in every layout.

**Install** (does not touch `settings.conf`):
`python tools\New-MarathonThemes.py --install <RetroFE root> --manifest <manifest dir>`. It copies each theme, adds
the cabinet's playlist banners and intro, links the hero main-menu art (junctions, like `New-MenuHeroArt.py`) and
registers the theme in `themes.json`, so Tools > Themes lists it.

## Three more themes: Broadcast, Hand, Magazine (2026-11-30)

James, 2026-11-30: "lets paint some beautiful themes please and swap between them with legit example games". Three
more layouts made by `tools\New-StudioThemes.py`. It loads `New-MarathonThemes.py` read-only (which loads
`New-ArcadeThemes.py`), so the drawing kit, shared parts, build, install and registry are the same.

| Layout | Idea | What moves |
|---|---|---|
| **AM-Broadcast** | Sports / esports TV graphics: the video in a chamfered frame with a pulsing LIVE tag and a score box (year, players), the list a stack of slanted glass bars on the right, the title in a lower third, the story as a news ticker along the bottom. | The chosen bar is a magenta gradient that steps out, flares on every scroll and breathes. The frame's edge light breathes, a light sweeps the lower third, a slanted wipe crosses the screen on a playlist change, and the panels slide at different distances. |
| **AM-Hand** | The games are dealt as a fanned hand of cards along the bottom (eleven slots on an arc). The chosen card stands upright, raised, under a warm glow. The video sits above in a gold frame; marquee and details on the left, controls card and story on the right. | Menu items carry `angle`, so the logos turn with the fan as they move from card to card. On a playlist change the whole hand drops away and is dealt back in, the outer cards last. A glint crosses the gold frame. |
| **AM-Magazine** | An editorial cover: the game's own fanart is the cover photo at full strength, the masthead across the top, the genre as a kicker, the title as the cover line (DM Serif Display), the box art pasted in at 5 degrees, the video as an inset print, the list as the table of contents with page numbers. | The box art drops onto the cover with its shadow when you stop, the FREE PLAY burst turns slowly, the contents underline flares on scroll, and a light sweeps across like a turning page on a playlist change. |

- **Fonts:** Bebas Neue, Rajdhani, DM Serif Display (all SIL Open Font License, already in `tools\theme-fonts\`).
- **Fork facts used:** `angle` works on menu items and on plain images (the hand of cards, the tilted box art, the
  slanted wipe); a tween between slots moves the angle with position and size.
- **Tested** on the Surface's theme-test frontend with today's RetroFE build (d56c439): a "Classics" list of 25 real
  arcade games with their real logos, marquees, box art, fanart and gameplay videos from `Z:\ArcadeMaster\art`, 1920 x
  1080. All 14 themes were captured on Pac-Man, 1942 and R-Type for a side-by-side page.
- **Install** like the others:
  `python tools\New-StudioThemes.py --install <RetroFE root> --manifest <manifest dir>`.
