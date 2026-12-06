<#
.SYNOPSIS
  The things a racing cabinet needs beyond the common install, as DESKTOP-RACE1 runs them (the reference rig,
  2026-11-28 / 2026-12-05). Each was found the hard way with James at the rigs; this puts them on a new racing cabinet
  in one go and checks them on an old one. Without -Apply it only says what it would do.

    1. Force feedback plug-ins: the set each emulator needs (Model 2, Model 3, MAME), copied from the studio's NAS
       (the folder named by "ffbPluginSource" in catalog\cabinets\racing.json, checked against its manifest). Not shipped in a release: the plug-in is
       somebody else's program. The files a cabinet already has are kept in a folder beside them. Never while that
       emulator is running.
    2. TeknoParrot does not update itself: an update inside the program rewrote 19 game profiles on RACE1 and made the
       two rigs differ. Updates come through tools\Update-TeknoParrot.ps1.
    3. The menu tells AmPanel when a game starts, so one press of exit ends it (settings.conf LEDBlinkyDirectory =
       ampanel-shim). Repair-ArcadeHealth also does this at every start; here it is done before the first one.
    4. The game list view the racing rigs use (cockpit), unless the cabinet already has one chosen.
    5. How hard each game pushes the wheel is compared with the repo's list (catalog\wheel-forces.json) and reported.
       Never changed here: tools\Set-WheelForces.ps1 -Apply or -Capture is a person's choice.
  Told, not done (they are already automatic or cannot be scripted):
    - wheel rotation per game: catalog\wheel-rotation.json, sent to the wheel at each game start (Set-WheelRange.ps1);
    - the Model 2 / Model 3 link towards the twin rig: catalog\cabinet-link.json, set at every start;
    - Mario Kart Arcade GP DX's cabinet number for linked play: set once in the game's test menu, a different number
      on each rig (catalog\cabinets\racing.json "perMachine").
.EXAMPLE
  tools\Set-RacingRig.ps1 -RetroFE D:\ArcadeMaster\frontend\ArcadeMaster -ManifestDir D:\ArcadeMaster\manifest
  tools\Set-RacingRig.ps1 -RetroFE <frontend> -ManifestDir <manifest> -Apply
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [string]$ManifestDir,
  [string]$PluginSource,          # default: "ffbPluginSource" in catalog\cabinets\racing.json (the studio's NAS)
  [string]$View = 'cockpit',
  [switch]$Apply,
  [switch]$DryRun                 # the installer's -Check passes this: the same as leaving -Apply out
)
$ErrorActionPreference = 'Stop'
if ($DryRun) { $Apply = $false }
if (-not $ManifestDir) { $ManifestDir = Join-Path (Split-Path (Split-Path $RetroFE)) 'manifest' }
$u8 = New-Object Text.UTF8Encoding($false)
$did = 0; $would = 0; $stamp = Get-Date -Format 'yyyyMMdd'
function Say([string]$state, [string]$text) { Write-Host ("  {0,-7} {1}" -f $state, $text) }
function Step([string]$text, [scriptblock]$do) { if ($Apply) { & $do; $script:did++; Say 'done' $text } else { $script:would++; Say 'would' $text } }
Write-Host ("racing rig on {0}: {1}" -f $env:COMPUTERNAME, $(if ($Apply) { 'applying' } else { 'check only (-Apply to change)' }))
$emu = Join-Path $RetroFE 'emulators'   # an older cabinet keeps them under the frontend, a new install under the root
if (-not (Test-Path -LiteralPath $emu)) { $emu = Join-Path (Split-Path $ManifestDir) 'emulators' }
$profFile = Join-Path (Split-Path $PSScriptRoot) 'catalog\cabinets\racing.json'
$prof = if (Test-Path -LiteralPath $profFile) { Get-Content -LiteralPath $profFile -Raw | ConvertFrom-Json } else { $null }
if (-not $PluginSource -and $prof) { $PluginSource = [string]$prof.ffbPluginSource }

# ---- 1. force feedback plug-ins
$running = @{ m2emulator = 'EMULATOR', 'emulator_multicpu'; Supermodel = 'Supermodel'; MAME = 'mame', 'mame64' }
$manFile = if ($PluginSource) { Join-Path $PluginSource 'manifest.json' } else { '' }
if (-not $manFile -or -not (Test-Path -LiteralPath $manFile)) { Say 'skip' "force feedback plug-ins: the studio's NAS copy is not reachable ($PluginSource) - a cabinet outside the studio installs the FFB Arcade Plugin by hand" }
else {
  $man = Get-Content -LiteralPath $manFile -Raw | ConvertFrom-Json
  foreach ($p in $man.sets.PSObject.Properties) {
    $name = $p.Name; $to = Join-Path $emu $name; $from = Join-Path $PluginSource $name
    # a new install names the folder after the version too (mame0289): take the one that starts with the name
    if (-not (Test-Path -LiteralPath $to)) { $alt = Get-ChildItem -LiteralPath $emu -Directory -Filter "$name*" -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -Last 1; if ($alt) { $to = $alt.FullName } }
    if (-not (Test-Path -LiteralPath $to)) { Say 'skip' "force feedback plug-in for ${name}: this cabinet has no $name"; continue }
    $need = @(); $badSource = $false
    foreach ($f in $p.Value.PSObject.Properties) {
      $src = Join-Path $from $f.Name
      if (-not (Test-Path -LiteralPath $src) -or (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash -ne [string]$f.Value) { $badSource = $true; continue }
      $dst = Join-Path $to $f.Name
      # the settings file is the cabinet's own once it is there (per-game strengths): only put in when missing
      if ($f.Name -ieq 'FFBPlugin.ini') { if (-not (Test-Path -LiteralPath $dst)) { $need += $f.Name }; continue }
      if (-not (Test-Path -LiteralPath $dst) -or (Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash -ne [string]$f.Value) { $need += $f.Name }
    }
    if ($badSource) { Say 'WARN' "force feedback plug-in for ${name}: the NAS copy does not match its manifest - nothing copied"; continue }
    if (-not $need) { Say 'ok' "force feedback plug-in for ${name}: the tested set is in place"; continue }
    if (Get-Process -Name $running[$name] -ErrorAction SilentlyContinue) { Say 'skip' "force feedback plug-in for ${name}: $name is running - run this again when it is closed"; continue }
    Step "force feedback plug-in for ${name}: $($need -join ', ') from the NAS (the cabinet's own files kept in _before-ffb-plugin-$stamp)" {
      $bak = Join-Path $to "_before-ffb-plugin-$stamp"
      foreach ($n in $need) { $dst = Join-Path $to $n; if (Test-Path -LiteralPath $dst) { [void][IO.Directory]::CreateDirectory($bak); if (-not (Test-Path -LiteralPath (Join-Path $bak $n))) { Copy-Item -LiteralPath $dst (Join-Path $bak $n) } }; Copy-Item -LiteralPath (Join-Path $from $n) $dst -Force }
    }
  }
}

# ---- 2. TeknoParrot does not update itself
foreach ($tp in Get-ChildItem -LiteralPath $emu -Directory -Filter 'TeknoParrot*' -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch '\.am-prev$' }) {
  $pd = Join-Path $tp.FullName 'ParrotData.xml'
  if (-not (Test-Path -LiteralPath $pd)) { Say 'skip' "$($tp.Name): no ParrotData.xml yet (it is made at TeknoParrot's first start) - run this again afterwards"; continue }
  $t = [IO.File]::ReadAllText($pd); $m = [regex]::Match($t, '<CheckForUpdates>(\w+)</CheckForUpdates>')
  if (-not $m.Success) { Say 'skip' "$($tp.Name): its settings have no update switch"; continue }
  if ($m.Groups[1].Value -eq 'false') { Say 'ok' "$($tp.Name): does not update itself"; continue }
  if (Get-Process -Name TeknoParrotUi, BudgieLoader -ErrorAction SilentlyContinue) { Say 'skip' "$($tp.Name): TeknoParrot is running - run this again when it is closed"; continue }
  Step "$($tp.Name): switch its own update check off (settings copied to ParrotData.xml.am-bak-$stamp)" {
    Copy-Item -LiteralPath $pd "$pd.am-bak-$stamp" -Force; [IO.File]::WriteAllText($pd, $t.Replace($m.Value, '<CheckForUpdates>false</CheckForUpdates>'), $u8)
  }
}

# ---- 3. the menu tells AmPanel when a game starts
$sc = Join-Path $RetroFE 'settings.conf'; $amExe = Join-Path (Split-Path $ManifestDir) 'AmPanel.exe'
if (-not (Test-Path -LiteralPath $sc)) { Say 'skip' "game events to AmPanel: no settings.conf in $RetroFE yet" }
elseif (-not (Test-Path -LiteralPath $amExe)) { Say 'skip' 'game events to AmPanel: AmPanel is not installed yet' }
elseif (Select-String -LiteralPath $sc -Pattern '^\s*LEDBlinkyDirectory\s*=\s*\S' -Quiet) { Say 'ok' 'game events to AmPanel: the menu reports game starts (one press of exit ends a game)' }
elseif (Select-String -LiteralPath $sc -Pattern '^\s*#\s*LEDBlinkyDirectory\s*=' -Quiet) { Say 'ok' 'game events to AmPanel: switched off in Cabinet Settings - left as chosen' }
else { Step 'game events to AmPanel: switch them on (Set-ButtonLights -Engine ArcadeMaster)' { & (Join-Path $PSScriptRoot 'Set-ButtonLights.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -Engine ArcadeMaster | Out-Null } }

# ---- 4. the game list view
try {
  $cur = [string](& (Join-Path $PSScriptRoot 'Set-GameListView.ps1') -RetroFE $RetroFE -Current | Select-Object -Last 1)
  # the view goes on the big lists (Racing, all games: the ones with *.sub files). A new install has none until the menus
  # are built, and then nothing would change: say so instead of counting a change that did not happen.
  $big = @(Get-ChildItem -LiteralPath (Join-Path $RetroFE 'collections') -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -notin 'Main', 'SETTINGS', 'Settings', 'Tools', 'Controller' -and @(Get-ChildItem -LiteralPath $_.FullName -Filter *.sub -File -ErrorAction SilentlyContinue).Count })
  if (-not $big) { Say 'info' "game lists: this install has no big lists (Racing, all games) yet, so the $View view has nothing to go on - run this again once they are built. A system's own list gets a view in Cabinet Settings > SYSTEM LISTS (off by default)" }
  elseif ($cur -eq $View) { Say 'ok' "game lists: $View view" }
  elseif ($cur -and $cur -ne 'default') { Say 'ok' "game lists: this cabinet chose the $cur view - left as chosen" }
  else { Step "game lists: the $View view (Cabinet Settings > MENUS > GAME LIST VIEW changes it)" { & (Join-Path $PSScriptRoot 'Set-GameListView.ps1') -RetroFE $RetroFE -View $View | Out-Null } }
} catch { Say 'skip' "game lists: no game lists yet ($($_.Exception.Message))" }

# ---- 5. how hard each game pushes the wheel: compared with the repo's list, never changed here. A rig's own tuning may
# be meant (RACE2 against RACE1), so putting the list's values in stays a person's choice: tools\Set-WheelForces.ps1.
try {
  $roots = @($emu) + @(if ($prof) { $prof.ffbGameFolders | ForEach-Object { "$_" } }) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique
  if (-not $roots) { Say 'skip' 'wheel force settings: no game folders here yet' }
  else {
    $wf = & (Join-Path $PSScriptRoot 'Set-WheelForces.ps1') -Root $roots *>&1 | Out-String
    $ws = [regex]::Match($wf, 'wheel forces: (\d+) games as the catalog says, (\d+) differ(?:[^,\r\n]*)(?:, (\d+) not in the catalog)?')
    if ($wf -match 'no FFBPlugin\.ini found') { Say 'skip' 'wheel force settings: no game with the force feedback plug-in here yet' }
    elseif (-not $ws.Success) { Say 'skip' 'wheel force settings: could not be compared' }
    elseif ([int]$ws.Groups[2].Value -gt 0) { Say 'hand' "wheel force settings: $($ws.Groups[2].Value) game(s) differ from the repo's list - run tools\Set-WheelForces.ps1 to see them, then -Apply (the list's values) or -Capture (keep this rig's)" }
    else { Say 'ok' "wheel force settings: $($ws.Groups[1].Value) game(s) as the repo's list says$(if ($ws.Groups[3].Success) { ", $($ws.Groups[3].Value) the list does not name" })" }
  }
} catch { Say 'skip' "wheel force settings: could not be compared ($($_.Exception.Message))" }

# ---- told, not done
$repo = Split-Path $PSScriptRoot
$wr = Join-Path $repo 'catalog\wheel-rotation.json'
if (Test-Path -LiteralPath $wr) { $w = Get-Content -LiteralPath $wr -Raw | ConvertFrom-Json; Say 'info' ("wheel rotation per game: menu {0} degrees; lists: {1} (sent to the wheel at each game start, G HUB's window not needed)" -f $w.menu, (($w.lists.PSObject.Properties | ForEach-Object { "$($_.Name) $($_.Value)" }) -join ', ')) }
try { $lk = Get-Content -LiteralPath (Join-Path $repo 'catalog\cabinet-link.json') -Raw | ConvertFrom-Json; $pair = @($lk.model3Pairs | Where-Object { @($_) -contains $env:COMPUTERNAME } | Select-Object -First 1); $twin = @($pair | ForEach-Object { $_ } | Where-Object { $_ -ne $env:COMPUTERNAME })[0]
  Say 'info' $(if ($twin) { "linked play: this rig's twin is $twin (Model 2 and Model 3 are pointed at it at every start)" } else { 'linked play: this PC is not in a pair in catalog\cabinet-link.json - add it there to race another rig' }) } catch { }
try { $mine = $prof.perMachine.$env:COMPUTERNAME
  if ($mine -and $mine.mkdxCabinetId) { Say 'hand' "Mario Kart Arcade GP DX: in its test menu (Plus on the wheel) > Game Settings set Cabinet ID $($mine.mkdxCabinetId), then leave through the menu's own EXIT line so it is saved" }
  else { Say 'hand' 'Mario Kart Arcade GP DX: for linked play give this rig its own Cabinet ID in the game''s test menu (each rig a different number)' } } catch { }

Write-Host ("racing rig: {0}" -f $(if ($Apply) { "$did change(s) made" } else { "$would thing(s) to set (check only)" }))
