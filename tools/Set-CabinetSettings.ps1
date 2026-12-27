<#
.SYNOPSIS
  Every cabinet / frontend setting for Tools > Cabinet Settings (the Windows switches stay in Set-CabinetSystem.ps1).
  Grouped, each with its current value. On/off settings flip; the others step through presets on every press
  (attract mode 0 / 20 / 60 / 120 s ...). Every write changes one key and backs the file up once next to itself
  (<file>.am-bak) - see lib\AmSettings.ps1.

    CABINET          cabinetType (cycles the types), the mode in use (cabinet-mode.json, shown only),
                     cabinetFollowHardware, cabinetShowAllModes
    SCREEN AND SOUND second screen (numScreens via Set-RetroFEScreens), preview videos (videoEnable),
                     video volume, menu sounds
    MENUS            game story panel, special-control reminders (manifest\ui.json -> Set-LayoutUi.ps1),
                     attract mode start / next game (attractModeTime / attractModeNextTime),
                     force feedback (ffb), performance log (perfLog)
    SYSTEM LISTS     a game list view for one system's own list (manifest\game-list-views.json): a switch, off by
                     default, and with it on one line per system to step through the views
    LIGHTS AND DECK  button lights (LEDBlinkyDirectory: off = the line is commented out, the path is kept),
                     lights off when the arcade closes (LEDBlinkyCloseOnExit), Stream Deck on/off (ui.json),
                     Stream Deck idle dim (tools\streamdeck\deck.json idleDimMinutes)
    RESET            restore defaults (every setting that has one; hardware-dependent ones are left alone)
.EXAMPLE
  Set-CabinetSettings.ps1 -List                                  # JSON: id, group, label, detail, kind, value, on
  Set-CabinetSettings.ps1 -Set attractModeTime=toggle            # next preset
  Set-CabinetSettings.ps1 -Set story=off,attractModeTime=60
  Set-CabinetSettings.ps1 -Defaults
#>
param(
  [switch]$List,
  [string[]]$Set,
  [switch]$Defaults,
  [string]$RetroFE = 'D:\ArcadeMaster\frontend\DRIVE-coinops',
  [string]$ManifestDir = 'D:\ArcadeMaster\manifest',
  [switch]$NoProcess          # never start or stop the Stream Deck helper (scripts / tests)
)
$ErrorActionPreference = 'Stop'
$t = $PSScriptRoot
. (Join-Path $t 'lib\AmSettings.ps1'); . (Join-Path $t 'lib\CabinetTypes.ps1')
$sc = Join-Path $RetroFE 'settings.conf'
$deckCfg = Join-Path $t 'streamdeck\deck.json'; $deckPy = Join-Path $t 'streamdeck\amdeck.py'
$cab = $null; $cf = Join-Path $ManifestDir 'cabinet.json'; if (Test-Path $cf) { $cab = Get-Content $cf -Raw | ConvertFrom-Json }
function Conf([string]$k) { Get-AmConf $sc $k }
# Shared settings (catalog\frontend-settings\common.conf amSharedKeys) are written to settings8.conf at every start and
# win over settings.conf, so the same on every cabinet. This cabinet's OWN choice for one of them lives in
# settings9.conf, which RetroFE reads after settings8.conf (James 2026-11-29: shared 60 s attract everywhere, and
# Cabinet Settings can still change it on one cabinet). Back to the shared value = the key leaves settings9.conf.
$s8 = Join-Path $RetroFE 'settings8.conf'; $s9 = Join-Path $RetroFE 'settings9.conf'
function SharedConf([string]$k) { $v = Get-AmConf $s8 $k; if ($null -eq $v) { $v = Conf $k }; $v }
function OwnConf([string]$k) { Get-AmConf $s9 $k }
function EffConf([string]$k) { $v = OwnConf $k; if ($null -eq $v) { $v = SharedConf $k }; $v }
function SetOwnConf([string]$k, [string]$v) {
  if ("$v" -eq "$(SharedConf $k)") { if (Test-Path $s9) { [void](Remove-AmConfKey $s9 $k) }; return }
  if (-not (Test-Path $s9)) { [IO.File]::WriteAllText($s9, "# this cabinet's own choices for shared settings (Tools > Cabinet Settings); read after settings8.conf`r`n", (New-Object Text.UTF8Encoding $false)) }
  [void](Set-AmConf $s9 $k $v)
}
function SharedTag([string]$k) { if ($null -ne (OwnConf $k)) { ' (this cabinet)' } else { ' (shared)' } }
function SetConf([string]$k, [string]$v) { [void](Set-AmConf $sc $k $v) }
function IsYes($v) { "$v" -match '^(yes|true|1|on)$' }
function SetUi([string]$k, $v) {
  $u = Read-AmUi $ManifestDir; $u[$k] = $v; [void](Write-AmUi $ManifestDir $u)
  $o = & (Join-Path $t 'Set-LayoutUi.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir 6>&1 3>&1 | Out-String
  if ($o -match 'WARNING|left as it is|not valid') { return ' - ' + (($o -split "`r?`n" | Where-Object { $_ -match 'left as it is|not valid|cannot' } | Select-Object -First 1).Trim()) }
  return ''
}
function Get-DeckProcs { @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue | Where-Object { "$($_.CommandLine)" -match 'amdeck\.py' }) }
$ledDefault = Join-Path $RetroFE 'LEDBlinky'
function Seconds($v) { if ([int]$v -eq 0) { 'OFF' } else { "$v s" } }

# kind: switch (get -> bool, set gets a bool) | cycle (presets; get -> value) | info (shown only) | action
# default: what Restore defaults puts back ($null = left alone: it depends on the hardware)
$S = [ordered]@{}
$S.cabinetType = @{ group = 'CABINET'; label = 'CABINET TYPE'; detail = 'What this cabinet is - boot intro, menus and theme per mode follow it'; kind = 'cycle'
  presets = @(Get-AmCabinetChoices); default = 'auto'
  get = { $v = Conf 'cabinetType'; if ($v) { $v.ToLower() } else { 'auto' } }
  show = { param($v) $r = Resolve-AmCabinetType $v $cab '' ''; $short = (@($r.parts) | ForEach-Object { $script:AmCabinetTypes[$_].short }) -join ' + '; if ($v -eq 'auto') { "AUTO: $short" } else { $short } }
  set = { param($v) SetConf 'cabinetType' $v; 'boot intro, menus and theme follow at the next start' } }
$S.cabinetMode = @{ group = 'CABINET'; label = 'MODE IN USE'; kind = 'info'
  detail = $(try { $cm = Get-Content (Join-Path $ManifestDir 'cabinet-mode.json') -Raw | ConvertFrom-Json; "$($cm.reason)" } catch { 'decided at every start (Set-CabinetMode)' })
  get = { try { "$((Get-Content (Join-Path $ManifestDir 'cabinet-mode.json') -Raw | ConvertFrom-Json).effective)" } catch { '?' } }
  show = { param($v) "$v".ToUpper() }
  set = { param($v) 'set at every start from the cabinet type and the controls plugged in' } }
$S.cabinetLink = @{ group = 'CABINET'; label = 'CABINET LINK'; detail = 'While nobody is here, follow a similar cabinet: same game selected, and join its game after a 10 s countdown (touch STAY HERE to cancel)'; kind = 'switch'; default = $true
  get = { IsYes (Conf 'linkEvents') }
  set = { param($on) SetConf 'linkEvents' $(if ($on) { 'yes' } else { 'no' }); 'from the next start of the frontend' } }
$S.followHardware = @{ group = 'CABINET'; label = 'FOLLOW THE HARDWARE'; detail = 'Wheel unplugged and a flight stick in? The cabinet becomes a flight cab'; kind = 'switch'; default = $true
  get = { "$(Conf 'cabinetFollowHardware')" -notmatch '^(no|false|0)$' }
  set = { param($on) SetConf 'cabinetFollowHardware' $(if ($on) { 'yes' } else { 'no' }); 'applies at the next start' } }
$S.showAllModes = @{ group = 'CABINET'; label = 'SHOW EVERY MODE'; detail = 'Main menu lists Racing / Flight / Light gun even when their controls are not plugged in'; kind = 'switch'; default = $false
  get = { IsYes (Conf 'cabinetShowAllModes') }
  set = { param($on) SetConf 'cabinetShowAllModes' $(if ($on) { 'yes' } else { 'no' }); 'applies at the next start' } }

$nDisp = if ($cab) { @($cab.capabilities.displays).Count } else { 0 }
$S.secondScreen = @{ group = 'SCREEN AND SOUND'; label = 'SECOND SCREEN'; detail = "Marquee, game header and touch buttons on the second display ($nDisp display$(if ($nDisp -ne 1) { 's' }) connected)"; kind = 'switch'
  get = { [int]("0" + (Conf 'numScreens')) -ge 2 }
  set = { param($on)
    $a = @{ RetroFE = $RetroFE; Cabinet = $cf }; if (-not $on) { $a.Single = $true }
    & (Join-Path $t 'Set-RetroFEScreens.ps1') @a 6>&1 | Out-Null
    $now = [int]("0" + (Conf 'numScreens'))
    if ($on -and $now -lt 2) { 'only one display is connected' } else { "numScreens = $now" } } }
$S.videoEnable = @{ group = 'SCREEN AND SOUND'; label = 'PREVIEW VIDEOS'; detail = 'Game videos play in the menus (off helps a slow PC)'; kind = 'switch'; default = $true
  get = { (Conf 'videoEnable') -notmatch '^(no|false|0)$' }
  set = { param($on) SetConf 'videoEnable' $(if ($on) { 'yes' } else { 'no' }); '' } }
$S.videoVolume = @{ group = 'SCREEN AND SOUND'; label = 'VIDEO VOLUME'; detail = 'Sound of the preview video in the game list'; kind = 'cycle'; presets = @(100, 50, 25, 0); default = 100
  get = { [int](Read-AmUi $ManifestDir).videoVolume }
  show = { param($v) if ([int]$v -eq 0) { 'MUTED' } else { "$v %" } }
  set = { param($v) 'layout updated' + (SetUi 'videoVolume' ([int]$v)) } }
$S.menuSounds = @{ group = 'SCREEN AND SOUND'; label = 'MENU SOUNDS'; detail = 'Clicks and swooshes when you move and select in the menus'; kind = 'switch'; default = $true
  get = { [bool](Read-AmUi $ManifestDir).menuSounds }
  set = { param($on) 'layout updated' + (SetUi 'menuSounds' $on) } }
# the bezel layer (src\panel\BezelLayer.cs): AmPanel draws the system's bezel round standalone emulators (Mesen 2,
# Flycast, PCSX2, Dolphin, Supermodel). AmPanel.json "BezelLayer": "off" = the game fills the screen instead; read at
# every game start. One system off: systems-cabinet.json {"<system>": {"bezel": false}} (docs/15-emulators.md).
$S.bezelLayer = @{ group = 'SCREEN AND SOUND'; label = 'BEZELS ROUND STANDALONE EMULATORS'; detail = 'The console''s bezel round Mesen, Flycast, PCSX2, Dolphin and Supermodel games, as RetroArch games have'; kind = 'switch'; default = $true
  get = { $v = $null; $f = Join-Path (Split-Path $ManifestDir) 'AmPanel.json'; if (Test-Path $f) { $v = (Get-Content $f -Raw | ConvertFrom-Json).BezelLayer }; "$v" -ne 'off' }
  set = { param($on)
    $f = Join-Path (Split-Path $ManifestDir) 'AmPanel.json'
    $cfg = [ordered]@{}; if (Test-Path $f) { foreach ($p in (Get-Content $f -Raw | ConvertFrom-Json).PSObject.Properties) { $cfg[$p.Name] = $p.Value } }
    $cfg['BezelLayer'] = $(if ($on) { 'on' } else { 'off' }); $cfg | ConvertTo-Json | Set-Content $f -Encoding ascii
    'from the next game' } }
# MAME's own options in every MAME this cabinet uses (wheelmap\targets\<PC>.json "mame" roots, as Set-CabinetSystem's
# game bezels). James 2026-12-26: the CRT look is an option, modern stays the default, and 4:3 games keep their bezel
# (bgfx draws the layout artwork too). Low latency: one frame less between the wheel and the picture, approved for all.
function Get-MameInis {
  $tf = Join-Path $t "wheelmap\targets\$env:COMPUTERNAME.json"; if (-not (Test-Path $tf)) { $tf = Join-Path $t 'wheelmap\targets\default.json' }
  @((Get-Content $tf -Raw | ConvertFrom-Json).mame | ForEach-Object { Join-Path $_.root 'mame.ini' } | Where-Object { Test-Path -LiteralPath $_ })
}
function Get-MameOpt([string]$k) { $i = @(Get-MameInis); if (-not $i) { return $null }; $m = Select-String -LiteralPath $i[0] -Pattern "^$k\s+(.*?)\s*$" | Select-Object -First 1; if ($m) { $m.Matches[0].Groups[1].Value } else { $null } }
function Set-MameOpt([hashtable]$kv) {
  $n = 0
  foreach ($i in Get-MameInis) {
    $l = @(Get-Content -LiteralPath $i)
    foreach ($k in $kv.Keys) { $hit = $false; $l = @($l | ForEach-Object { if ($_ -match "^$k\s") { $hit = $true; "{0,-26}{1}" -f $k, $kv[$k] } else { $_ } }); if (-not $hit) { $l += ("{0,-26}{1}" -f $k, $kv[$k]) } }
    Set-Content -LiteralPath $i $l -Encoding ASCII; $n++
  }
  $n
}
$S.mameScreenLook = @{ group = 'SCREEN AND SOUND'; label = 'MAME SCREEN LOOK'; detail = 'MODERN: sharp, smoothed picture. CRT: scanlines and a curved tube, like the original arcade monitor. Bezels stay round 4:3 games either way'; kind = 'cycle'; presets = @('modern', 'crt'); default = 'modern'
  get = { if ("$(Get-MameOpt 'bgfx_screen_chains')" -match 'crt') { 'crt' } else { 'modern' } }
  show = { param($v) "$v".ToUpper() }
  set = { param($v)
    $n = if ($v -eq 'crt') { Set-MameOpt @{ video = 'bgfx'; bgfx_screen_chains = 'crt-geom' } } else { Set-MameOpt @{ video = 'auto'; bgfx_screen_chains = 'default' } }
    "$n MAME install(s), from the next game" } }
$S.mameLowLatency = @{ group = 'SCREEN AND SOUND'; label = 'MAME LOW LATENCY'; detail = 'MAME shows each frame as soon as it is drawn: one frame less between the controls and the picture'; kind = 'switch'; default = $true
  get = { "$(Get-MameOpt 'lowlatency')" -eq '1' }
  set = { param($on) $n = Set-MameOpt @{ lowlatency = $(if ($on) { '1' } else { '0' }) }; "$n MAME install(s), from the next game" } }

$S.story =@{ group = 'MENUS'; label = 'GAME STORY PANEL'; detail = 'After 8 s on a game, its story scrolls over the video'; kind = 'switch'; default = $true
  get = { [bool](Read-AmUi $ManifestDir).story }
  set = { param($on) 'layout updated' + (SetUi 'story' $on) } }
# how the game lists look (tools\Set-GameListView.ps1): the default, or one of the views built from the theme mock-ups
$S.gameListView = @{ group = 'MENUS'; label = 'GAME LIST VIEW'; detail = 'DEFAULT: one game at a time. WALL: fifteen picture tiles, the chosen game playing in the middle. PITWALL: the preview fills the screen, the list is a tower on the left. SPLIT: the game on the left, what it is and how often it was played here on the right. COCKPIT: the preview in the windscreen, a row of logos, the gauges and wheel on a dash'; kind = 'cycle'; presets = @('default', 'wall', 'pitwall', 'split', 'cockpit'); default = 'default'
  get = { "$(& (Join-Path $t 'Set-GameListView.ps1') -RetroFE $RetroFE -Current)".Trim() }
  show = { param($v) "$v".ToUpper() }
  set = { param($v) $o = & (Join-Path $t 'Set-GameListView.ps1') -RetroFE $RetroFE -View $v 6>&1 | Out-String; (($o.Trim() -split "`r?`n") | Select-Object -Last 1) } }
$S.controlHints = @{ group = 'MENUS'; label = 'SPECIAL-CONTROL REMINDERS'; detail = 'Banner for trackball, spinner, gun, wheel and 4-way games'; kind = 'switch'; default = $true
  get = { [bool](Read-AmUi $ManifestDir).controlHints }
  set = { param($on) 'layout updated' + (SetUi 'controlHints' $on) } }
# a game with no menu video records one while it is played (tools\Record-GameClip.ps1, from the game hooks)
$S.recordClips = @{ group = 'MENUS'; label = 'RECORD GAME VIDEOS'; detail = 'A game without a preview video records 45 s of play the first time it runs, and that becomes its video'; kind = 'switch'; default = $true
  get = { [bool](Read-AmUi $ManifestDir).recordClips }
  set = { param($on) $u = Read-AmUi $ManifestDir; $u.recordClips = [bool]$on; Write-AmUi $ManifestDir $u; '' } }
# the players filmed on the cabinet's camera during every game (tools\Record-PlayerCam.ps1), with a CAMERA ON sign on
# the menu while it is on (tools\Set-CameraSign.ps1). James 2026-12-26: a switch here and a sign on screen.
$S.playerCam = @{ group = 'MENUS'; label = 'PLAYER CAMERA'; detail = 'Films the players on the cabinet camera during every game, with the game picture, and keeps the loudest moments as highlights. A CAMERA ON sign shows on the menu while it is on'; kind = 'switch'; default = $true
  get = { [bool](Read-AmUi $ManifestDir).playerCam }
  set = { param($on) $u = Read-AmUi $ManifestDir; $u.playerCam = [bool]$on; [void](Write-AmUi $ManifestDir $u)
    $o = & (Join-Path $t 'Set-CameraSign.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir 6>&1 | Out-String; (($o.Trim() -split "`r?`n") | Select-Object -Last 1) } }
$sharedAttract = "$(SharedConf 'attractModeTime')"; $sharedAttract = if ($sharedAttract -match '^\d+$') { [int]$sharedAttract } else { 60 }
$sharedNext = "$(SharedConf 'attractModeNextTime')"; $sharedNext = if ($sharedNext -match '^\d+$') { [int]$sharedNext } else { 20 }
$S.attractModeTime = @{ group = 'MENUS'; label = 'ATTRACT MODE'; detail = "Idle time before the menus start browsing by themselves. Shared: $sharedAttract s on every cabinet; a change here is for this cabinet only"; kind = 'cycle'; presets = @(0, 20, 60, 120); default = $sharedAttract
  get = { $v = EffConf 'attractModeTime'; if ($v -match '^\d+$') { [int]$v } else { 0 } }
  show = { param($v) (Seconds $v) + (SharedTag 'attractModeTime') }
  set = { param($v) SetOwnConf 'attractModeTime' "$v"; '' } }
$S.attractModeNextTime = @{ group = 'MENUS'; label = 'ATTRACT MODE NEXT GAME'; detail = "How long attract mode stays on each game. Shared: $sharedNext s on every cabinet; a change here is for this cabinet only"; kind = 'cycle'; presets = @(10, 20, 60, 120); default = $sharedNext
  get = { $v = EffConf 'attractModeNextTime'; if ($v -match '^\d+$') { [int]$v } else { 0 } }
  show = { param($v) (Seconds $v) + (SharedTag 'attractModeNextTime') }
  set = { param($v) SetOwnConf 'attractModeNextTime' "$v"; '' } }
$hasFfb = $cab -and @($cab.devices | Where-Object { $_.ffb }).Count
if ($hasFfb -or (IsYes (Conf 'ffb'))) {
  $S.ffb = @{ group = 'MENUS'; label = 'FORCE FEEDBACK IN MENUS'; detail = 'Centre spring, detent ticks and a thunk on select - released when a game starts'; kind = 'switch'
    get = { IsYes (Conf 'ffb') }
    set = { param($on) SetConf 'ffb' $(if ($on) { 'yes' } else { 'no' }); if ($on -and -not (Conf 'ffbDevice')) { SetConf 'ffbDevice' 'G29'; 'ffbDevice = G29' } else { '' } } }
  # bass shakers from the game sound (tools\tactile\Set-ShakerAudio.ps1, state in manifest\tactile.json)
  $tj = Join-Path $ManifestDir 'tactile.json'
  $sa = Join-Path $t 'tactile\Set-ShakerAudio.ps1'
  $S.shakers = @{ group = 'MENUS'; label = 'BASS SHAKERS'; detail = 'Game sound to the shaker amp as well as the speakers (needs the shakers'' USB sound card)'; kind = 'switch'
    get = { (Test-Path $tj) -and [bool]((Get-Content $tj -Raw | ConvertFrom-Json).on) }
    set = { param($on)
      $st = if (Test-Path $tj) { Get-Content $tj -Raw | ConvertFrom-Json } else { $null }
      $str = if ($st -and $st.strength) { [int]$st.strength } else { 70 }
      $o = if ($on) { & powershell -NoProfile -ExecutionPolicy Bypass -File $sa -Apply -Strength $str -ManifestDir $ManifestDir 2>&1 } else { & powershell -NoProfile -ExecutionPolicy Bypass -File $sa -Off -ManifestDir $ManifestDir 2>&1 }
      (($o | Select-Object -Last 1) -replace '^.*?:\s*', '') } }
  $S.shakerStrength = @{ group = 'MENUS'; label = 'BASS SHAKER STRENGTH'; detail = 'How hard the shakers kick (shaker amp gain set in VoiceMeeter)'; kind = 'cycle'; presets = @(100, 70, 50, 30); default = 70
    get = { if (Test-Path $tj) { $s = Get-Content $tj -Raw | ConvertFrom-Json; if ($s.strength) { [int]$s.strength } else { 70 } } else { 70 } }
    show = { param($v) "$v %" }
    set = { param($v)
      $st = if (Test-Path $tj) { Get-Content $tj -Raw | ConvertFrom-Json } else { [pscustomobject]@{ on = $false } }
      $st | Add-Member -Force -NotePropertyName strength -NotePropertyValue ([int]$v)
      if ($st.on) { $o = & powershell -NoProfile -ExecutionPolicy Bypass -File $sa -Apply -Strength ([int]$v) -ManifestDir $ManifestDir 2>&1; (($o | Select-Object -Last 1) -replace '^.*?:\s*', '') }
      else { New-Item -ItemType Directory -Force $ManifestDir | Out-Null; $st | ConvertTo-Json | Set-Content $tj -Encoding utf8; "kept for when the shakers are switched on" } } }
}
$S.perfLog = @{ group = 'MENUS'; label = 'PERFORMANCE LOG'; detail = 'Frame times, p99 and hitches written to log.txt every 10 s'; kind = 'switch'; default = $false
  get = { [int]("0" + (Conf 'perfLog')) -gt 0 }
  set = { param($on) SetConf 'perfLog' $(if ($on) { '10' } else { '0' }); '' } }

# The same views for the per-system lists (MAME, Sega Model 2 ...). James 2026-12-05: "allow for it in settings, off by
# default, a selection list of systems to apply and what theme to apply to each". <ManifestDir>\game-list-views.json holds
# the switch and each system's choice; the choices are kept while the switch is off and come back when it goes on.
$glv = Join-Path $t 'Set-GameListView.ps1'; $slvFile = Join-Path $ManifestDir 'game-list-views.json'
function Get-Slv { $o = @{ on = $false; lists = @{} }
  if (Test-Path -LiteralPath $slvFile) { try { $j = Get-Content -LiteralPath $slvFile -Raw | ConvertFrom-Json; $o.on = [bool]$j.on; if ($j.lists) { foreach ($q in $j.lists.PSObject.Properties) { $o.lists[$q.Name] = [string]$q.Value } } } catch { } }
  $o }
function Save-Slv($o) { ([ordered]@{ on = [bool]$o.on; lists = $o.lists }) | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $slvFile -Encoding ascii }
function Set-SlvView([string[]]$names, [string]$v) { $o = & $glv -RetroFE $RetroFE -Lists $names -View $v 6>&1 | Out-String; (($o.Trim() -split "`r?`n") | Select-Object -Last 1) }
function Get-SlvOne([string]$name) { $v = (Get-Slv).lists[$name]; if ($v) { $v } else { 'default' } }
function Set-SlvOne([string]$name, [string]$v) { $o = Get-Slv; if ($v -eq 'default') { $o.lists.Remove($name) } else { $o.lists[$name] = $v }; Save-Slv $o; Set-SlvView @($name) $v }
$sysLists = @(); try { $sysLists = @(& $glv -RetroFE $RetroFE -SystemLists) } catch { }
if ($sysLists) {
  $S.systemListViews = @{ group = 'SYSTEM LISTS'; label = 'VIEWS ON SYSTEM LISTS'; detail = 'A system''s own list (MAME, Sega Model 2 ...) can have a view too. ON: a line for each system appears below - step each one through the views. OFF: every system list has the default look; your choices are kept'; kind = 'switch'; default = $false
    get = { (Get-Slv).on }
    set = { param($on) $o = Get-Slv; $o.on = [bool]$on; Save-Slv $o
      if (-not $on) { [void](Set-SlvView $sysLists 'default'); return 'every system list has the default look again' }
      $n = 0; foreach ($v in @($o.lists.Values | Select-Object -Unique)) { $names = @($sysLists | Where-Object { $o.lists[$_] -eq $v }); if ($names) { [void](Set-SlvView $names $v); $n += $names.Count } }
      if ($n) { "$n system list$(if ($n -ne 1) { 's' }) got the view chosen before" } else { 'pick a view for each system below' } } }
  if ((Get-Slv).on) {
    foreach ($n in $sysLists) {
      $q = $n -replace "'", "''"
      $S['sysView_' + ($n -replace '[^A-Za-z0-9]', '_')] = @{ group = 'SYSTEM LISTS'; label = $n.ToUpper(); detail = "How the $n list looks: DEFAULT, WALL, PITWALL, SPLIT or COCKPIT"; kind = 'cycle'; presets = @('default', 'wall', 'pitwall', 'split', 'cockpit')
        get = [scriptblock]::Create("Get-SlvOne '$q'"); show = { param($v) "$v".ToUpper() }
        set = [scriptblock]::Create("param(`$v) Set-SlvOne '$q' `$v") }
    }
  }
}

$S.buttonLights = @{ group = 'LIGHTS AND DECK'; label = 'BUTTON LIGHTS (LEDBLINKY)'; detail = 'LEDBlinky lights the buttons each game uses'; kind = 'switch'
  get = { [bool](Conf 'LEDBlinkyDirectory') }
  set = { param($on)
    if (-not $on) { if (Set-AmConfCommented $sc 'LEDBlinkyDirectory' $true) { 'LEDBlinkyDirectory switched off (the path stays in settings.conf)' } else { 'already off' }; return }
    $kept = Get-AmConfCommented $sc 'LEDBlinkyDirectory'
    if ($kept) { [void](Set-AmConfCommented $sc 'LEDBlinkyDirectory' $false); "LEDBlinkyDirectory = $kept" + $(if (-not (Test-Path (Join-Path $kept 'LEDBlinky.exe'))) { ' - LEDBlinky.exe is not there' } else { '' }) }
    elseif (Test-Path (Join-Path $ledDefault 'LEDBlinky.exe')) { SetConf 'LEDBlinkyDirectory' $ledDefault; "LEDBlinkyDirectory = $ledDefault" }
    else { 'no LEDBlinky found - install it into the frontend''s LEDBlinky folder first' } } }
$S.lightsEngine = @{ group = 'LIGHTS AND DECK'; label = 'BUTTON LIGHTS ENGINE'; detail = 'LEDBlinky, or ArcadeMaster''s own AmPanel: faster, buttons glow while held, game lamps on the buttons, attract animations'; kind = 'cycle'
  presets = @('LEDBlinky', 'ArcadeMaster'); default = 'LEDBlinky'
  get = { $c = Conf 'LEDBlinkyDirectory'; if ($c -and $c.TrimEnd('\') -ieq (Join-Path (Split-Path $ManifestDir) 'ampanel-shim')) { 'ArcadeMaster' } else { 'LEDBlinky' } }
  set = { param($v) (& (Join-Path $PSScriptRoot 'Set-ButtonLights.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -Engine $v 6>&1 | Out-String).Trim() } }
$amCfg = Join-Path (Split-Path $ManifestDir) 'AmPanel.json'
$S.lightsAttract = @{ group = 'LIGHTS AND DECK'; label = 'ATTRACT LIGHTS'; detail = 'What the buttons do while the arcade is idle (ArcadeMaster engine): a rainbow chase, the game''s colours breathing, or dancing to the music'; kind = 'cycle'
  presets = @('chase', 'breathe', 'audio'); default = 'chase'
  get = { $v = $null; if (Test-Path $amCfg) { $v = (Get-Content $amCfg -Raw | ConvertFrom-Json).AttractAnimation }; if ($v) { "$v".ToLower() } else { 'chase' } }
  show = { param($v) switch ("$v") { 'breathe' { 'BREATHE' } 'audio' { 'TO THE MUSIC' } default { 'CHASE' } } }
  set = { param($v)
    $cfg = [ordered]@{}; if (Test-Path $amCfg) { foreach ($p in (Get-Content $amCfg -Raw | ConvertFrom-Json).PSObject.Properties) { $cfg[$p.Name] = $p.Value } }
    $cfg['AttractAnimation'] = "$v"; $cfg | ConvertTo-Json | Set-Content $amCfg -Encoding ascii
    # the running AmPanel takes it now (else at its next start)
    try { $c = New-Object IO.Pipes.NamedPipeClientStream('.', 'ArcadeMaster.Panel', [IO.Pipes.PipeDirection]::InOut); $c.Connect(500); $w = New-Object IO.StreamWriter($c); $w.AutoFlush = $true; $w.WriteLine("{`"cmd`":`"attract`",`"kind`":`"$v`",`"noreply`":true}"); $c.Dispose(); 'AmPanel updated' } catch { 'saved - AmPanel takes it at its next start' } } }
$S.speech = @{ group = 'LIGHTS AND DECK'; label = 'ANNOUNCE THE GAME'; detail = 'A voice says "Now playing ..." with the game''s real name when it starts'; kind = 'switch'; default = $false
  get = { $v = $null; if (Test-Path $amCfg) { $v = (Get-Content $amCfg -Raw | ConvertFrom-Json).Speech }; "$v" -eq 'start' }
  set = { param($on)
    $v = if ($on) { 'start' } else { 'off' }
    $cfg = [ordered]@{}; if (Test-Path $amCfg) { foreach ($p in (Get-Content $amCfg -Raw | ConvertFrom-Json).PSObject.Properties) { $cfg[$p.Name] = $p.Value } }
    $cfg['Speech'] = $v; $cfg | ConvertTo-Json | Set-Content $amCfg -Encoding ascii
    try { $c = New-Object IO.Pipes.NamedPipeClientStream('.', 'ArcadeMaster.Panel', [IO.Pipes.PipeDirection]::InOut); $c.Connect(500); $w = New-Object IO.StreamWriter($c); $w.AutoFlush = $true; $w.WriteLine("{`"cmd`":`"attract`",`"speech`":`"$v`",`"noreply`":true}"); $c.Dispose(); 'AmPanel updated' } catch { 'saved - AmPanel takes it at its next start' } } }
# the Pixelcade LED marquee (tools\Set-Marquee.ps1): on = AmPanel finds Pixelcade and drives it (automatic at every boot);
# off = AmPanel leaves it alone. Only matters with the ArcadeMaster engine - with LEDBlinky, LEDBlinky drives it.
$S.marquee = @{ group = 'LIGHTS AND DECK'; label = 'LED MARQUEE (PIXELCADE)'; detail = 'The Pixelcade marquee shows the selected game; found automatically when one is connected'; kind = 'switch'; default = $true
  get = { $v = $null; if (Test-Path $amCfg) { $v = (Get-Content $amCfg -Raw | ConvertFrom-Json).Marquee }; "$v" -ne 'off' }
  set = { param($on) (& (Join-Path $PSScriptRoot 'Set-Marquee.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -On:([bool]$on) -Off:(-not $on) 6>&1 | Out-String).Trim() } }
$S.ledCloseOnExit = @{ group = 'LIGHTS AND DECK'; label = 'LIGHTS OFF WHEN THE ARCADE CLOSES'; detail = 'LEDBlinky is closed together with the frontend'; kind = 'switch'; default = $false
  get = { IsYes (Conf 'LEDBlinkyCloseOnExit') }
  set = { param($on) SetConf 'LEDBlinkyCloseOnExit' $(if ($on) { 'yes' } else { 'no' }); '' } }
$S.streamDeck = @{ group = 'LIGHTS AND DECK'; label = 'STREAM DECK'; detail = 'The Stream Deck shows themes, switches and in-game keys'; kind = 'switch'; default = $true
  get = { [bool](Read-AmUi $ManifestDir).streamDeck }
  set = { param($on)
    [void](SetUi 'streamDeck' $on)
    if ($NoProcess) { return 'saved (helper not started / stopped: -NoProcess)' }
    if (-not $on) { $ps = Get-DeckProcs; foreach ($p in $ps) { try { Stop-Process -Id $p.ProcessId -Force } catch { } }; return $(if ($ps) { 'deck helper stopped' } else { 'off - not started at boot' }) }
    if (Get-DeckProcs) { return 'deck helper already running' }
    . (Join-Path $t 'lib\AmPython.ps1'); $pyw = Find-AmPython -Windowed
    if (-not $pyw -or -not (Test-Path $deckPy)) { return 'on - starts at the next boot (no Python found now)' }
    Start-Process $pyw -ArgumentList @("`"$deckPy`"", '--retrofe', "`"$RetroFE`"", '--manifest', "`"$ManifestDir`"") -WindowStyle Hidden; 'deck helper started' } }
if (Test-Path $deckCfg) {
  $S.deckIdleDim = @{ group = 'LIGHTS AND DECK'; label = 'STREAM DECK IDLE DIM'; detail = 'Dim the deck after this long without a key press (deck.json idleDimMinutes)'; kind = 'cycle'; presets = @(0, 5, 10, 30); default = 10
    get = { $v = Get-AmJsonNumber $deckCfg 'idleDimMinutes'; if ($null -eq $v) { 10 } else { [int]$v } }
    show = { param($v) if ([int]$v -eq 0) { 'NEVER' } else { "$v min" } }
    set = { param($v) [void](Set-AmJsonNumber $deckCfg 'idleDimMinutes' ([int]$v)); 'the deck reloads it within a second' } }
}
$S.restoreDefaults = @{ group = 'RESET'; label = 'RESTORE DEFAULTS'; kind = 'action'
  detail = "Attract back to the shared $sharedAttract s, sounds, story, reminders, videos and deck on - type AUTO. Screens and lights stay"
  set = { param($v)
    $done = @(); $failed = @()
    foreach ($id in @($S.Keys)) {
      $d = $S[$id]; if (-not $d.ContainsKey('default') -or $null -eq $d.default) { continue }
      # one item that fails (a missing layout folder ...) must not stop the rest from going back to their defaults
      try {
        $cur = & $d.get; if ("$cur" -eq "$($d.default)") { continue }
        [void](& $d.set $d.default); $done += $d.label.ToLower()
      } catch { $failed += "$($d.label.ToLower()) ($($_.Exception.Message))" }
    }
    $msg = if ($done) { "back to defaults: $($done -join ', ')" } else { 'everything was already at its default' }
    if ($failed) { $msg += " - not reset: $($failed -join '; ')" }
    $msg } }

# AM_SETTINGS_ONLY=id1,id2: list only those (tests)
function Get-Display([string]$id, $v) { $d = $S[$id]; if ($d.kind -eq 'switch') { if ($v) { 'ON' } else { 'OFF' } } elseif ($d.show) { "$(& $d.show $v)" } else { "$v" } }
function Get-State {
  @(foreach ($id in $S.Keys) {
      $d = $S[$id]; $v = $null; if ($d.get) { try { $v = & $d.get } catch { } }
      [ordered]@{ id = $id; group = $d.group; label = $d.label; detail = $d.detail; kind = $d.kind; value = $(if ($d.kind -eq 'action') { 'RESET' } else { Get-Display $id $v }); raw = "$v"; on = $(if ($d.kind -eq 'switch') { [bool]$v } else { $false }); confirm = ($d.kind -eq 'action') }
    })
}

if ($Defaults) { $Set = @($Set) + 'restoreDefaults=run' }
foreach ($pair in $Set) {
  foreach ($p in ($pair -split ',')) {
    if (-not $p.Trim()) { continue }
    $k, $v = $p -split '=', 2; $k = $k.Trim(); $v = "$v".Trim()
    if (-not $S.Contains($k)) { Write-Warning "unknown setting '$k' ($($S.Keys -join ', '))"; continue }
    $d = $S[$k]; $msg = ''
    try {
      switch ($d.kind) {
        'switch' { $want = if ($v -match '^(toggle|)$') { -not [bool](& $d.get) } else { IsYes $v }; $msg = & $d.set $want }
        'cycle' {
          $cur = & $d.get; $pre = @($d.presets)
          if ($v -match '^(toggle|next|)$') {
            $i = [array]::IndexOf(@($pre | ForEach-Object { "$_" }), "$cur")
            if ($i -lt 0) { $num = $pre | Where-Object { "$_" -match '^\d+$' -and "$cur" -match '^\d+$' -and [int]$_ -gt [int]$cur } | Select-Object -First 1; $new = if ($null -ne $num) { $num } else { $pre[0] } }
            else { $new = $pre[($i + 1) % $pre.Count] }
          } else { $new = if ("$($pre[0])" -match '^\d+$') { [int]$v } else { $v.ToLower() } }
          $msg = & $d.set $new
        }
        default { $msg = & $d.set $v }
      }
    } catch { $msg = "failed: $($_.Exception.Message)" }
    $now = $null; if ($d.get) { try { $now = & $d.get } catch { } }
    $shown = if ($d.kind -eq 'action') { 'DONE' } else { Get-Display $k $now }
    Write-Host ("{0,-16} -> {1}{2}" -f $k, $shown, $(if ("$msg".Trim()) { "  ($("$msg".Trim()))" } else { '' }))
  }
}
if ($List -or -not $Set) { ConvertTo-Json @(Get-State) -Depth 4 }
