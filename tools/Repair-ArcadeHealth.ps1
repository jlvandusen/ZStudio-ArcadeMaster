<#
.SYNOPSIS
  Self-healing health check for an ArcadeMaster cabinet. Runs at every boot (Start-ArcadeMaster) and from
  Tools > System Health. Each check reports OK / FIXED / WARN; fixes are conservative and backed up.
    runtime    retrofe.exe + core DLLs present (restored from the last-known-good copy when missing)
    settings   layout installed, firstCollection exists, numScreens <= connected displays, enterOnCollection = no
    controls   controls.conf present (restored from last-known-good / .bak)
    screens    every 'layout - N.xml' declares monitor="N"
    menu       main-menu entries point at real collections
    launchers  each collection's launcher points at an emulator that exists (report only)
    launchlock each list on the launcher manifest\launchers-lock.json records (put back on it, settings.conf backed up
               first); a list on RetroBat's emulatorLauncher or a program / core inside a RetroBat folder is an ERROR
    games      TeknoParrot profiles in this frontend with a missing game path are repaired (backup first); how many
               catalog games can't start and why (moved / incomplete copy / not installed / never set up)
    logs       log.txt rotated above 20 MB, crash-* evidence folders capped at 10
    disk       free space on the frontend drive and on the Windows drive
    art        boot intro + Tools art present (regenerated when missing)
    wheel      every TeknoParrot driving game's wheel / pedals / paddles / gears on the G29 (report only)
    updates    the "ArcadeMaster Update" task exists (put back when missing) and the last pull / build did not fail
    previews   how many games in each menu have a preview video (am_video); WARN when a menu has none at all
    crashes    games, emulators or the frontend that crashed in the last 24 h (Windows' Application Error log), in plain words
    ffbdriver  a wheel's force feedback driver is really installed (G HUB uninstalled = no force anywhere)
    emulators  each emulator the menus use against its newest release (looked up once a day in the background)
    tactile    bass shakers switched on (manifest\tactile.json): VoiceMeeter running (started when not), shaker card present
    devices    the controllers and devices plugged in now, the last one plugged in / pulled, failed USB devices healed
               (AmPanel's hot-plug listener: manifest\devices-live.json)
    storage    every folder link of the central library / emulators points at a real folder; links whose drive came
               back under another letter are pointed again, a new drive's games and emulators are linked in
               (Update-Storage.ps1, which also refreshes storage-map.json); systems whose emulator is missing are
               hidden from the menus until it is back (lib\AmSystems.ps1)
  -Fast       the boot: only what the menu needs before it draws (runtime, settings, controls, the active theme's
              screens, menu, art, game events), then the rest starts by itself in the background (-Deferred) once the
              frontend is up. health.json keeps the last results of the deferred checks until they are run again.
  -Deferred   everything -Fast leaves out, at low priority, after the frontend has started (waits up to -WaitFrontend
              seconds for it, then 20 s more so the menu draws first). Its results are merged into health.json.
  -Snapshot   when everything is OK: save a last-known-good copy of the configs (manifest\lkg\<stamp>, keeps 3)
  -RestoreLkg put the newest last-known-good configs back (used by the watchdog after a crash loop)
  Writes manifest\health.json; with AM_VISUAL=1 it emits @AM step events for the visual tool page.
  Boot: Start-ArcadeMaster calls  Repair-ArcadeHealth.ps1 -RetroFE <root> -ManifestDir <manifest> -Fast
        and, stable for 3 minutes,  ... -Snapshot -NoFix -Fast   (the copy only, no slow checks, no second background run)
#>
param(
  [string]$RetroFE = 'D:\ArcadeMaster\frontend\DRIVE-coinops',
  [string]$ManifestDir = 'D:\ArcadeMaster\manifest',
  [switch]$Snapshot,
  [switch]$RestoreLkg,
  [switch]$NoFix,
  [int]$CrashHours = 24,              # how far back 'crashes' looks
  [switch]$Fast,                      # boot: the checks the menu needs, the rest in the background (-Deferred)
  [switch]$Deferred,                  # the checks -Fast leaves out, after the frontend has started
  [int]$WaitFrontend = 0,             # -Deferred: seconds to wait for the frontend to start first
  [double]$FastBudget = 4             # -Fast: seconds the boot may spend; a check not started by then goes to -Deferred
)
$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'lib\AmFs.ps1')   # Remove-AmTree: deletes never follow folder links into a user's files
. (Join-Path $PSScriptRoot 'lib\AmHealth.ps1')
. (Join-Path $PSScriptRoot 'lib\AmLaunchers.ps1')   # the launcher lock + guard rails (the launchlock check)
$healthClock = [Diagnostics.Stopwatch]::StartNew()
# the checks the menu needs before it draws; everything else is -Deferred
$fastIds = @('runtime', 'settings', 'controls', 'screens', 'menu', 'art', 'events')
function Want([string]$id) { if ($Fast) { return $fastIds -contains $id }; if ($Deferred) { return $fastIds -notcontains $id }; return $true }
# The boot's time budget (coordinator 2026-11-29: a report-only run took 6,637 s with R: at 0 % idle; "give anything
# that stays before RetroFE starts a time budget: a few seconds at most, and skip and defer whatever doesn't finish").
# Once -Fast has used its seconds, every check not yet started is left to -Deferred (manifest\health-fast-left.txt),
# which runs it after the frontend is up.
$fastLeftFile = Join-Path $ManifestDir 'health-fast-left.txt'
$fastSkipped = New-Object Collections.Generic.List[string]
$fastLeft = @(if ($Deferred -and (Test-Path -LiteralPath $fastLeftFile)) { Get-Content -LiteralPath $fastLeftFile | Where-Object { $_.Trim() } })
function Over([string]$id) {
  if ($Fast) {
    if ($healthClock.Elapsed.TotalSeconds -lt $FastBudget) { return $false }
    $script:fastSkipped.Add($id)
    Add-Result $id $(if ($checks[$id]) { $checks[$id] } else { 'Game events to AmPanel' }) 'OK' ("left to the background check: the boot's {0} s were used up (disk busy?)" -f $FastBudget)
    return $true
  }
  if ($Deferred) { return $fastLeft -notcontains $id }
  return $false
}
if ($Deferred) {
  # one deferred run at a time (a second boot within minutes, Tools > System Health ...)
  $lock = Join-Path $ManifestDir 'health-deferred.lock'
  $other = if (Test-Path $lock) { "$(Get-Content $lock -Raw -ErrorAction SilentlyContinue)".Trim() } else { '' }
  if ($other -match '^\d+$' -and [int]$other -ne $PID -and (Get-Process -Id ([int]$other) -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match 'powershell|pwsh' })) { Write-Host "health: deferred checks already running (process $other)"; exit 0 }
  Set-Content $lock $PID -ErrorAction SilentlyContinue
  try { [Diagnostics.Process]::GetCurrentProcess().PriorityClass = 'BelowNormal' } catch { }
  # after the frontend has started (and drawn its menu): never compete with the boot for the disk
  if ($WaitFrontend -gt 0) {
    $until = (Get-Date).AddSeconds($WaitFrontend)
    while ((Get-Date) -lt $until -and -not (Get-Process retrofe -ErrorAction SilentlyContinue)) { Start-Sleep -Seconds 2 }
    Start-Sleep -Seconds 20
  }
}
$visual = $env:AM_VISUAL -eq '1'
function Emit([hashtable]$o) { if ($visual) { [Console]::Out.WriteLine('@AM ' + (ConvertTo-Json $o -Compress -Depth 5)) } }
$sc = Join-Path $RetroFE 'settings.conf'
$lkgRoot = Join-Path $ManifestDir 'lkg'
$lkgFiles = @('settings.conf', 'controls.conf', 'collections\Main\menu.txt')
function Get-Setting([string]$k) { $m = Select-String -Path $sc -Pattern "^\s*$([regex]::Escape($k))\s*=\s*(.*)$" -ErrorAction SilentlyContinue | Select-Object -Last 1; if ($m) { $m.Matches[0].Groups[1].Value.Trim() } }
function Set-Setting([string]$k, [string]$v) { $l = [Collections.Generic.List[string]](Get-Content $sc); $d = $false; for ($i = 0; $i -lt $l.Count; $i++) { if ($l[$i] -match "^\s*$([regex]::Escape($k))\s*=") { $l[$i] = "$k = $v"; $d = $true } }; if (-not $d) { $l.Add("$k = $v") }; Set-Content $sc $l -Encoding ascii }

if ($RestoreLkg) {
  $last = Get-ChildItem $lkgRoot -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1
  if (-not $last) { Write-Host 'no last-known-good snapshot'; exit 1 }
  foreach ($f in $lkgFiles + @(Get-ChildItem (Join-Path $last.FullName 'launchers.windows') -File -ErrorAction SilentlyContinue | ForEach-Object { "launchers.windows\$($_.Name)" })) {
    $s = Join-Path $last.FullName $f; if (Test-Path $s) { $d = Join-Path $RetroFE $f; if (Test-Path $d) { Copy-Item $d "$d.before-lkg" -Force }; Copy-Item $s $d -Force }
  }
  Write-Host "restored last-known-good configs from $($last.Name)"; exit 0
}

$results = New-Object Collections.Generic.List[object]
$stepTimes = New-Object Collections.Generic.List[string]; $stepClock = [Diagnostics.Stopwatch]::StartNew()
function Add-Result([string]$id, [string]$label, [string]$state, [string]$detail) {
  # the slow steps, for the summary line (a busy disk shows here first)
  if ($script:stepClock.Elapsed.TotalSeconds -ge 0.5) { $script:stepTimes.Add(('{0} {1:N1}s' -f $id, $script:stepClock.Elapsed.TotalSeconds)) }; $script:stepClock.Restart()
  $results.Add([ordered]@{ id = $id; label = $label; state = $state; detail = $detail })
  Emit @{ type = 'step'; id = $id; label = "$label - $detail"; status = $(switch ($state) { 'OK' { 'ok' } 'FIXED' { 'ok' } 'WARN' { 'fail' } default { 'pending' } }) }
  Write-Host ("  {0,-6} {1,-10} {2}" -f $state, $id, $detail)
}
$fix = -not $NoFix
$cab = $null; $cf = Join-Path $ManifestDir 'cabinet.json'; if (Test-Path $cf) { $cab = Get-Content $cf -Raw | ConvertFrom-Json }
$checks = [ordered]@{ runtime = 'RetroFE runtime'; settings = 'Settings'; controls = 'Controls file'; screens = 'Second-screen layouts'; menu = 'Main menu'; launchers = 'Launchers'; games = 'Games that can start'; pedals = 'Pedals in TeknoParrot games'; wheel = 'Wheel bindings in TeknoParrot games'; forces = 'Wheel force settings'; updates = 'Automatic updates'; system = 'System helpers'; tactile = 'Bass shakers'; crashes = 'Games that crashed'; ffbdriver = 'Wheel force feedback driver'; ghub = 'Logitech G HUB'; gpu = 'Graphics driver'; vulkan = 'Vulkan graphics'; emulators = 'Emulator versions'; previews = 'Game preview videos'; panel = 'Control panel keys'; logs = 'Logs'; disk = 'Disk space'; art = 'Intro + Tools art'; devices = 'Controllers and devices'; storage = 'Storage links' }
foreach ($k in $checks.Keys) { if (Want $k) { Emit @{ type = 'step'; id = $k; label = $checks[$k]; status = 'pending' } } }

# every theme's 'layout - N.xml' (the screens check), found by walking the layouts tree (thousands of pictures: 73 s on
# the pedestal's busy disk for one theme) - kept in manifest\screens-layouts.txt. -Fast (boot) checks only the listed
# files of the theme in use plus its top folder; the full check and the deferred half walk the tree and refresh the list.
$u8 = New-Object Text.UTF8Encoding $false
$screensList = Join-Path $ManifestDir 'screens-layouts.txt'
$fixScreens = { param([string[]]$files)
  foreach ($p in $files) {
    if (-not $p -or -not (Test-Path -LiteralPath $p)) { continue }
    if ([IO.Path]::GetFileNameWithoutExtension($p) -notmatch 'layout - (\d+)$') { continue }; $mon = $Matches[1]
    $t = [IO.File]::ReadAllText($p); $m = [regex]::Match($t, '<layout\b[^>]*>')
    if ($m.Success -and $m.Value -notmatch '\bmonitor=' -and $fix) { Copy-Item -LiteralPath $p "$p.bak" -Force; $t = $t.Substring(0, $m.Index) + $m.Value.Replace('<layout', "<layout monitor=`"$mon`"") + $t.Substring($m.Index + $m.Length); [IO.File]::WriteAllText($p, $t, $u8); $script:fixedL++ }
  }
}
$walkScreens = { $l = @(Get-ChildItem (Join-Path $RetroFE 'layouts') -Recurse -Filter 'layout - *.xml' -File -ErrorAction SilentlyContinue | ForEach-Object FullName); try { Set-Content -LiteralPath $screensList $l -Encoding UTF8 } catch { }; $l }

if (-not $Deferred -or $fastLeft.Count) {   # -Deferred: only the -Fast checks the boot's time budget left over
if (-not (Over 'runtime')) {
# runtime
Emit @{ type = 'step'; id = 'runtime'; label = $checks.runtime; status = 'run' }
. (Join-Path $PSScriptRoot 'lib\RetroFEPaths.ps1'); $rexe = Get-AmRetroFEExe $RetroFE   # retrofe\, core\ (CoinOPS) or the root
$rt = if ($rexe) { Split-Path $rexe } else { Join-Path $RetroFE 'retrofe' }; $need = @('retrofe.exe', 'SDL2.dll', 'gstreamer-1.0-0.dll', 'glib-2.0-0.dll')
$miss = @($need | Where-Object { -not (Test-Path (Join-Path $rt $_)) })
# A stock CoinOPS retrofe.exe runs the layout but ignores our live* attributes (patches 0007/0008/0010/0011): every
# button / gear / pedal glow is then drawn all the time and the styles look broken (DESKTOP-RACE2, 2026-11-25).
# Read once per exe (size + date cached in the manifest) - the exe is ~3 MB.
$stock = $null
if ($rexe -and (Test-Path $rexe)) {
  $fi = Get-Item $rexe; $key = "$($fi.Length)-$($fi.LastWriteTimeUtc.Ticks)"; $pf = Join-Path $ManifestDir 'retrofe-patched.txt'
  $known = if (Test-Path $pf) { "$(Get-Content $pf -Raw)".Trim() } else { '' }
  if ($known -notlike "$key=*") {
    $known = "$key=$([int][Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($rexe)).Contains('liveButton'))"
    Set-Content -Path $pf -Value $known -NoNewline -ErrorAction SilentlyContinue
  }
  if ($known.EndsWith('=0')) { $stock = "stock RetroFE without the ArcadeMaster patches ($rexe): wheel, pedal and button overlays will not work - copy a package from Z:\ArcadeMaster\builds\retrofe-*\retrofe to $(Join-Path $RetroFE 'retrofe')" }
}
if (-not $miss -and $stock) { Add-Result 'runtime' $checks.runtime 'WARN' $stock }
elseif (-not $miss) { Add-Result 'runtime' $checks.runtime 'OK' "$(if ($Fast) { 'core files present' } else { "$((Get-ChildItem $rt -File -ErrorAction SilentlyContinue).Count) files" }), ArcadeMaster patches in" }   # -Fast: no listing of 400 files
else {
  $src = Get-ChildItem (Join-Path $lkgRoot 'runtime') -File -ErrorAction SilentlyContinue
  if ($fix -and $src) { foreach ($m in $miss) { $s = Join-Path $lkgRoot "runtime\$m"; if (Test-Path $s) { Copy-Item $s (Join-Path $rt $m) } }; $still = @($need | Where-Object { -not (Test-Path (Join-Path $rt $_)) }) }
  else { $still = $miss }
  $sn = if ($stock) { "; $stock" } else { '' }
  if ($still) { Add-Result 'runtime' $checks.runtime 'WARN' "missing: $($still -join ', ')$sn" } elseif ($stock) { Add-Result 'runtime' $checks.runtime 'WARN' "restored $($miss -join ', ') from last-known-good$sn" } else { Add-Result 'runtime' $checks.runtime 'FIXED' "restored $($miss -join ', ') from last-known-good" }
}
}   # runtime

if (-not (Over 'settings')) {
# settings
Emit @{ type = 'step'; id = 'settings'; label = $checks.settings; status = 'run' }
if (-not (Test-Path $sc)) { Add-Result 'settings' $checks.settings 'WARN' 'settings.conf missing (watchdog restores last-known-good)' }
else {
  $did = @()
  $lay = Get-Setting 'layout'; if (-not $lay -or -not (Test-Path (Join-Path $RetroFE "layouts\$lay\layout.xml"))) { if ($fix -and (Test-Path (Join-Path $RetroFE 'layouts\ArcadeMaster\layout.xml'))) { Set-Setting 'layout' 'ArcadeMaster'; $did += "layout '$lay' not installed -> ArcadeMaster" } }
  $fc = Get-Setting 'firstCollection'; if ($fc -and -not (Test-Path (Join-Path $RetroFE "collections\$fc"))) { if ($fix) { Set-Setting 'firstCollection' 'Main'; $did += "firstCollection '$fc' missing -> Main" } }
  $ns = [int]("0" + (Get-Setting 'numScreens')); $disp = if ($cab) { @($cab.capabilities.displays).Count } else { 1 }
  if ($ns -gt $disp -and $disp -ge 1) { if ($fix) { Set-Setting 'numScreens' "$disp"; $did += "numScreens $ns -> $disp (displays connected)" } }
  if ((Get-Setting 'enterOnCollection') -ne 'no') { if ($fix) { Set-Setting 'enterOnCollection' 'no'; $did += 'enterOnCollection -> no' } }
  if ($did) { Add-Result 'settings' $checks.settings 'FIXED' ($did -join '; ') } else { Add-Result 'settings' $checks.settings 'OK' "layout $(Get-Setting 'layout'), $disp display(s)" }
}
}   # settings

if (-not (Over 'controls')) {
# controls
Emit @{ type = 'step'; id = 'controls'; label = $checks.controls; status = 'run' }
$cc = Join-Path $RetroFE 'controls.conf'
if (Test-Path $cc) {
  # The ArcadeMaster game list scrolls UP/DOWN. CoinOPS builds switch playlists (filters) with Up/Down because their
  # lists scroll sideways; under our layout that leaves the filters unreachable. Move them to Left/Right (+ stick).
  $lines = [Collections.Generic.List[string]](Get-Content $cc); $moved = $false
  if ((Get-Setting 'layout') -eq 'ArcadeMaster') {
    $want = @{ nextPlaylist = 'Right,joyHat0Right,joyAxis0+'; prevPlaylist = 'Left,joyHat0Left,joyAxis0-' }
    for ($i = 0; $i -lt $lines.Count; $i++) {
      if ($lines[$i] -match '^\s*(nextPlaylist|prevPlaylist)\s*=\s*(.*)$') {
        $key = $Matches[1]; $val = $Matches[2]          # keep them: the next -match overwrites $Matches
        if ($val -match '\b(Up|Down)\b') { $lines[$i] = "$key = $($want[$key])"; $moved = $true }
      }
    }
    # a build with no playlist keys at all (DRIVE): add them, or the filter bar (All / Game of the Month / Most played /
    # Last played / Favorites) can never be switched
    # ... but only where nothing else steps through them: a cabinet with playlist buttons (nextCyclePlaylist, the wheel's
    # P / O from New-SeriesPlaylists) or keys commented out on purpose keeps that - Left / Right include the steering axis
    $cycleKeys = @($lines | Where-Object { $_ -match '^\s*#?\s*(next|prev)(Cycle)?Playlist\s*=' }).Count
    if (-not $cycleKeys) { foreach ($k in 'nextPlaylist', 'prevPlaylist') { $lines.Add("$k = $($want[$k])"); $moved = $true } }
  }
  # Esc must go BACK, never quit: CoinOPS builds ship quit = Escape, so one press closed the whole frontend. Take the
  # quit key from the cabinet's controls profile (retrofe\controls\controls-<type>.conf: all say quit = Q) and make sure
  # back has Escape. Only these two keys change; back keeps the build's own keys (Escape is added in front), because a
  # profile's touch / mouse tokens are unknown to stock CoinOPS RetroFE builds. Other keys (wheel mappings) are untouched.
  $profDir = Join-Path (Split-Path $PSScriptRoot) 'retrofe\controls'
  $modeFile = if ($ManifestDir) { Join-Path $ManifestDir 'cabinet-mode.json' } else { '' }
  $mode = if ($modeFile -and (Test-Path $modeFile)) { (((Get-Content $modeFile -Raw | ConvertFrom-Json).effective) -split '\+')[0] } else { '' }
  $profName = @{ racing = 'racing-wheel'; simulation = 'racing-wheel'; lightgun = 'lightgun'; touch = 'touch-kiosk' }[$mode]
  if (-not $profName) { $profName = 'pedestal-4p' }
  $prof = Join-Path $profDir "controls-$profName.conf"
  $profQuit = 'Q'
  if (Test-Path $prof) { $pq = Select-String -Path $prof -Pattern '^\s*quit\s*=\s*(.+)$' | Select-Object -First 1; if ($pq) { $profQuit = $pq.Matches[0].Groups[1].Value.Trim() } }
  # RetroFE also treats every "quit" key as a ONE-PRESS kill of the running game. A quit key that is a panel button
  # (pedestal: Q = P2 button 3) ended any game the moment player 2 pressed it. So a quit key found on this cabinet's
  # panel (manifest\panel.json) is replaced too, and the profile's quitCombo (the deliberate in-game exit, e.g. P1 Start
  # + P1 Coin pressed together) is added when the file has none.
  $profCombo = $null
  if (Test-Path $prof) { $pc = Select-String -Path $prof -Pattern '^\s*quitCombo\s*=\s*(.+)$' | Select-Object -First 1; if ($pc) { $profCombo = $pc.Matches[0].Groups[1].Value.Trim() } }
  $panelKeys = @()
  $pj = if ($ManifestDir) { Join-Path $ManifestDir 'panel.json' } else { '' }
  if ($pj -and (Test-Path $pj)) { foreach ($pl in (Get-Content $pj -Raw | ConvertFrom-Json).players) { foreach ($kp in $pl.keys.PSObject.Properties) { $panelKeys += "$($kp.Value)".ToUpper() } } }
  $escFix = @()
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match '^\s*quit\s*=\s*(.*)$') {
      $qv = $Matches[1]
      $qk = @($qv -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
      $onPanel = @($qk | Where-Object { $panelKeys -contains $_.ToUpper() })
      if (($qk -contains 'Escape') -or ($onPanel -and $qv.Trim() -ne $profQuit)) { $lines[$i] = "quit = $profQuit"; $escFix += "quit '$($qv.Trim())' -> '$profQuit'$(if ($onPanel) { " ($($onPanel -join ',') is a panel button: one press ended the game)" })" }
    }
    elseif ($lines[$i] -match '^\s*back\s*=\s*(.*)$') {
      $bv = $Matches[1]
      if (@($bv -split ',' | ForEach-Object { $_.Trim() }) -notcontains 'Escape') {
        $nb = (@('Escape') + @($bv -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })) -join ', '
        $lines[$i] = "back = $nb"; $escFix += "back '$($bv.Trim())' -> '$nb'"
      }
    }
  }
  # no quit line at all: the patched RetroFE will not start ("Missing required property: controls.quit" - it closed
  # itself 3 s after every start on the 2P stand-up, whose CORE-TYPE R controls.conf had none; 2026-11-26)
  if (-not @($lines | Where-Object { $_ -match '^\s*quit\s*=' }).Count) {
    $nq = if ($panelKeys -contains $profQuit.ToUpper()) { 'F8' } else { $profQuit }
    $lines = @($lines) + "quit = $nq"; $escFix += "quit '$nq' added (RetroFE does not start without one)"
  }
  if ($profCombo -and -not @($lines | Where-Object { $_ -match '^\s*quitCombo\s*=' }).Count) {
    $lines = @($lines) + "quitCombo = $profCombo"; $escFix += "quitCombo '$profCombo' added (exit any game: press these together)"
  }
  # a key with no value ("random =") is an error at every RetroFE start ("Unsupported property value"); commented out
  # it means the same thing - no key for that action - without the error
  $emptyFix = @()
  for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^\s*([A-Za-z][A-Za-z0-9.]*)\s*=\s*$') { $emptyFix += $Matches[1]; $lines[$i] = "# $($Matches[1]) =   (no key; left empty it is an error in the RetroFE log)" } }
  if (($moved -or $escFix -or $emptyFix) -and $fix) {
    if ($moved -and -not (Test-Path "$cc.am-playlist-keys")) { Copy-Item $cc "$cc.am-playlist-keys" }
    if ($escFix -or $emptyFix) { Copy-Item $cc "$cc.bak" -Force }
    Set-Content $cc $lines -Encoding ascii
    $what = @(); if ($moved) { $what += 'filters (playlists) moved to Left/Right: the ArcadeMaster list scrolls up/down' }
    if ($escFix) { $what += "Esc goes back instead of quitting ($($escFix -join '; '); profile $profName)" }
    if ($emptyFix) { $what += "$($emptyFix.Count) empty key(s) commented out ($(($emptyFix | Select-Object -Unique) -join ', '))" }
    Add-Result 'controls' $checks.controls 'FIXED' ($what -join '; ')
  } elseif ($escFix) { Add-Result 'controls' $checks.controls 'WARN' "Esc quits the frontend ($($escFix -join '; '))" }
  else { Add-Result 'controls' $checks.controls 'OK' 'present; Esc goes back' }
}
else {
  $cand = @((Get-ChildItem $lkgRoot -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName 'controls.conf' }) + @("$cc.bak") | Where-Object { Test-Path $_ } | Select-Object -First 1)
  if ($fix -and $cand) { Copy-Item $cand[0] $cc; Add-Result 'controls' $checks.controls 'FIXED' "restored from $($cand[0])" } else { Add-Result 'controls' $checks.controls 'WARN' 'controls.conf missing' }
}
}   # controls

if (-not (Over 'screens')) {
# screens: layout - N.xml must declare monitor
Emit @{ type = 'step'; id = 'screens'; label = $checks.screens; status = 'run' }
$fixedL = 0
if ($Fast -and (Test-Path -LiteralPath $screensList)) {
  $lay0 = Join-Path $RetroFE "layouts\$(Get-Setting 'layout')"
  $files = @(Get-Content -LiteralPath $screensList | Where-Object { $_.StartsWith($lay0 + '\', [StringComparison]::OrdinalIgnoreCase) }) + @(Get-ChildItem -LiteralPath $lay0 -Filter 'layout - *.xml' -File -ErrorAction SilentlyContinue | ForEach-Object FullName) | Select-Object -Unique
} elseif ($Fast) { $files = @(Get-ChildItem -LiteralPath (Join-Path $RetroFE "layouts\$(Get-Setting 'layout')") -Filter 'layout - *.xml' -File -ErrorAction SilentlyContinue | ForEach-Object FullName) }   # no list yet: the theme in use's top folder only (no walk at boot); the deferred half writes the list
else { $files = & $walkScreens }
& $fixScreens $files
# a mouse-type touch board plugged in / pulled since last boot: re-apply controls.conf mouseTouchScreens (patch 0006)
$touchMsg = $null
$ccFile = Join-Path $RetroFE 'controls.conf'
if ($fix -and $cab -and (Test-Path $ccFile) -and (@($cab.capabilities.touchControllers).Count -or (Select-String $ccFile -Pattern '^\s*mouseTouchScreens\s*=' -Quiet))) {   # only when there is something to decide (saves ~0.4 s per boot)
  $cabPath = Join-Path $ManifestDir 'cabinet.json'
  # only when something it decides from changed since the last run: the touch boards, controls.conf's line, the script
  # (it is a PowerShell of its own: 1.65 s of every boot for the same answer)
  $tsScript = Join-Path $PSScriptRoot 'Set-RetroFEScreens.ps1'
  $tKey = ((@($cab.capabilities.touchControllers) -join ',') + '|' + ((Select-String $ccFile -Pattern '^\s*mouseTouchScreens\s*=.*$' | ForEach-Object { $_.Line.Trim() }) -join ',') + '|' + (Get-Item $tsScript).LastWriteTimeUtc.Ticks + '|' + (Get-Item $ccFile).Length)
  $tKeyFile = Join-Path $ManifestDir 'touch-key.txt'
  if (-not (Test-Path $tKeyFile) -or (Get-Content $tKeyFile -Raw).Trim() -ne $tKey) {
    $tOut = & powershell -NoProfile -ExecutionPolicy Bypass -File $tsScript -RetroFE $RetroFE -Cabinet $cabPath -TouchOnly 2>&1 | Out-String
    if ($tOut -match 'touch: CHANGED (.+)') { $touchMsg = $Matches[1].Trim() }
    # the key AFTER the run (it may have edited controls.conf): the next boot with the same hardware skips it
    $tKey = ((@($cab.capabilities.touchControllers) -join ',') + '|' + ((Select-String $ccFile -Pattern '^\s*mouseTouchScreens\s*=.*$' | ForEach-Object { $_.Line.Trim() }) -join ',') + '|' + (Get-Item $tsScript).LastWriteTimeUtc.Ticks + '|' + (Get-Item $ccFile).Length)
    Set-Content $tKeyFile $tKey -Encoding ascii
  }
}
if ($fixedL -or $touchMsg) { Add-Result 'screens' $checks.screens 'FIXED' ((@($(if ($fixedL) { "$fixedL layout(s) given monitor= (they drew over the main screen)" }), $touchMsg) | Where-Object { $_ }) -join '; ') } else { Add-Result 'screens' $checks.screens 'OK' 'all declare their monitor' }
}   # screens

if (-not (Over 'menu')) {
# menu
Emit @{ type = 'step'; id = 'menu'; label = $checks.menu; status = 'run' }
$exitMsg = $null
# the menu's EXIT item force-closes RetroFE (taskkill /f -> exit code 1, which looks like a crash). It must leave
# exit.request in the frontend folder first, so Start-ArcadeMaster stops instead of restarting the frontend.
$exitBat = Join-Path $RetroFE 'collections\Main\roms\EXIT.bat'
# CORE-TYPE R names its exit item SHUTDOWN.bat (it only closes RetroFE). Under that name the menu showed no EXIT: no
# EXIT art, no exit.request (so the launcher restarted the frontend), 2P stand-up 2026-11-26. It becomes the
# standard EXIT.bat; the original is kept as SHUTDOWN.bat.am-off. A SHUTDOWN.bat that does anything else is left alone.
$shutBat = Join-Path $RetroFE 'collections\Main\roms\SHUTDOWN.bat'
if (-not (Test-Path $exitBat) -and (Test-Path $shutBat) -and $fix) {
  $sb = @(Get-Content $shutBat | Where-Object { $_.Trim() -and $_ -notmatch '^\s*(@echo off|rem\b)' })
  if ($sb.Count -eq 1 -and $sb[0] -match '^\s*taskkill\s+/f\s+/im\s+retrofe\.exe\s*$') {
    Set-Content $exitBat @('@echo off', 'rem ArcadeMaster: tell the launcher this exit was chosen in the menu (not a crash), then close the frontend', 'echo menu exit> "%~dp0..\..\..\exit.request"', 'taskkill /f /im RetroFE.exe') -Encoding ascii
    Move-Item $shutBat "$shutBat.am-off" -Force
    $exitMsg = 'the menu has an EXIT entry (SHUTDOWN.bat, which only closed the frontend, kept as SHUTDOWN.bat.am-off)'
  }
}
if ((Test-Path $exitBat) -and -not (Select-String $exitBat -Pattern 'exit\.request' -Quiet) -and $fix) {
  Copy-Item $exitBat "$exitBat.bak" -Force
  Set-Content $exitBat @('@echo off', 'rem ArcadeMaster: tell the launcher this exit was chosen in the menu (not a crash), then close the frontend', 'echo menu exit> "%~dp0..\..\..\exit.request"', 'taskkill /f /im RetroFE.exe') -Encoding ascii
  $exitMsg = 'menu Exit now really exits (the launcher used to restart the frontend)'
}
$mt = Join-Path $RetroFE 'collections\Main\menu.txt'
if (Test-Path $mt) {
  $menu = @(Get-Content $mt | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
  $bad = @($menu | Where-Object { -not (Test-Path (Join-Path $RetroFE "collections\$_")) })
  if ($bad -and $fix) { Copy-Item $mt "$mt.bak" -Force; Set-Content $mt @($menu | Where-Object { $bad -notcontains $_ }) -Encoding ascii; Add-Result 'menu' $checks.menu 'FIXED' "removed entries with no collection: $($bad -join ', ')" }
  elseif ($bad) { Add-Result 'menu' $checks.menu 'WARN' "no collection for: $($bad -join ', ')" }
  elseif ($exitMsg) { Add-Result 'menu' $checks.menu 'FIXED' $exitMsg }
  else { Add-Result 'menu' $checks.menu 'OK' ($menu -join ', ') }
} else { Add-Result 'menu' $checks.menu 'WARN' 'Main\menu.txt missing' }
}   # menu
}   # end of the -Fast part (runtime ... menu)

if (-not $Fast) {

# launchers (report only - emulators are never touched)
Emit @{ type = 'step'; id = 'launchers'; label = $checks.launchers; status = 'run' }
$broken = @(); $toolsLauncherFixed = $false; $caseFixed = @()
$launcherFiles = @(Get-ChildItem (Join-Path $RetroFE 'launchers.windows') -Filter *.conf -File -ErrorAction SilentlyContinue | ForEach-Object BaseName)
foreach ($c in Get-ChildItem (Join-Path $RetroFE 'collections') -Directory) {
  $cs = Join-Path $c.FullName 'settings.conf'; if (-not (Test-Path $cs)) { continue }
  $ln = (Select-String -Path $cs -Pattern '^\s*launcher\s*=\s*(.+)$' | Select-Object -First 1); if (-not $ln) { continue }
  $lname = $ln.Matches[0].Groups[1].Value.Trim() -replace '%ITEM_COLLECTION_NAME%', $c.Name; $lc = Join-Path $RetroFE "launchers.windows\$lname.conf"
  # RetroFE compares launcher names letter for letter, Windows does not: a list that asks for "Sega Model 2" while the
  # file is "SEGA Model 2.conf" passes every file check here and still starts nothing ("Launcher executable not found";
  # Daytona USA on RACE2 2026-11-27 and RACE1 2026-11-28). The list's line is rewritten to the file's exact name.
  if (($launcherFiles -cnotcontains $lname) -and ($launcherFiles -contains $lname)) {
    $exact = @($launcherFiles | Where-Object { $_ -eq $lname })[0]
    if ($fix) {
      $ct = [IO.File]::ReadAllText($cs); $bak = "$cs.am-launcher-bak"; if (-not (Test-Path -LiteralPath $bak)) { Copy-Item -LiteralPath $cs $bak }
      $ct = [regex]::Replace($ct, '(?m)^(\s*launcher\s*=\s*).+?([ \t]*\r?)$', { param($mm) $mm.Groups[1].Value + $exact + $mm.Groups[2].Value }, 1)
      [IO.File]::WriteAllText($cs, $ct, (New-Object Text.UTF8Encoding($false))); $caseFixed += "$($c.Name) -> '$exact'"; $lname = $exact; $lc = Join-Path $RetroFE "launchers.windows\$lname.conf"
    } else { $broken += "$($c.Name): asks for launcher '$lname' but the file is '$exact.conf' (capital letters differ) - its games will not start" }
  }
  if (-not (Test-Path $lc) -and $lname -eq 'AM_TOOLS' -and $fix -and (Test-Path (Join-Path $c.FullName 'RunHidden.vbs'))) {
    # ArcadeMaster's own Tools launcher (the one launcher this check may write): same text as New-CabinetToolsCollection
    Write-AmLauncherConf $lc "executable = C:\Windows\System32\wscript.exe`r`narguments = `"$($c.FullName)\RunHidden.vbs`" `"%ITEM_FILEPATH%`"`r`nreboot = yes"
    $toolsLauncherFixed = $true; continue
  }
  if (-not (Test-Path $lc)) { $broken += "$($c.Name): launcher '$lname' missing"; continue }
  $ex = (Select-String -Path $lc -Pattern '^\s*executable\s*=\s*(.+)$' | Select-Object -First 1); if (-not $ex) { continue }
  $exe = $ex.Matches[0].Groups[1].Value.Trim().Trim('"'); if ($exe -match '%') { continue }
  $full = if ([IO.Path]::IsPathRooted($exe)) { $exe } else { Join-Path $RetroFE $exe }
  if (-not (Test-Path $full)) { $broken += "$($c.Name): $exe not found" }
}
if ($caseFixed -and -not $broken) { Add-Result 'launchers' $checks.launchers 'FIXED' ("launcher name written the way its file is spelled, so the games start: " + ($caseFixed -join '; ') + " - takes effect at the next start of the frontend") }
elseif ($toolsLauncherFixed -and -not $broken) { Add-Result 'launchers' $checks.launchers 'FIXED' 'Tools menu launcher (AM_TOOLS) was missing - put back' }
elseif ($broken) { Add-Result 'launchers' $checks.launchers 'WARN' (($broken | Select-Object -First 4) -join '; ') + $(if ($broken.Count -gt 4) { " (+$($broken.Count - 4) more)" }) } else { Add-Result 'launchers' $checks.launchers 'OK' 'every launcher points at an existing program' }
# the launcher lock (lib\AmLaunchers.ps1, James 2026-11-30: "WE DO NOT WANT TO USE RETROBAT"): a list off the launcher
# <manifest>\launchers-lock.json records is put back on it (settings.conf backed up to manifest\backups first); a list on
# RetroBat's emulatorLauncher or on a program / core inside a RetroBat folder is an ERROR (no automatic fix unless the
# lock names a direct launcher for it)
try {
  $lockProbs = @(Get-AmLauncherAudit -RetroFE $RetroFE -ManifestDir $ManifestDir)
  $lockFixed = @(); $lockStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
  if ($fix) {
    foreach ($p in @($lockProbs | Where-Object { $_.locked -and $_.locked -ne $_.launcher -and $_.locked -notmatch '^AM_RB_' } | Sort-Object collection -Unique)) {
      $lockConf = Join-Path $RetroFE ("launchers.windows\{0}.conf" -f $p.locked.Replace('%ITEM_COLLECTION_NAME%', $p.collection))
      if (-not (Test-Path -LiteralPath $lockConf) -or ([IO.File]::ReadAllText($lockConf) -match '(?i)emulatorLauncher')) { continue }
      Restore-AmLockedLauncher -RetroFE $RetroFE -ManifestDir $ManifestDir -Collection $p.collection -Launcher $p.locked -Stamp $lockStamp
      $lockFixed += "$($p.collection) -> $($p.locked)"
    }
    if ($lockFixed) { $lockProbs = @(Get-AmLauncherAudit -RetroFE $RetroFE -ManifestDir $ManifestDir) }
  }
  $lockLabel = 'Launcher lock (no RetroBat)'
  if ($lockProbs) { Add-Result 'launchlock' $lockLabel 'WARN' ("ERROR: " + (($lockProbs | Select-Object -First 4 | ForEach-Object { "$($_.collection): $($_.why)" }) -join '; ') + $(if ($lockProbs.Count -gt 4) { " (+$($lockProbs.Count - 4) more)" }) + $(if ($lockFixed) { "; put back on the locked launcher: $($lockFixed -join ', ')" })) }
  elseif ($lockFixed) { Add-Result 'launchlock' $lockLabel 'FIXED' ("put back on the locked launcher (backup in manifest\backups\launcher-lock-$lockStamp): " + ($lockFixed -join ', ')) }
  else { Add-Result 'launchlock' $lockLabel 'OK' $(if ((Get-AmLauncherLock $ManifestDir).Count) { 'every list on its locked launcher; none uses RetroBat' } else { 'no list uses RetroBat (no lock written yet: tools\lib\am_launchers.py --relock)' }) }
} catch { Add-Result 'launchlock' 'Launcher lock (no RetroBat)' 'WARN' "not checked: $($_.Exception.Message)" }
# a system on the menus whose emulator is missing is hidden until the emulator is back (lib\AmSystems.ps1): picking it
# only failed. One that was hidden comes back by itself.
try {
  . (Join-Path $PSScriptRoot 'lib\AmSystems.ps1')
  $hs = Update-AmHiddenSystems -RetroFE $RetroFE -ManifestDir $ManifestDir -NoFix:(-not $fix)
  if ($hs.hidden -or $hs.restored) { Add-Result 'systems' 'Systems without an emulator' 'FIXED' $hs.text }
  elseif ($hs.text) { Add-Result 'systems' 'Systems without an emulator' $(if ($hs.missing.Count -gt 25) { 'WARN' } else { 'OK' }) $hs.text }
  else { Add-Result 'systems' 'Systems without an emulator' 'OK' 'every system on the menus has its emulator' }
} catch { Add-Result 'systems' 'Systems without an emulator' 'WARN' "not checked: $($_.Exception.Message)" }

# games: TeknoParrot profiles inside THIS frontend whose game path is gone get repaired (Repair-TPProfiles: backup
# first, path taken from the same profile in another TeknoParrot install, or found by file name); then the catalog
# says how many games can't start and why (lib\AmGameDoctor.ps1 fills that in on every catalog build)
Emit @{ type = 'step'; id = 'games'; label = $checks.games; status = 'run' }
$gDid = @(); $gWarn = @()
. (Join-Path $PSScriptRoot 'lib\AmMachine.ps1')
# Each profile's game path is kept with the file's time (manifest\games-paths-cache.json): a profile is read again only
# when it changed. Reading all 137 profiles took 117 s on the pedestal's busy disk (2026-11-29); the directory listing
# alone gives the times.
$gpCacheFile = Join-Path $ManifestDir 'games-paths-cache.json'
$gpCache = @{}; if (Test-Path $gpCacheFile) { try { (Get-Content $gpCacheFile -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $gpCache[$_.Name] = $_.Value } } catch { } }
$gpNew = @{}; $gpRead = 0
foreach ($tpd in Get-ChildItem (Join-Path $RetroFE 'emulators') -Directory -Filter 'TeknoParrot*' -ErrorAction SilentlyContinue) {
  $up = Join-Path $tpd.FullName 'UserProfiles'; if (-not (Test-Path $up)) { continue }
  $gone = @(foreach ($f in Get-ChildItem $up -Filter *.xml -File) {
    $ck = $f.FullName.ToLower(); $c0 = $gpCache[$ck]
    if ($c0 -and [string]$c0.t -eq [string]$f.LastWriteTimeUtc.Ticks) { $p = [string]$c0.p }
    else {
      $m = [regex]::Match([IO.File]::ReadAllText($f.FullName), '<GamePath>(.+?)</GamePath>'); $gpRead++
      # the file is XML: Let&apos;s Go Jungle is Let's Go Jungle
      $p = if ($m.Success) { [Net.WebUtility]::HtmlDecode($m.Groups[1].Value) } else { '' }
    }
    $gpNew[$ck] = @{ t = [string]$f.LastWriteTimeUtc.Ticks; p = $p }
    if (-not $p) { continue }
    $full = if ([IO.Path]::IsPathRooted($p)) { $p } else { [IO.Path]::GetFullPath((Join-Path $tpd.FullName $p)) }
    if (-not (Test-Path -LiteralPath $full)) { $f.BaseName } })
  if (-not $gone) { continue }
  # the same set already found unfixable last time: don't search the disks again on every boot
  $memo = Join-Path $ManifestDir ("games-unfixable-{0}.txt" -f $tpd.Name); $key = ($gone | Sort-Object) -join ','
  if ($fix -and (Test-Path $memo) -and (Get-Content $memo -Raw).Trim() -eq $key) { $gWarn += "$($tpd.Name): game files not found for $($gone -join ', ')"; continue }
  if ($fix) {
    $hints = @(Get-AmTeknoParrotRoots -RetroFE $RetroFE | Where-Object { $_.TrimEnd('\') -ne $tpd.FullName.TrimEnd('\') })
    $rep = Join-Path $PSScriptRoot 'Repair-TPProfiles.ps1'
    $cat = Join-Path $ManifestDir 'games.json'   # where the catalog found moved games (foundAt)
    $dry = & $rep -TpDir $tpd.FullName -HintDirs $hints -Catalog $cat *>&1 | Out-String   # back up + write only when something can be fixed
    $o = if ($dry -match 'resolvable=([1-9]\d*)') { & $rep -TpDir $tpd.FullName -HintDirs $hints -Catalog $cat -BackupRoot (Join-Path $ManifestDir 'backup') -Apply *>&1 | Out-String } else { '' }
    $done = @([regex]::Matches($o, '(?m)^fixed (\S+)\.xml') | ForEach-Object { $_.Groups[1].Value })
    $left = @($gone | Where-Object { $done -notcontains $_ })
    if ($left) { Set-Content $memo (($left | Sort-Object) -join ',') } else { Remove-Item $memo -ErrorAction SilentlyContinue }
    if ($done) { $gDid += "$($tpd.Name): game path repaired for $($done -join ', ')" }
    if ($left) { $gWarn +="$($tpd.Name): game files not found for $($left -join ', ')" }
  } else { $gWarn += "$($tpd.Name): game path broken for $($gone -join ', ')" }
}
if ($gpRead -or $gpNew.Count -ne $gpCache.Count) { try { [IO.File]::WriteAllText($gpCacheFile, ($gpNew | ConvertTo-Json -Compress -Depth 3), (New-Object Text.UTF8Encoding $false)) } catch { } }
$gInfo = ''
$gj = Join-Path $ManifestDir 'games.json'
if (Test-Path $gj) {
  # only the games this cabinet plays (a shooter on the racing cabinet is not its problem)
  $myModes = @(if ($cab) { $cab.capabilities.modes })
  # games.json is ~10 MB (1.7 s to read): the summary line is kept next to it, redone when the catalog or the modes change
  $gsFile = Join-Path $ManifestDir 'games-summary.txt'; $gsKey = "$((Get-Item $gj).LastWriteTimeUtc.Ticks)|$($myModes -join ',')"
  $gs = if (Test-Path $gsFile) { @(Get-Content $gsFile) } else { @() }
  if ($gs.Count -ge 2 -and $gs[0] -eq $gsKey) { $gInfo = $gs[1] } else {
    $glist = @((Get-Content $gj -Raw | ConvertFrom-Json).games)
    if ($myModes) { $glist = @($glist | Where-Object { $myModes -contains $_.category }) }
    $cant = @($glist | Where-Object { -not @($_.variants.PSObject.Properties | Where-Object { $_.Value.ok }).Count })
    $why = @($cant | ForEach-Object { @($_.variants.PSObject.Properties | ForEach-Object { $_.Value.problem } | Where-Object { $_ })[0] }) | Group-Object | ForEach-Object { "$($_.Count) $($_.Name -replace '-', ' ')" }
    $gInfo = "{0} of {1} games can start" -f ($glist.Count - $cant.Count), $glist.Count
    if ($cant) { $gInfo += "; $($cant.Count) can't" + $(if ($why) { " ($($why -join ', '))" } else { '' }) + " - list with reasons: manifest\games-cant-start.txt" }
    Set-Content $gsFile @($gsKey, $gInfo) -Encoding UTF8
  }
}
if ($gWarn) { Add-Result 'games' $checks.games 'WARN' ((@($gWarn) + @($gDid) + @($gInfo) | Where-Object { $_ }) -join '; ') }
elseif ($gDid) { Add-Result 'games' $checks.games 'FIXED' ((@($gDid) + @($gInfo) | Where-Object { $_ }) -join '; ') }
else { Add-Result 'games' $checks.games 'OK' $(if ($gInfo) { $gInfo } else { 'every TeknoParrot game path in this frontend exists' }) }

# pedals: TeknoParrot profiles this frontend launches whose brake or clutch sits on the wrong pedal (Repair-TPPedals:
# Logitech layout gas Y / brake RotationZ / clutch Slider0, backup first). Only the installs the frontend's own launchers
# start - never another frontend's copy. A fingerprint (profile count + newest change per install) skips the scan
# when nothing changed since the last clean check.
Emit @{ type = 'step'; id = 'pedals'; label = $checks.pedals; status = 'run' }
$tpDirs = @(Get-ChildItem (Join-Path $RetroFE 'launchers.windows') -Filter *.conf -File -ErrorAction SilentlyContinue | ForEach-Object {
  $m = Select-String -LiteralPath $_.FullName -Pattern '^\s*executable\s*=\s*(.+TeknoParrotUi\.exe)\s*$' | Select-Object -First 1
  if ($m) { $e = $m.Matches[0].Groups[1].Value.Trim().Trim('"'); if (-not [IO.Path]::IsPathRooted($e)) { $e = Join-Path $RetroFE $e }; Split-Path $e } } |
  Where-Object { Test-Path (Join-Path $_ 'UserProfiles') } | Sort-Object -Unique)
if (-not $tpDirs) { Add-Result 'pedals' $checks.pedals 'OK' 'no TeknoParrot launcher in this frontend' }
else {
  $fp = ($tpDirs | ForEach-Object { $fs = @(Get-ChildItem (Join-Path $_ 'UserProfiles') -Filter *.xml -File -ErrorAction SilentlyContinue); $n = 0L; foreach ($f in $fs) { if ($f.LastWriteTimeUtc.Ticks -gt $n) { $n = $f.LastWriteTimeUtc.Ticks } }; "$_|$($fs.Count)|$n" }) -join ';'
  $fpFile = Join-Path $ManifestDir 'pedals.fingerprint'
  if ((Test-Path $fpFile) -and (Get-Content $fpFile -Raw).Trim() -eq $fp) { Add-Result 'pedals' $checks.pedals 'OK' "unchanged since the last check ($($tpDirs.Count) TeknoParrot installs)" }
  else {
    $rep = Join-Path $PSScriptRoot 'Repair-TPPedals.ps1'
    $o = & $rep -TpDir $tpDirs *>&1 | Out-String
    $wrong = [regex]::Match($o, '(\d+) profile\(s\) with the brake or clutch on the wrong pedal')
    if ($wrong.Success -and $fix) {
      $o2 = & $rep -TpDir $tpDirs -BackupRoot (Join-Path $ManifestDir 'backup') -Apply *>&1 | Out-String
      $done = @([regex]::Matches($o2, '(?m)^fixed (\S+)') | ForEach-Object { $_.Groups[1].Value })
      Add-Result 'pedals' $checks.pedals 'FIXED' "brake / clutch back on the right pedal in $($done -join ', ') (profiles backed up)"
    } elseif ($wrong.Success) { Add-Result 'pedals' $checks.pedals 'WARN' "$($wrong.Groups[1].Value) game(s) have the brake or clutch on the wrong pedal - Repair-TPPedals.ps1 -Apply" }
    else { Add-Result 'pedals' $checks.pedals 'OK' "every TeknoParrot game uses clutch LEFT, brake MIDDLE, gas RIGHT" }
    # remember the state only when it is clean (after a fix the files changed: recompute)
    if (-not $wrong.Success -or $fix) {
      $fp = ($tpDirs | ForEach-Object { $fs = @(Get-ChildItem (Join-Path $_ 'UserProfiles') -Filter *.xml -File -ErrorAction SilentlyContinue); $n = 0L; foreach ($f in $fs) { if ($f.LastWriteTimeUtc.Ticks -gt $n) { $n = $f.LastWriteTimeUtc.Ticks } }; "$_|$($fs.Count)|$n" }) -join ';'
      Set-Content $fpFile $fp -Encoding ascii
    }
  }
}
# wheel: every TeknoParrot driving game this frontend launches has its steering, gas, brake, paddles and gears on the
# G29 (Test-WheelBindings.ps1, read-only). Only reported, never changed here: a wrong or missing binding needs a person
# to choose the fix (WheelMap). Skipped while no profile changed since the last clean check.
Emit @{ type = 'step'; id = 'wheel'; label = $checks.wheel; status = 'run' }
if (-not $tpDirs) { Add-Result 'wheel' $checks.wheel 'OK' 'no TeknoParrot launcher in this frontend' }
# a cabinet without a wheel has nothing to bind (the pedestal showed 471 'controls to look at', 2026-11-29)
elseif ($cab -and $cab.capabilities -and -not $cab.capabilities.wheel) { Add-Result 'wheel' $checks.wheel 'OK' 'no wheel on this cabinet - nothing to bind' }
else {
  $wfp = ($tpDirs | ForEach-Object { $fs = @(Get-ChildItem (Join-Path $_ 'UserProfiles') -Filter *.xml -File -ErrorAction SilentlyContinue); $n = 0L; foreach ($f in $fs) { if ($f.LastWriteTimeUtc.Ticks -gt $n) { $n = $f.LastWriteTimeUtc.Ticks } }; "$_|$($fs.Count)|$n" }) -join ';'
  $wfpFile = Join-Path $ManifestDir 'wheel-bindings.fingerprint'
  if ((Test-Path $wfpFile) -and (Get-Content $wfpFile -Raw).Trim() -eq $wfp) { Add-Result 'wheel' $checks.wheel 'OK' 'unchanged since the last check' }
  else {
    $wo = & (Join-Path $PSScriptRoot 'Test-WheelBindings.ps1') -TeknoParrot $tpDirs *>&1 | Out-String
    $sum = [regex]::Match($wo, '(\d+) driving game profiles, (\d+) controls checked: (\d+) ok, (\d+) to look at')
    $games = @([regex]::Matches($wo, '(?m)^  \S.*\\UserProfiles\\([^\\\r\n]+)\.xml\s*$') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique)
    if (-not $sum.Success) { Add-Result 'wheel' $checks.wheel 'WARN' 'Test-WheelBindings.ps1 gave no result' }
    elseif ([int]$sum.Groups[4].Value -gt 0) { Add-Result 'wheel' $checks.wheel 'WARN' ("{0} control(s) to look at in {1} - run tools\Test-WheelBindings.ps1, fix with WheelMap" -f $sum.Groups[4].Value, (($games | Select-Object -First 6) -join ', ') + $(if ($games.Count -gt 6) { " (+$($games.Count - 6) more)" })) }
    else { Add-Result 'wheel' $checks.wheel 'OK' ("{0} driving games, all {1} controls on the G29" -f $sum.Groups[1].Value, $sum.Groups[2].Value); Set-Content $wfpFile $wfp -Encoding ascii }
  }
}
# forces: how hard each game pushes the wheel is as the repo's list says (catalog\wheel-forces.json, compared by
# Set-WheelForces.ps1, read-only here). Only reported: a game somebody is tuning differs on purpose until it is captured.
# Not for the self-test's temporary frontends (their games are the live cabinet's).
Emit @{ type = 'step'; id = 'forces'; label = $checks.forces; status = 'run' }
if ($RetroFE.StartsWith($env:TEMP, [StringComparison]::OrdinalIgnoreCase)) { Add-Result 'forces' $checks.forces 'OK' 'temporary frontend - not checked' }
elseif (-not ($cab -and $cab.capabilities -and $cab.capabilities.wheel)) { Add-Result 'forces' $checks.forces 'OK' 'no wheel on this cabinet - nothing to compare' }
# finding the settings files takes ~15 s the first time (then a week from memory): never in the quick check at boot
elseif ($Fast -and -not (Test-Path -LiteralPath (Join-Path $ManifestDir 'wheel-forces.files.json'))) { Add-Result 'forces' $checks.forces 'OK' 'not looked at yet - the next full check does' }
else {
  try {
    $fo = & (Join-Path $PSScriptRoot 'Set-WheelForces.ps1') -Cache (Join-Path $ManifestDir 'wheel-forces.files.json') *>&1 | Out-String
    $fsum = [regex]::Match($fo, 'wheel forces: (\d+) games as the catalog says, (\d+) differ')
    $fgames = @([regex]::Matches($fo, '(?m)^  (\S[^\r\n]*?)\s*$') | ForEach-Object { $_.Groups[1].Value } | Where-Object { $_ -notlike 'not in the catalog*' })
    if ($fo -match 'no FFBPlugin\.ini found') { Add-Result 'forces' $checks.forces 'OK' 'no game with the force feedback plug-in here' }
    elseif (-not $fsum.Success) { Add-Result 'forces' $checks.forces 'WARN' 'Set-WheelForces.ps1 gave no result' }
    elseif ([int]$fsum.Groups[2].Value -gt 0) { Add-Result 'forces' $checks.forces 'WARN' ("{0} game(s) differ from the list: {1} - run tools\Set-WheelForces.ps1 to see them; -Apply puts the list's values back, -Capture keeps this cabinet's" -f $fsum.Groups[2].Value, (($fgames | Select-Object -First 6) -join ', ') + $(if ($fgames.Count -gt 6) { " (+$($fgames.Count - 6) more)" })) }
    else { Add-Result 'forces' $checks.forces 'OK' ("{0} games, all as the list says" -f $fsum.Groups[1].Value) }
  } catch { Add-Result 'forces' $checks.forces 'WARN' "could not compare: $($_.Exception.Message)" }
}
# updates: the cabinet keeps itself on the latest main + RetroFE build (Update-Cabinet.ps1, scheduled task "ArcadeMaster
# Update"). A missing task is put back (AM_SYSTEM_DRYRUN=1: only shown); the last failed pull / build is reported.
# Not for the self-test's temporary frontends.
Emit @{ type = 'step'; id = 'updates'; label = $checks.updates; status = 'run' }
if ($RetroFE.StartsWith($env:TEMP, [StringComparison]::OrdinalIgnoreCase)) { Add-Result 'updates' $checks.updates 'OK' 'temporary frontend - not checked' }
# a release install (no git clone) updates from GitHub releases when ArcadeMaster.exe starts (Update-Release.ps1): no
# git-pull task is scheduled behind the user's back, and its absence is no warning
elseif (-not (Test-Path -LiteralPath (Join-Path (Split-Path $PSScriptRoot) '.git'))) { Add-Result 'updates' $checks.updates 'OK' 'release install: updates come from GitHub releases at each start' }
else {
  $uDid = @(); $uWarn = @()
  $task = Get-ScheduledTask -TaskName 'ArcadeMaster Update' -ErrorAction SilentlyContinue
  $pwsh = (Get-Command pwsh -ErrorAction SilentlyContinue).Source
  if (-not $task) {
    if ($fix -and $pwsh -and -not $env:AM_SYSTEM_DRYRUN) {
      & $pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Update-Cabinet.ps1') -Root $RetroFE -ManifestDir $ManifestDir -Install *>&1 | Out-Null
      if (Get-ScheduledTask -TaskName 'ArcadeMaster Update' -ErrorAction SilentlyContinue) { $uDid += 'automatic updates were off - scheduled again (every 15 min)' } else { $uWarn += 'automatic updates are off and could not be scheduled' }
    } else { $uWarn += "automatic updates are off - run: pwsh tools\Update-Cabinet.ps1 -Root '$RetroFE' -Install$(if (-not $pwsh) { ' (needs PowerShell 7)' })" }
  } else {
    # a task registered before 2026-11-29 starts PowerShell directly: its console flashes over the menus or a game every
    # 15 minutes. Wrap the SAME command in conhost --headless (its arguments - the cabinet's own -BuildRoot ... - are kept).
    $a = @($task.Actions)[0]; $conhost = Join-Path $env:SystemRoot 'System32\conhost.exe'
    if ($a -and $a.Execute -notmatch '(?i)conhost' -and [Environment]::OSVersion.Version.Build -ge 17763 -and (Test-Path $conhost)) {
      if ($fix -and -not $env:AM_SYSTEM_DRYRUN) {
        try {
          $na = New-ScheduledTaskAction -Execute $conhost -Argument ("--headless `"$($a.Execute)`" $($a.Arguments)") -WorkingDirectory $a.WorkingDirectory
          Set-ScheduledTask -TaskName 'ArcadeMaster Update' -Action $na -ErrorAction Stop | Out-Null
          $uDid += 'automatic updates now run without a console window flashing on screen'
        } catch { $uWarn += "automatic updates flash a console window every 15 min - could not change the task: $($_.Exception.Message)" }
      } else { $uWarn += 'automatic updates flash a console window every 15 min (the health check with repairs on fixes it)' }
    }
  }
  $ulog = Join-Path $ManifestDir 'update-cabinet.log'
  $last = if (Test-Path $ulog) { Get-Content $ulog -Tail 1 } else { '' }
  if ($last -match 'FAILED|can''t compile|pull failed') { $uWarn += ($last -replace '^\[[^\]]+\]\s*', 'last update: ') }
  $exeNow = Get-ChildItem (Join-Path $RetroFE 'retrofe\am-build.txt') -ErrorAction SilentlyContinue
  $buildTxt = if ($exeNow) { ((Get-Content $exeNow.FullName | Where-Object { $_ -match '^key=' }) -replace '^key=', '') } else { 'not from Update-Cabinet' }
  if ($uWarn) { Add-Result 'updates' $checks.updates 'WARN' (($uWarn + $uDid) -join '; ') }
  elseif ($uDid) { Add-Result 'updates' $checks.updates 'FIXED' ($uDid -join '; ') }
  else { Add-Result 'updates' $checks.updates 'OK' "every 15 min; RetroFE build $buildTxt" }
}
# system: the admin-only helpers (GPU reset, USB self-heal ... tools\Install-SystemTasks.ps1). Only shown - installing
# needs admin rights, so "Set up this PC" or the script itself does it (one prompt). An update that brings a new helper
# shows up here as waiting.
Emit @{ type = 'step'; id = 'system'; label = $checks.system; status = 'run' }
try {
  $sj = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Install-SystemTasks.ps1') -ManifestDir $ManifestDir -Check | Out-String | ConvertFrom-Json
  $sw = @($sj.items | Where-Object { @($sj.waiting) -contains $_.id } | ForEach-Object { $_.task })
  if ($sw.Count) { Add-Result 'system' $checks.system 'WARN' ("not installed or out of date: $($sw -join ', ') - tray > Set up this PC (asks for admin once)") }
  else { Add-Result 'system' $checks.system 'OK' (@($sj.items | ForEach-Object { $_.task }) -join ', ') }
} catch { Add-Result 'system' $checks.system 'WARN' "could not check: $($_.Exception.Message)" }
# tactile: when the bass shakers are switched on (Tools > Bass Shakers, manifest\tactile.json) the game sound goes
# through VoiceMeeter. After a restart VoiceMeeter may not be running - then no game has sound at all - so it is started
# again; a missing shaker card is reported (unplugged).
Emit @{ type = 'step'; id = 'tactile'; label = $checks.tactile; status = 'run' }
$tj = Join-Path $ManifestDir 'tactile.json'
$ts = if (Test-Path $tj) { Get-Content $tj -Raw | ConvertFrom-Json } else { $null }
if (-not $ts -or -not $ts.on) { Add-Result 'tactile' $checks.tactile 'OK' 'off (Tools > Bass Shakers On-Off)' }
else {
  $vmExe = 'C:\Program Files (x86)\VB\Voicemeeter\voicemeeter.exe'
  $tDid = @(); $tWarn = @()
  if (-not @(Get-Process voicemeeter -ErrorAction SilentlyContinue).Count) {
    if ($fix -and (Test-Path $vmExe)) { Start-Process $vmExe -WindowStyle Minimized; $tDid += 'VoiceMeeter was not running (no game sound) - started' } else { $tWarn += 'VoiceMeeter is not running - games have no sound until it is started' }
  }
  $card = [string]$ts.shaker
  if ($card -and -not @(Get-PnpDevice -Class AudioEndpoint -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -eq $card -and $_.Status -eq 'OK' }).Count) { $tWarn += "shaker sound card '$card' not found - plugged in?" }
  if ($tWarn) { Add-Result 'tactile' $checks.tactile 'WARN' (($tWarn + $tDid) -join '; ') }
  elseif ($tDid) { Add-Result 'tactile' $checks.tactile 'FIXED' ($tDid -join '; ') }
  else { Add-Result 'tactile' $checks.tactile 'OK' "on: $card at $($ts.strength)%" }
}
# previews: the game list plays each game's light preview video (am_video, tools\New-PreviewMedia.py). A menu with none at
# all shows no game video anywhere (a new cabinet before its first Rebuild Game Menus); fewer than all is normal (some
# games have no video). Counts per menu of the main menu.
Emit @{ type = 'step'; id = 'previews'; label = $checks.previews; status = 'run' }
$colRoot = Join-Path $RetroFE 'collections'
$menus = @(Get-Content (Join-Path $colRoot 'Main\menu.txt') -ErrorAction SilentlyContinue | Where-Object { $_.Trim() -and (Test-Path (Join-Path $colRoot "$($_.Trim())")) } | ForEach-Object { $_.Trim() })
$pv = foreach ($mn in $menus) {
  $subs = @(Get-ChildItem (Join-Path $colRoot $mn) -Filter *.sub -File -ErrorAction SilentlyContinue)
  if (-not $subs) { continue }
  $tot = 0; $have = 0
  foreach ($sub in $subs) {
    $vdir = Join-Path $colRoot "$($sub.BaseName)\medium_artwork\am_video"
    $vids = @{}; foreach ($v in @(Get-ChildItem $vdir -File -ErrorAction SilentlyContinue)) { $vids[$v.BaseName.ToLower()] = 1 }
    foreach ($it in @(Get-Content $sub.FullName | Where-Object { $_.Trim() })) { $tot++; if ($vids.ContainsKey($it.Trim().ToLower())) { $have++ } }
  }
  [pscustomobject]@{ menu = $mn; have = $have; total = $tot }
}
$pv = @($pv)
if (-not $pv.Count) { Add-Result 'previews' $checks.previews 'OK' 'no game menus to check' }
else {
  $txt = ($pv | ForEach-Object { "$($_.menu) $($_.have)/$($_.total)" }) -join ', '
  $none = @($pv | Where-Object { $_.total -gt 0 -and $_.have -eq 0 })
  if ($none) { Add-Result 'previews' $checks.previews 'WARN' "$txt - $(($none | ForEach-Object { $_.menu }) -join ', ') shows no game video: Tools > Rebuild Game Menus makes them (needs ffmpeg)" }
  else { Add-Result 'previews' $checks.previews 'OK' $txt }
}
# crashes: Windows writes every program crash to the Application log (source "Application Error", event 1000) with the
# program, the module it crashed in and the exception code. Report the last 24 h for this cabinet's games, their
# emulators and the frontend, by game title, with a plain reason where the module says something. Report only.
Emit @{ type = 'step'; id = 'crashes'; label = $checks.crashes; status = 'run' }
$names = @{}   # lower-case program file name -> what to call it
# the crash events first (0.4 s): the game catalog is read only when there is a crash to put a name to. Reading
# games.json at every start cost 20-75 s of boot on the 2P stand-up (measured 2026-11-29), with no crash to name.
$crashEvents = @(Get-WinEvent -FilterHashtable @{ LogName = 'Application'; ProviderName = 'Application Error'; Id = 1000; StartTime = (Get-Date).AddHours(-$CrashHours) } -ErrorAction SilentlyContinue)
$gj = Join-Path $ManifestDir 'games.json'
# the frontend and the emulators the launchers run are named first (cheap); the game catalog only for a crashed program
# nothing else names - a Windows game's own .exe. A frontend that was stopped counts as a crash too, and reading the
# whole catalog for it cost 23 s of the next start (2P stand-up, 2026-11-29).
$names['retrofe.exe'] = 'the frontend (RetroFE)'
foreach ($lc in Get-ChildItem (Join-Path $RetroFE 'launchers.windows') -Filter *.conf -File -ErrorAction SilentlyContinue) {
  $m = Select-String -LiteralPath $lc.FullName -Pattern '^\s*executable\s*=\s*(.+\.exe)\s*$' | Select-Object -First 1
  if ($m) { $k = [IO.Path]::GetFileName($m.Matches[0].Groups[1].Value.Trim().Trim('"')).ToLower(); if (-not $names.ContainsKey($k)) { $names[$k] = "$($lc.BaseName) (emulator)" } }
}
$unnamed = @($crashEvents | ForEach-Object { ([string]$_.Properties[0].Value).ToLower() } | Where-Object { -not $names.ContainsKey($_) } | Select-Object -Unique)
if ($unnamed.Count -and (Test-Path $gj)) {
  foreach ($g in @((Get-Content $gj -Raw | ConvertFrom-Json).games)) {
    foreach ($v in @($g.variants.PSObject.Properties | ForEach-Object { $_.Value })) {
      foreach ($pp in @($v.file, $v.gamePath)) { if ($pp -and $pp -match '(?i)\.exe$') { $k = [IO.Path]::GetFileName($pp).ToLower(); if ($unnamed -contains $k -and -not $names.ContainsKey($k)) { $names[$k] = $g.title } } }
    }
  }
}
$why = { param($mod, $code)
  switch -Regex ($mod) {
    '^(nvwgf2umx|nvoglv64|nvd3dumx|atiumd|amdxx|igd)' { 'in the graphics driver'; break }
    '^(xinput|dinput8|opengl32|d3d9|d3d11|dxgi)\.dll$' { "in $mod - often TeknoParrot's / the FFB plugin's controller or graphics layer"; break }
    '^(OpenParrot|TeknoParrot|ElfLdr|budgieloader)' { 'in the TeknoParrot loader'; break }
    '^(ntdll|KERNELBASE|ucrtbase|USER32)\.dll$' { "inside the program itself ($mod, code 0x$code)"; break }
    default { "in $mod (code 0x$code)" }
  } }
# Known, harmless: Supermodel with the force feedback plug-in (its own opengl32.dll beside Supermodel.exe) ends with an
# access violation AFTER the game has closed - on every exit, on RACE1 and RACE2 alike (measured 2026-11-27, plug-in
# log shows a clean detach). Counted and said, but not a warning. Without the plug-in a Supermodel crash is a real one.
$ffbExit = $false
foreach ($lc in Get-ChildItem (Join-Path $RetroFE 'launchers.windows') -Filter *.conf -File -ErrorAction SilentlyContinue) {
  $m = Select-String -LiteralPath $lc.FullName -Pattern '^\s*executable\s*=\s*(.+Supermodel\.exe)\s*$' | Select-Object -First 1
  if ($m) { $sx = $m.Matches[0].Groups[1].Value.Trim().Trim('"'); if (-not [IO.Path]::IsPathRooted($sx)) { $sx = Join-Path $RetroFE $sx }; if (Test-Path -LiteralPath (Join-Path (Split-Path $sx) 'opengl32.dll')) { $ffbExit = $true } }
}
$crash = @($crashEvents |
  ForEach-Object { $p = $_.Properties; $exe = ([string]$p[0].Value).ToLower(); if ($names.ContainsKey($exe)) { [pscustomobject]@{ who = $names[$exe]; when = $_.TimeCreated; why = (& $why ([string]$p[3].Value) ([string]$p[6].Value)); known = ($exe -eq 'supermodel.exe' -and $ffbExit) } } })
if (-not $crash.Count) { Add-Result 'crashes' $checks.crashes 'OK' "no game, emulator or frontend crash in the last $CrashHours h ($($names.Count) programs watched)" }
else {
  $lines = foreach ($grp in $crash | Group-Object who) { $last = $grp.Group | Sort-Object when | Select-Object -Last 1; "{0} crashed {1}x, last {2:HH:mm} {3}" -f $grp.Name, $grp.Count, $last.when, $last.why }
  # all of them the known one: said, but not an alarm
  if (-not @($crash | Where-Object { -not $_.known }).Count) { Add-Result 'crashes' $checks.crashes 'OK' ("known and harmless: Sega Model 3 closes with an error after every game while its force feedback plug-in is on ({0}x in the last {1} h); play is not affected" -f $crash.Count, $CrashHours) }
  else { Add-Result 'crashes' $checks.crashes 'WARN' ($lines -join '; ') }
}
# wheel force feedback driver: Windows lists force feedback for a wheel through a maker's driver (registry OEMForceFeedback
# CLSID). Uninstalling Logitech G HUB removes that driver but leaves the entry (DESKTOP-RACE1, 2026-11-26): the wheel
# still shows up with "force feedback", yet every program fails to open it - no force in the menus or in any game.
Emit @{ type = 'step'; id = 'ffbdriver'; label = $checks.ffbdriver; status = 'run' }
try {
  $ffbBad = @(); $ffbOk = 0
  foreach ($ok in Get-ChildItem 'HKCU:\System\CurrentControlSet\Control\MediaProperties\PrivateProperties\Joystick\OEM' -ErrorAction SilentlyContinue) {
    $fk = Join-Path $ok.PSPath 'OEMForceFeedback'; if (-not (Test-Path $fk)) { continue }
    if ($ok.PSChildName -notmatch 'VID_([0-9A-F]{4})&PID_([0-9A-F]{4})') { continue }
    $present = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -match [regex]::Escape($ok.PSChildName) }).Count
    if (-not $present) { continue }                                          # only controllers plugged in now
    $clsid = [string](Get-ItemProperty $fk -ErrorAction SilentlyContinue).CLSID; if (-not $clsid) { continue }
    $reg = @('HKLM:\SOFTWARE\Classes\CLSID', 'HKLM:\SOFTWARE\WOW6432Node\Classes\CLSID', 'HKCU:\SOFTWARE\Classes\CLSID') | Where-Object { $dll = (Get-ItemProperty (Join-Path $_ "$clsid\InprocServer32") -ErrorAction SilentlyContinue).'(default)'; $dll -and (Test-Path ([Environment]::ExpandEnvironmentVariables($dll))) }
    $nm = [string](Get-ItemProperty $ok.PSPath).OEMName
    if ($reg) { $ffbOk++ } else { $ffbBad += $nm }
  }
  if ($ffbBad) { Add-Result 'ffbdriver' $checks.ffbdriver 'WARN' ("no force feedback in games or menus: the driver for '" + ($ffbBad -join "', '") + "' is missing - the wheel maker's software (Logitech G HUB, or Logitech Gaming Software) was uninstalled; install it again") }
  elseif ($ffbOk) { Add-Result 'ffbdriver' $checks.ffbdriver 'OK' "$ffbOk wheel(s) with their force feedback driver in place" }
  else { Add-Result 'ffbdriver' $checks.ffbdriver 'OK' 'no force feedback wheel plugged in' }
} catch { Add-Result 'ffbdriver' $checks.ffbdriver 'OK' "not checked: $($_.Exception.Message)" }
# Logitech G HUB on a wheel cabinet: it is the wheel's driver (force feedback, and the Options / dial / PS buttons), and
# a G HUB update once stopped the wheel (James, 2026-11-27: "we have to run an old version - latest the wheel stopped
# working"). Warns when the installed version is not one proven on a cabinet (catalog\ghub.json) and when G HUB is set to
# update itself. Read-only: its update switch is an administrator's file (Settings > untick "Enable automatic updates").
Emit @{ type = 'step'; id = 'ghub'; label = $checks.ghub; status = 'run' }
try {
  $ghWheel = @(Get-PnpDevice -PresentOnly -Class HIDClass -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -match 'VID_046D&PID_(C24F|C260|C262|C266|C267|C26D|C26E|C272|C29B|C294)' }).Count
  $ghVerFile = Join-Path $env:ProgramData 'LGHUB\version.json'
  if (-not $ghWheel) { Add-Result 'ghub' $checks.ghub 'OK' 'no Logitech wheel plugged in' }
  elseif (-not (Test-Path $ghVerFile)) { Add-Result 'ghub' $checks.ghub 'WARN' 'a Logitech wheel is plugged in but G HUB is not installed: no force feedback, and the Options / dial / PS buttons can go dead' }
  else {
    $ghVer = [string](Get-Content $ghVerFile -Raw | ConvertFrom-Json).version
    $ghGood = @(); $ghCat = Join-Path (Split-Path $PSScriptRoot) 'catalog\ghub.json'; if (Test-Path $ghCat) { $ghGood = @((Get-Content $ghCat -Raw | ConvertFrom-Json).goodVersions) }
    $ghAuto = $false; $ghPc = Join-Path $env:ProgramData 'LGHUB\periodic_check.json'
    if (Test-Path $ghPc) { try { $pcj = Get-Content $ghPc -Raw | ConvertFrom-Json; $ghAuto = [bool]$pcj.checkPeriodically -or [bool]$pcj.downloadAutomatically } catch { } }
    $ghWarn = @()
    if ($ghGood -and $ghGood -notcontains $ghVer) { $ghWarn += "version $ghVer is not one proven with the wheel ($($ghGood -join ', ')) - if the wheel misbehaves, go back to that version" }
    if ($ghAuto) { $ghWarn += 'G HUB updates itself (a newer version stopped the wheel once): in G HUB, Settings, untick "Enable automatic updates"' }
    if ($ghWarn) { Add-Result 'ghub' $checks.ghub 'WARN' ("G HUB $ghVer`: " + ($ghWarn -join '; ')) } else { Add-Result 'ghub' $checks.ghub 'OK' "G HUB $ghVer, a version proven with the wheel; automatic updates off" }
  }
} catch { Add-Result 'ghub' $checks.ghub 'OK' "not checked: $($_.Exception.Message)" }
# graphics driver: the newest driver from NVIDIA / AMD for this card (legacy cards included), looked up by
# Update-GpuDriver.ps1 in the background at most once a day - this check only reads its last answer, never waits
Emit @{ type = 'step'; id = 'gpu'; label = $checks.gpu; status = 'run' }
$gf = Join-Path $ManifestDir 'gpu-driver.json'; $gd = $null; if (Test-Path $gf) { try { $gd = Get-Content $gf -Raw | ConvertFrom-Json } catch { } }
if (-not $gd -or ((Get-Date) - [datetime]$gd.checked).TotalHours -ge 24) {
  try { Start-Process powershell -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $PSScriptRoot 'Update-GpuDriver.ps1')`"", '-Cache', "`"$gf`"") | Out-Null } catch { }
}
if (-not $gd) { Add-Result 'gpu' $checks.gpu 'OK' 'looking up the newest driver (answer at the next check)' }
else {
  $old = @($gd.cards | Where-Object { $_.newer })
  if ($old) { Add-Result 'gpu' $checks.gpu 'WARN' (($old | ForEach-Object { "$($_.card): $($_.installed) installed, $($_.latest) available ($($_.date)) - Tools > Graphics Driver" }) -join '; ') }
  else { Add-Result 'gpu' $checks.gpu 'OK' ((@($gd.cards) | ForEach-Object { "$($_.card) $($_.installed)$(if ($_.latest) { ' (newest)' })" }) -join '; ') }
}
# vulkan: the graphics driver's Vulkan part is known to Windows. RACE1 2026-12-25: the NVIDIA driver's files were
# there but Windows' list of them was empty, so TeknoParrot's TeknoVegas drew in software (California Speed at 57%
# speed with stuttering sound). Read-only; putting the entry back takes a driver reinstall (admin).
Emit @{ type = 'step'; id = 'vulkan'; label = $checks.vulkan; status = 'run' }
try {
  . (Join-Path $PSScriptRoot 'lib\AmMachine.ps1')
  $vkInfo = Get-AmVulkan; $vk = @($vkInfo.files); $cards = @($vkInfo.cards)
  if (-not $cards) { Add-Result 'vulkan' $checks.vulkan 'OK' 'no NVIDIA, AMD or Intel graphics card found - not checked' }
  elseif ($vk) { Add-Result 'vulkan' $checks.vulkan 'OK' ("ready ({0})" -f (($cards | Select-Object -Unique) -join ', ')) }
  else { Add-Result 'vulkan' $checks.vulkan 'WARN' ("{0}: Windows has no Vulkan driver listed, so games that draw with Vulkan fall back to slow drawing or do not start. Reinstall the graphics driver (Tools > Graphics Driver) to put it back" -f (($cards | Select-Object -Unique) -join ', ')) }
} catch { Add-Result 'vulkan' $checks.vulkan 'OK' "not checked: $($_.Exception.Message)" }
# emulators: each one the menus use against its newest official release (Update-Emulators.ps1, once a day in the
# background, like the driver); this check only reads the last answer. Updates are offered in Tools > Emulator Updates.
Emit @{ type = 'step'; id = 'emulators'; label = $checks.emulators; status = 'run' }
$ef = Join-Path $ManifestDir 'emulator-versions.json'; $ev = $null; if (Test-Path $ef) { try { $ev = Get-Content $ef -Raw | ConvertFrom-Json } catch { } }
if (-not $ev -or ((Get-Date) - [datetime]$ev.checked).TotalHours -ge 24) {
  try { Start-Process powershell -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $PSScriptRoot 'Update-Emulators.ps1')`"", '-RetroFE', "`"$RetroFE`"", '-ManifestDir', "`"$ManifestDir`"") | Out-Null } catch { }
}
if (-not $ev) { Add-Result 'emulators' $checks.emulators 'OK' 'looking up the newest versions (answer at the next check)' }
else {
  $can = @($ev.emulators | Where-Object { $_.status -eq 'newer' -and $_.action -eq 'update' })
  $info = @($ev.emulators | Where-Object { $_.status -eq 'newer' -and $_.action -ne 'update' })
  $txt = @($can | ForEach-Object { "$($_.name) $($_.installed) -> $($_.latest)" }) + @($info | ForEach-Object { "$($_.name) $($_.latest) exists (shown only)" })
  if ($can) { Add-Result 'emulators' $checks.emulators 'WARN' ("$($can.Count) update(s) ready - Tools > Emulator Updates: " + ($txt -join '; ')) }
  else { Add-Result 'emulators' $checks.emulators 'OK' ("$(@($ev.emulators).Count) checked, none to update" + $(if ($info) { '; ' + ($txt -join '; ') })) }
}

# logs
Emit @{ type = 'step'; id = 'logs'; label = $checks.logs; status = 'run' }
$did = @(); $log = Join-Path $RetroFE 'log.txt'
if ((Test-Path $log) -and (Get-Item $log).Length -gt 20MB -and $fix) { Move-Item $log "$log.$(Get-Date -f yyyyMMdd-HHmmss).old" -Force; $did += 'log.txt rotated' }
foreach ($old in Get-ChildItem $RetroFE -Filter '*.old' -File | Sort-Object LastWriteTime -Descending | Select-Object -Skip 3) { if ($fix) { Remove-Item $old.FullName -Force } }
$crash = @(Get-ChildItem $RetroFE -Directory -Filter 'crash-*' | Sort-Object Name -Descending)
# real crashes (a minidump, or the crash handler's FATAL CRASH line) go to the NAS once, before the local cap below drops
# them: Z:\ArcadeMaster\reports\crashes\<PC>\<folder> (docs/14 item 9). A folder from a killed or closed RetroFE has
# neither and stays local. sent.txt marks a folder as copied.
$crashShare = [IO.Path]::Combine('Z:\ArcadeMaster\reports\crashes', $env:COMPUTERNAME); $sent = 0
# only where our NAS really is: on somebody else's PC Z: may be their own drive, and nothing of ours belongs there
$nasHere = Test-Path -LiteralPath 'Z:\ArcadeMaster\reports'
foreach ($c in @(if ($nasHere) { $crash })) {
  if (Test-Path (Join-Path $c.FullName 'sent.txt')) { continue }
  $real = (Test-Path (Join-Path $c.FullName 'retrofe_crash.dmp')) -or (Select-String -LiteralPath (Join-Path $c.FullName 'log.txt') -Pattern 'FATAL CRASH' -Quiet -ErrorAction SilentlyContinue)
  if (-not $real -or -not $fix) { continue }
  try {
    $dst = Join-Path $crashShare $c.Name; New-Item -ItemType Directory -Force $dst | Out-Null
    Copy-Item (Join-Path $c.FullName '*') $dst -Force
    Set-Content (Join-Path $c.FullName 'sent.txt') "$dst`r`n$(Get-Date -Format s)" -Encoding ascii; $sent++
  } catch { break }                                    # NAS away: next time
}
if ($sent) { $did += "$sent crash report(s) sent to $crashShare" }
# the hitch log (perfLog, patch 0014) in one line: how many frames went over 33 ms in this log, and the worst
$hitches = @(if (Test-Path $log) { Select-String -LiteralPath $log -Pattern 'hitch (\d+) ms' -ErrorAction SilentlyContinue | ForEach-Object { [int]$_.Matches[0].Groups[1].Value } })
$hitchNote = if ($hitches.Count) { "; $($hitches.Count) hitch(es) in log.txt, worst $(($hitches | Measure-Object -Maximum).Maximum) ms" } else { '' }
if ($crash.Count -gt 10 -and $fix) { $crash | Select-Object -Skip 10 | ForEach-Object { Remove-AmTree $_.FullName }; $did += "pruned $($crash.Count - 10) old crash folder(s)" }
if ($did) { Add-Result 'logs' $checks.logs 'FIXED' (($did -join '; ') + $hitchNote) } else { Add-Result 'logs' $checks.logs 'OK' "$($crash.Count) crash folder(s) kept$hitchNote" }

# disk
Emit @{ type = 'step'; id = 'disk'; label = $checks.disk; status = 'run' }
$drv = (Get-Item $RetroFE).PSDrive; $free = [Math]::Round($drv.Free / 1GB, 1)
# ... and a drive that is failing: Windows logs a bad block (disk 7), a retried or failed read (disk 51 / 153) and file
# system damage (Ntfs 55 / 98) to the System log. Read only: the drives that had any in the last 7 days, by letter.
# (2P stand-up, 2026-11-30: the frontend's SSD logged 5 bad blocks in a day and one art folder became unreadable -
# nobody knew until a sync stopped on it.)
$diskBad = @()
try {
  $dev = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'disk', 'Ntfs'; Id = 7, 51, 153, 55, 98; StartTime = (Get-Date).AddDays(-7) } -ErrorAction Stop)
  foreach ($g in $dev | Group-Object { if ($_.Message -match 'Harddisk(\d+)') { $Matches[1] } elseif ($_.Message -match '\b([A-Z]):') { $Matches[1] + ':' } else { '?' } }) {
    $kinds = @($g.Group | ForEach-Object { switch ($_.Id) { 7 { 'bad block' } 51 { 'read retried' } 153 { 'read retried' } default { 'file system damage' } } } | Group-Object | ForEach-Object { "$($_.Name) x$($_.Count)" })
    $what = $g.Name
    if ($g.Name -match '^\d+$') {
      $letters = @(Get-Partition -DiskNumber ([int]$g.Name) -ErrorAction SilentlyContinue | Where-Object { $_.DriveLetter } | ForEach-Object { "$($_.DriveLetter):" })
      $model = (Get-Disk -Number ([int]$g.Name) -ErrorAction SilentlyContinue).FriendlyName
      $what = "disk $($g.Name)$(if ($model) { " ($model)" })$(if ($letters) { ' = ' + ($letters -join ' ') })"
    }
    $diskBad += "$what - $($kinds -join ', '), last $(($g.Group | Sort-Object TimeCreated | Select-Object -Last 1).TimeCreated.ToString('MM-dd HH:mm'))"
  }
} catch { }   # no such event: the common case
$spaceNote = "$free GB free on $($drv.Name):"
# ... and the Windows drive, when the frontend is on another one. (RACE1, 2026-12-26: C: was at 0 GB with the frontend
# on D:, and nothing said so. A graphics driver install failed with no reason shown - it needs about 5 GB on the
# Windows drive however big its own download drive is - and a program update hung for a day.)
$sysFull = ''
$sysName = "$env:SystemDrive".TrimEnd(':')
if ($sysName -and $sysName -ne $drv.Name) {
  try { $sysFree = [Math]::Round((Get-PSDrive $sysName -ErrorAction Stop).Free / 1GB, 1); $spaceNote += ", $sysFree GB on ${sysName}: (Windows)"
    if ($sysFree -lt 10) { $sysFull = "the Windows drive ${sysName}: has only $sysFree GB free - driver installs and updates fail when it is full; clear space or fit a bigger drive" } } catch { }
}
if ($diskBad) { Add-Result 'disk' $checks.disk 'WARN' ("DRIVE ERRORS in the last 7 days - back it up and replace it soon: " + ($diskBad -join '; ') + "; $spaceNote") }
elseif ($free -lt 5) { Add-Result 'disk' $checks.disk 'WARN' "only $spaceNote" }
elseif ($sysFull) { Add-Result 'disk' $checks.disk 'WARN' "$sysFull ($spaceNote)" } else { Add-Result 'disk' $checks.disk 'OK' $spaceNote }

# devices: what AmPanel's hot-plug listener sees (manifest\devices-live.json, written within a second of a plug / pull),
# the last change and the failed USB devices it healed today. A device still failed after its heals is a cable or port.
Emit @{ type = 'step'; id = 'devices'; label = $checks.devices; status = 'run' }
$dl = Join-Path $ManifestDir 'devices-live.json'; $dv = $null; if (Test-Path $dl) { try { $dv = Get-Content $dl -Raw -Encoding UTF8 | ConvertFrom-Json } catch { } }   # AmPanel writes UTF-8 without a BOM (device names in Chinese ...)
if (-not $dv) { Add-Result 'devices' $checks.devices 'OK' 'no live device list yet (AmPanel writes it when it starts)' }
else {
  $kinds = @($dv.present | ForEach-Object { ($_ -split ':')[0] } | Group-Object | ForEach-Object { "$($_.Count) $($_.Name)" })
  $txt = "now: $($kinds -join ', ')"
  if ($dv.lastChange) { $lc = $dv.lastChange; $txt += "; last change $(([datetime]$lc.at).ToString('ddd HH:mm')): " + ((@($(if (@($lc.added).Count) { 'plugged in ' + (@($lc.added) -join ', ') }), $(if (@($lc.removed).Count) { 'removed ' + (@($lc.removed) -join ', ') }), $lc.heal) | Where-Object { $_ }) -join '; ') }
  if ([int]$dv.heals -gt 0 -and $dv.healsDay -eq (Get-Date).ToString('yyyy-MM-dd')) { $txt += "; failed USB devices healed today: $($dv.heals)" }
  if (@($dv.failed).Count) { Add-Result 'devices' $checks.devices 'WARN' ("$txt; still failed: $(@($dv.failed) -join '; ') - if it stays, re-seat its USB cable or move it to another port") }
  elseif ([int]$dv.heals -gt 0 -and $dv.healsDay -eq (Get-Date).ToString('yyyy-MM-dd')) { Add-Result 'devices' $checks.devices 'FIXED' $txt }
  else { Add-Result 'devices' $checks.devices 'OK' $txt }
}
# storage: the central library's folder links (Update-Storage.ps1: links re-pointed when a drive's letter changed, new
# drives' games and emulators linked, storage-map.json refreshed; moves only offered)
Emit @{ type = 'step'; id = 'storage'; label = $checks.storage; status = 'run' }
try {
  $so = & (Join-Path $PSScriptRoot 'Update-Storage.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -Why 'health check' -NoFix:(-not $fix) *>&1 | Out-String
  $sl = ($so -split "`r?`n" | Where-Object { $_ -match '^STORAGE: ' } | Select-Object -Last 1) -replace '^STORAGE: ', ''
  $sst = if ($sl -match 'folder missing') { 'WARN' } elseif ($sl -match 'pointed again|linked from a new drive|hidden until|back on the menus') { 'FIXED' } else { 'OK' }
  Add-Result 'storage' $checks.storage $sst $(if ($sl) { $sl } else { 'no answer from Update-Storage.ps1' })
} catch { Add-Result 'storage' $checks.storage 'WARN' "not checked: $($_.Exception.Message)" }
# every theme's second-screen layouts (the boot checks only the theme in use, from the list this walk refreshes)
if ($Deferred) {
  $fixedL = 0; $allLayouts = & $walkScreens; & $fixScreens $allLayouts
  Add-Result 'screens-all' 'Second-screen layouts (every theme)' $(if ($fixedL) { 'FIXED' } else { 'OK' }) $(if ($fixedL) { "$fixedL layout(s) given monitor= (they drew over the main screen)" } else { "$(@($allLayouts).Count) layout files, all declare their monitor" })
}
}   # end of the -Deferred part (launchers ... storage)

if (-not $Deferred -or $fastLeft.Count) {   # -Deferred: only the -Fast checks the boot's time budget left over
if (-not (Over 'art')) {
# art
Emit @{ type = 'step'; id = 'art'; label = $checks.art; status = 'run' }
$did = @(); $lay = Get-Setting 'layout'
if (-not (Test-Path (Join-Path $RetroFE "layouts\$lay\images\intro\intro_title.png")) -and $fix) { & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'New-CabinetIntro.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -Layout $lay | Out-Null; $did += 'boot intro regenerated' }
$tools = Join-Path $RetroFE 'collections\Tools'
# every cabinet needs a way into its settings from the game menu: install the Tools list when a build has none
if (-not (Test-Path $tools) -and $fix -and (Test-Path (Join-Path $RetroFE 'collections\Main\menu.txt'))) { & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'New-CabinetToolsCollection.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir | Out-Null; $did += 'Tools (settings) list installed on the main menu' }
# button lights: a copied build still points LEDBlinky at the build it was copied from (often the live frontend, which
# LEDBlinky then writes to). When the build has its own LEDBlinky folder, use it, and point its Settings.ini there too.
$lbDir = Get-Setting 'LEDBlinkyDirectory'; $ownLb = Join-Path $RetroFE 'LEDBlinky'
# ...but never when it points at AmPanel's shim (Set-ButtonLights -Engine ArcadeMaster): that is the cut-over, not a
# leftover - "fixing" it silently gave the events back to LEDBlinky and took the lights and marquee from AmPanel
$toShim = $lbDir -and ((Split-Path ([IO.Path]::GetFullPath($lbDir).TrimEnd('\')) -Leaf) -ieq 'ampanel-shim')
if ($fix -and $lbDir -and -not $toShim -and (Test-Path (Join-Path $ownLb 'LEDBlinky.exe')) -and ([IO.Path]::GetFullPath($lbDir).TrimEnd('\') -ne [IO.Path]::GetFullPath($ownLb).TrimEnd('\'))) {
  $oldRoot = Split-Path ([IO.Path]::GetFullPath($lbDir).TrimEnd('\'))
  Set-Setting 'LEDBlinkyDirectory' $ownLb
  $ini = Join-Path $ownLb 'Settings.ini'
  if (Test-Path $ini) {
    if (-not (Test-Path "$ini.am-ledblinky")) { Copy-Item $ini "$ini.am-ledblinky" }
    $txt = [IO.File]::ReadAllText($ini, [Text.Encoding]::Default)
    [IO.File]::WriteAllText($ini, $txt.Replace($oldRoot, $RetroFE.TrimEnd('\')), [Text.Encoding]::Default)
  }
  $did += "button lights use this build's own LEDBlinky (was $lbDir)"
}
if ((Test-Path (Join-Path $tools 'ARCADEMASTER-TOOLS.txt')) -and -not (Get-ChildItem (Join-Path $tools 'medium_artwork\video') -File -ErrorAction SilentlyContinue) -and $fix) { & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'New-ToolsArt.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir | Out-Null; $did += 'Tools art regenerated' }
if ($did) { Add-Result 'art' $checks.art 'FIXED' ($did -join '; ') } else { Add-Result 'art' $checks.art 'OK' 'present' }
}   # art
}   # end of art (-Fast part)

if (-not $Fast) {
# control panel: two buttons that send the same key (learned by Import-LEDBlinkyPanel.py into panel.json). Fine when it
# is one physical button under two names; when they are two buttons, a game cannot tell them apart.
$pj = Join-Path $ManifestDir 'panel.json'
if (Test-Path $pj) {
  $pn = $null; try { $pn = Get-Content $pj -Raw | ConvertFrom-Json } catch { }
  $cl = @(if ($pn -and $pn.clashes) { $pn.clashes })
  if ($cl.Count) {
    $txt = ($cl | ForEach-Object { "$(@($_.buttons) -join ' and ') both send $($_.key)" }) -join '; '
    Add-Result 'panel' $checks.panel 'WARN' "$txt - if they are one button that is fine; if two, give one a new key in the I-PAC config (WinIPAC) and in LEDBlinkyInputMap.xml, then Rebuild Game Menus"
  } else { Add-Result 'panel' $checks.panel 'OK' "$(@($pn.players).Count) players, no two buttons share a key" }
} else { Add-Result 'panel' $checks.panel 'OK' 'not learned on this cabinet (no LEDBlinky button map)' }
}   # end of panel (-Deferred part)

if (-not $Deferred -or $fastLeft.Count) {   # -Deferred: only the -Fast checks the boot's time budget left over
if (-not (Over 'events')) {
# game events: AmPanel ends a game on ONE press of the exit button (and shows its loading card) only when the menu tells
# it that a game started. The menu does that through LEDBlinkyDirectory, pointed at AmPanel's stand-in. RACE1 never had
# the line, so a press of exit only dropped Daytona USA into a small window that would not quit, while RACE2 closed it
# (James, 2026-11-28: "Why are both rigs different!?"). A cabinet with AmPanel and no such line gets it here; a line
# that somebody switched off (commented out in Cabinet Settings) is their choice and stays.
$evExe = Join-Path (Split-Path $ManifestDir) 'AmPanel.exe'
if (Test-Path -LiteralPath $evExe) {
  $evOn = Get-Setting 'LEDBlinkyDirectory'
  $evOff = [bool](Select-String -LiteralPath (Join-Path $RetroFE 'settings.conf') -Pattern '^\s*#\s*LEDBlinkyDirectory\s*=' -Quiet -ErrorAction SilentlyContinue)
  if ($evOn) { Add-Result 'events' 'Game events to AmPanel' 'OK' 'the menu tells AmPanel when a game starts and ends' }
  elseif ($evOff) { Add-Result 'events' 'Game events to AmPanel' 'OK' 'switched off in Cabinet Settings - one press of exit does not end a game' }
  elseif ($fix) {
    try { $evOut = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Set-ButtonLights.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -Engine ArcadeMaster 2>&1 | Out-String
      Add-Result 'events' 'Game events to AmPanel' 'FIXED' 'the menu did not tell AmPanel about games - switched on, so one press of exit ends a game (from the next start of the menu)' }
    catch { Add-Result 'events' 'Game events to AmPanel' 'WARN' "could not be switched on: $($_.Exception.Message)" }
  }
  else { Add-Result 'events' 'Game events to AmPanel' 'WARN' 'the menu does not tell AmPanel about games: one press of exit will not end a game (tools\Set-ButtonLights.ps1 -Engine ArcadeMaster)' }
}
}   # events
}   # end of game events (-Fast part)

# -Fast / -Deferred: this run's lines go into health.json next to the other half's last ones (and the lines the
# on-the-fly heals wrote); the boot then starts the deferred half in the background, at low priority, once the
# frontend is up. Start-ArcadeMaster needs nothing else.
# the last-known-good copy of the configs (-Snapshot): returns the folder it made
$saveLkg = {
  $dir = Join-Path $lkgRoot (Get-Date -f 'yyyyMMdd-HHmmss'); New-Item -ItemType Directory -Force $dir | Out-Null
  foreach ($f in $lkgFiles) { $s = Join-Path $RetroFE $f; if (Test-Path $s) { $d = Join-Path $dir $f; New-Item -ItemType Directory -Force (Split-Path $d) | Out-Null; Copy-Item $s $d } }
  New-Item -ItemType Directory -Force (Join-Path $dir 'launchers.windows') | Out-Null; Copy-Item (Join-Path $RetroFE 'launchers.windows\*.conf') (Join-Path $dir 'launchers.windows') -ErrorAction SilentlyContinue
  # runtime: core files only (the full runtime is 400+ MB); kept once, refreshed when retrofe.exe changes
  if ($rt -and $need) {
    $rtDst = Join-Path $lkgRoot 'runtime'; New-Item -ItemType Directory -Force $rtDst | Out-Null
    foreach ($n in $need) { $s = Join-Path $rt $n; $d = Join-Path $rtDst $n; if ((Test-Path $s) -and (-not (Test-Path $d) -or (Get-Item $s).LastWriteTime -gt (Get-Item $d).LastWriteTime)) { Copy-Item $s $d -Force } }
  }
  Get-ChildItem $lkgRoot -Directory | Where-Object { $_.Name -ne 'runtime' } | Sort-Object Name -Descending | Select-Object -Skip 3 | ForEach-Object { Remove-AmTree $_.FullName }
  $dir
}
if ($Fast -or $Deferred) {
  New-Item -ItemType Directory -Force $ManifestDir | Out-Null
  # -Fast -Snapshot (the boot's "stable for 3 minutes" call): the copy of what the menu runs on, without the slow checks
  if ($Snapshot -and $Fast -and (Test-Path $sc)) { $lk = & $saveLkg; Write-Host "last-known-good saved: $lk" }
  Merge-AmHealthResults -ManifestDir $ManifestDir -Results $results -Part $(if ($Fast) { 'fast' } else { 'deferred' })
  $warn = @($results | Where-Object { $_.state -eq 'WARN' }).Count; $fixed = @($results | Where-Object { $_.state -eq 'FIXED' }).Count
  Emit @{ type = 'tiles'; tiles = @(@{ label = 'OK'; value = "$(@($results | Where-Object { $_.state -eq 'OK' }).Count)"; icon = 'rebuild' }, @{ label = 'FIXED'; value = "$fixed"; icon = 'repair' }, @{ label = 'NEEDS A LOOK'; value = "$warn"; icon = 'detect' }) }
  $bg = ''
  if ($Fast -and -not $Snapshot -and -not $env:AM_HEALTH_NO_DEFERRED) {
    try {
      $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', "`"$PSCommandPath`"", '-RetroFE', "`"$RetroFE`"", '-ManifestDir', "`"$ManifestDir`"", '-Deferred', '-WaitFrontend', '180') + @(if ($NoFix) { '-NoFix' })
      $dp = Start-Process powershell -ArgumentList $a -WindowStyle Hidden -PassThru
      try { $dp.PriorityClass = 'BelowNormal' } catch { }
      $bg = "; the other $(@($checks.Keys | Where-Object { $fastIds -notcontains $_ }).Count) checks run in the background once the frontend is up (process $($dp.Id))"
    } catch { $bg = "; the background checks did not start: $($_.Exception.Message)" }
  }
  if ($Fast -and -not $Snapshot) { if ($fastSkipped.Count) { Set-Content -LiteralPath $fastLeftFile $fastSkipped.ToArray() -Encoding ascii; $bg += "; over the boot's time budget, left to the background: $($fastSkipped -join ', ')" } else { Remove-Item -LiteralPath $fastLeftFile -ErrorAction SilentlyContinue } }
  if ($Deferred) { Remove-Item -LiteralPath $fastLeftFile -ErrorAction SilentlyContinue; Remove-Item (Join-Path $ManifestDir 'health-deferred.lock') -ErrorAction SilentlyContinue }
  Write-Host ("health ({0}): {1} ok, {2} fixed, {3} warning(s) in {4:N1} s{5}{6}" -f $(if ($Fast) { 'fast' } else { 'deferred' }), @($results | Where-Object { $_.state -eq 'OK' }).Count, $fixed, $warn, $healthClock.Elapsed.TotalSeconds, $(if ($stepTimes.Count) { " (slow: $($stepTimes -join ', '))" }), $bg)
  exit 0
}

# a full check: lines the on-the-fly heals wrote that no check here makes (the after-game heal ...) are kept
$oldH = Read-AmHealthFile $ManifestDir
$mine = @($results | ForEach-Object { $_.id }) + @($checks.Keys)
# not @($oldH.checks): a List of ordered tables inside @() throws "Argument types do not match" in PowerShell 5.1
# (RACE1 2026-12-05: on every full check; the self-test's cabinet check failed on it)
if ($oldH.checks) { foreach ($c in $oldH.checks) { if ($mine -notcontains $c.id) { $results.Add($c) } } }
# summary + last-known-good snapshot
$warn = @($results | Where-Object { $_.state -eq 'WARN' }).Count; $fixed = @($results | Where-Object { $_.state -eq 'FIXED' }).Count
$summary = [ordered]@{ at = (Get-Date).ToString('s'); ok = @($results | Where-Object { $_.state -eq 'OK' }).Count; fixed = $fixed; warn = $warn; checks = $results; lkg = $null }
if ($Snapshot -and (Test-Path $sc)) { $summary.lkg = & $saveLkg }
New-Item -ItemType Directory -Force $ManifestDir | Out-Null
$summary | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $ManifestDir 'health.json') -Encoding UTF8
Emit @{ type = 'tiles'; tiles = @(@{ label = 'OK'; value = "$($summary.ok)"; icon = 'rebuild' }, @{ label = 'FIXED'; value = "$fixed"; icon = 'repair' }, @{ label = 'NEEDS A LOOK'; value = "$warn"; icon = 'detect' }) }
Write-Host ("health: {0} ok, {1} fixed, {2} warning(s){3}" -f $summary.ok, $fixed, $warn, $(if ($summary.lkg) { "; last-known-good saved" } else { '' }))
exit 0
