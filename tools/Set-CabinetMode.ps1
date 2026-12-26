<#
.SYNOPSIS
  Boot-time cabinet mode: the configured type follows the hardware that is plugged in.
    settings.conf  cabinetType = racing           what this cabinet normally is (auto = from the hardware)
                   cabinetFollowHardware = yes    (default) racing stays racing while a wheel is connected;
                                                  wheel gone + flight stick connected -> flight cab, etc.
                   cabinetTheme.racing = ArcadeMaster     optional theme (layout) per mode
                   cabinetTheme.flight = CO-DRIVE
  Applies the effective mode: switches the layout when the mode has its own theme, moves the mode's collection
  (Racing / Flight / Lightgun / Arcade) to the top of the main menu so the cabinet opens on it, and records
  the decision in <ManifestDir>\cabinet-mode.json. The boot intro (New-CabinetIntro) shows the effective type.
#>
param(
  [string]$RetroFE = 'D:\ArcadeMaster\frontend\DRIVE-coinops',
  [string]$ManifestDir = 'D:\ArcadeMaster\manifest'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\CabinetTypes.ps1')
$sc = Join-Path $RetroFE 'settings.conf'
function Get-Setting([string]$key) { $m = Select-String -Path $sc -Pattern "^\s*$([regex]::Escape($key))\s*=\s*(.*)$" -ErrorAction SilentlyContinue | Select-Object -Last 1; if ($m) { $m.Matches[0].Groups[1].Value.Trim() } }
function Set-Setting([string]$key, [string]$value) {
  $lines = [Collections.Generic.List[string]](Get-Content $sc); $done = $false
  for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match "^\s*$([regex]::Escape($key))\s*=") { $lines[$i] = "$key = $value"; $done = $true } }
  if (-not $done) { $lines.Add("$key = $value") }; Set-Content $sc $lines -Encoding ascii
}
$cab = $null; $cf = Join-Path $ManifestDir 'cabinet.json'; if (Test-Path $cf) { $cab = Get-Content $cf -Raw | ConvertFrom-Json }
$follow = "$(Get-Setting 'cabinetFollowHardware')" -notmatch '^(no|false|0)$'   # "$()": a missing line must read as yes, not an empty array
$eff = Get-AmEffectiveCabinetType (Get-Setting 'cabinetType') $cab $follow
# a wheel or flight stick this cabinet had before keeps its menu while it is not answering (lib\CabinetTypes.ps1)
$eff = Get-AmRememberedCabinetType $eff $cab $ManifestDir -Save
$primary = ($eff.id -split '\+')[0]
$actions = @()

# theme for this mode
$theme = Get-Setting "cabinetTheme.$primary"; if (-not $theme) { $theme = Get-Setting "cabinetTheme.$($eff.id)" }
if ($theme) {
  if (Test-Path (Join-Path $RetroFE "layouts\$theme\layout.xml")) { if ((Get-Setting 'layout') -ne $theme) { Set-Setting 'layout' $theme; $actions += "theme -> $theme" } }
  else { $actions += "WARNING: cabinetTheme.$primary = $theme is not installed - theme unchanged" }
}

# only the modes whose controls are plugged in appear in the main menu (cabinetShowAllModes = yes shows all).
# The full list is kept in <ManifestDir>\main-menu-full.txt so hidden entries come back when their controller does.
$mt0 = Join-Path $RetroFE 'collections\Main\menu.txt'; $fullFile = Join-Path $ManifestDir 'main-menu-full.txt'
if (Test-Path $mt0) {
  $cur = @(Get-Content $mt0 | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
  $saved = @(); if (Test-Path $fullFile) { $saved = @(Get-Content $fullFile | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() }) }
  $full = @($saved | Where-Object { Test-Path (Join-Path $RetroFE "collections\$_") }); foreach ($c in $cur) { if ($full -notcontains $c) { $full += $c } }
  # retired entries: SETTINGS was the old DRIVE controller switcher - picking G29 / G920 / Xbox there copied old
  # emulator configs over the WheelMap ones (gas on the clutch again). Tools replaces it. Its files are kept.
  $full = @($full | Where-Object { $_ -notin 'SETTINGS' })
  # the maker menus (Nintendo, Sega ...: Import-RetroBatSystems.py, marked am-retrobat.txt) replace the build's own system
  # lists on the main menu; an old CONSOLES kept in the saved list came back at every start (2P stand-up, 2026-11-28)
  $makers = @(Get-ChildItem (Join-Path $RetroFE 'collections') -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path (Join-Path $_.FullName 'am-retrobat.txt') })
  if ($makers) { $full = @($full | Where-Object { $_ -notin 'CONSOLES', 'HANDHELDS', 'COMPUTERS' }) }
  # the genre and device menus (New-RetroFECollections, 2026-11-29) go with the game menus, not after the system makers
  # where new entries land: they go just before the first system menu (Nintendo, Sega ..., Classic Systems)
  $gameMenus = @(@('Trackball', 'Genres') | Where-Object { $full -contains $_ })
  if ($gameMenus) {
    $sysNames = @($makers | ForEach-Object { $_.Name }) + @('Classic Systems', 'Arcade Boards', 'Other Systems')
    $rest = @($full | Where-Object { $gameMenus -notcontains $_ })
    $at = -1; for ($i = 0; $i -lt $rest.Count; $i++) { if ($sysNames -contains $rest[$i]) { $at = $i; break } }
    if ($at -ge 0) { $full = @(if ($at -gt 0) { $rest[0..($at - 1)] }) + $gameMenus + @($rest[$at..($rest.Count - 1)]) }
  }
  if ($full -contains 'Tools') { $full = @($full | Where-Object { $_ -ne 'Tools' }) + @('Tools') }   # Tools stays last
  Set-Content $fullFile $full -Encoding ascii
  $showAll = (Get-Setting 'cabinetShowAllModes') -match '^(yes|true|1)$'
  $modeCols = Get-AmAllModeCollections; $want = Get-AmModeCollectionsFor $eff.id
  # device menus (Rollerball, Spinner, Twin Stick, Flight Stick, Wheel, Light Gun): only with their device
  $noDevice = @(if (-not $showAll) { Get-AmHiddenDeviceMenus $(if ($cab) { $cab.capabilities } else { $null }) })
  # ... and a system whose emulator is missing stays hidden (lib\AmSystems.ps1, manifest\hidden-systems.json)
  $noEmu = @(); $hsf = Join-Path $ManifestDir 'hidden-systems.json'
  if (Test-Path $hsf) { try { $noEmu = @((Get-Content $hsf -Raw | ConvertFrom-Json).hidden | Where-Object { $_.menu -eq 'Main' } | ForEach-Object { $_.collection }) } catch { } }
  $visible = @($full | Where-Object { ($showAll -or $modeCols -notcontains $_ -or $want -contains $_) -and $noDevice -notcontains $_ -and $noEmu -notcontains $_ })
  # the entry the cabinet opens on goes first here too (see below): written in one go, the menu is not rewritten (and
  # reloaded in a running frontend) at every start
  $opensOn = Get-AmTypeCollection $eff.id
  if ($opensOn -and $visible -contains $opensOn) { $visible = @($opensOn) + @($visible | Where-Object { $_ -ne $opensOn }) }
  if (($visible -join '|') -ne ($cur -join '|')) {
    Set-Content $mt0 $visible -Encoding ascii
    $hidden = @($full | Where-Object { $visible -notcontains $_ })
    $actions += "main menu: $($visible -join ', ')$(if ($hidden) { "  (hidden until their controls are plugged in: $($hidden -join ', '))" })"
  }
  # the same for a device menu inside another menu (a maker menu, a "Controllers" menu): each such menu.txt keeps its
  # full list in <ManifestDir>\menu-full\<collection>.txt. Only the main menu's own entries are looked at (a dozen
  # files, not every collection on a busy disk).
  $allDev = @((Get-AmDeviceMenus).Values | ForEach-Object { $_ })
  $fullDir = Join-Path $ManifestDir 'menu-full'
  foreach ($sub in @($full | Where-Object { $_ -ne 'Main' -and (Test-Path -LiteralPath (Join-Path $RetroFE "collections\$_\menu.txt")) } | ForEach-Object { Get-Item -LiteralPath (Join-Path $RetroFE "collections\$_") })) {
    $smt = Join-Path $sub.FullName 'menu.txt'; $sFull = Join-Path $fullDir "$($sub.Name).txt"
    $sCur = @(Get-Content -LiteralPath $smt | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
    $sSaved = @(if (Test-Path -LiteralPath $sFull) { Get-Content -LiteralPath $sFull | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() } })
    if (-not @(@($sCur) + @($sSaved) | Where-Object { $allDev -contains $_ }).Count) { continue }   # no device menu in it: not ours to touch
    $sAll = @($sSaved | Where-Object { Test-Path -LiteralPath (Join-Path $RetroFE "collections\$_") }); foreach ($c in $sCur) { if ($sAll -notcontains $c) { $sAll += $c } }
    New-Item -ItemType Directory -Force $fullDir | Out-Null; Set-Content -LiteralPath $sFull $sAll -Encoding ascii
    $sVis = @($sAll | Where-Object { $noDevice -notcontains $_ })
    if (($sVis -join '|') -ne ($sCur -join '|')) { Set-Content -LiteralPath $smt $sVis -Encoding ascii; $actions += "main menu > $($sub.Name): $($sVis -join ', ')" }
  }
}

# open on the mode's collection: move it to the top of the main menu
$col = Get-AmTypeCollection $eff.id
$mt = Join-Path $RetroFE 'collections\Main\menu.txt'
if ($col -and (Test-Path $mt) -and (Test-Path (Join-Path $RetroFE "collections\$col"))) {
  $menu = @(Get-Content $mt | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
  if ($menu -contains $col -and $menu[0] -ne $col) { Set-Content $mt (@($col) + @($menu | Where-Object { $_ -ne $col })) -Encoding ascii; $actions += "main menu opens on $col" }
}

# a running frontend shows the new menus at once (fork 'reloadmenu' link command: reads the menu collection again,
# keeps the selected entry, waits until the player is back on the main menu). One datagram is enough; an older
# frontend ignores it and shows them at its next start.
# Only this folder's own frontend is told: a test install beside a live cabinet must not reach the live menu.
$feRoot = [IO.Path]::GetFullPath($RetroFE).TrimEnd([char]92) + [char]92; $ownFrontend = $false
foreach ($pr in @(Get-Process -Name retrofe -ErrorAction SilentlyContinue)) { try { if ($pr.Path -and $pr.Path.StartsWith($feRoot, [StringComparison]::OrdinalIgnoreCase)) { $ownFrontend = $true } } catch { } }
if (@($actions | Where-Object { $_ -like 'main menu*' }).Count -and $ownFrontend) {
  try { $udp = New-Object Net.Sockets.UdpClient; $b = [Text.Encoding]::UTF8.GetBytes('reloadmenu'); [void]$udp.Send($b, $b.Length, '127.0.0.1', 47802); $udp.Close(); $actions += 'menu reloaded in the running frontend' } catch { }
}

# the frontend's settings for this kind of cabinet (docs/21 phase 3): catalog\frontend-settings\common.conf, then one
# file per part of the type (racing+flight -> racing.conf, flight.conf), written to <RetroFE>\settings8.conf. RetroFE
# reads settings1-15.conf on top of settings.conf. A key the cabinet's own settings files set is left out, so a choice
# made on the cabinet (Cabinet Settings, a test) always wins over the type's default. cabinetTypeEffective tells the
# frontend and its layouts what this cabinet is today.
$profDir = Join-Path (Split-Path $PSScriptRoot) 'catalog\frontend-settings'
if (Test-Path $profDir) {
  $p8 = Join-Path $RetroFE 'settings8.conf'; $mark = '# made at every start by tools\Set-CabinetMode.ps1'
  $ours = -not (Test-Path $p8) -or ([IO.File]::ReadAllText($p8)).StartsWith($mark)
  # the cabinet's own keys: settings.conf and any other numbered settings file (CoinOPS builds ship settings5.conf ...)
  $own = @{}
  $ownVal = @{}
  foreach ($f in @(Get-ChildItem $RetroFE -File -Filter 'settings*.conf' | Where-Object { $_.Name -match '^settings\d*\.conf$' -and $_.Name -ne 'settings8.conf' })) {
    foreach ($l in (Get-Content $f.FullName -ErrorAction SilentlyContinue)) { if ($l -match '^\s*([^#=\s][^=]*?)\s*=\s*(.*)$') { $own[$Matches[1].Trim().ToLower()] = $true; $ownVal[$Matches[1].Trim().ToLower()] = $Matches[2].Trim() } }
  }
  # lists of names are ADDED to, not replaced: a CoinOPS build's own "attractModeSkipPlaylist = zSettings" kept the
  # shared skip list (favorites, lastplayed ...) out, so attract mode on the pedestal went into Last Played while the
  # 2P stand-up skipped it (James 2026-11-29: "I need both systems to replicate all changes")
  $listKeys = @('attractModeSkipPlaylist', 'attractModeSkipCollection')
  $prof = [ordered]@{}; $from = @()
  foreach ($part in @('common') + @($eff.id -split '\+')) {
    $f = Join-Path $profDir "$part.conf"; if (-not (Test-Path $f)) { continue }; $from += "$part.conf"
    foreach ($l in (Get-Content $f)) { if ($l -match '^\s*([^#=\s][^=]*?)\s*=\s*(.*)$') { $prof[$Matches[1].Trim()] = $Matches[2].Trim() } }
  }
  $prof['cabinetTypeEffective'] = $eff.id
  $out = @("$mark from catalog\frontend-settings ($($from -join ', ')) for a $($eff.id) cabinet.",
    '# Do not edit here: change the catalog file (every cabinet of the type), or set the key in settings.conf (this cabinet only).')
  $skipped = @()
  # keys common.conf names in amSharedKeys are the same on every cabinet: they win over the cabinet's own value
  $shared = @(if ($prof.Contains('amSharedKeys')) { $prof['amSharedKeys'] -split '\s*,\s*' | Where-Object { $_ } })
  foreach ($k in $prof.Keys) {
    if ($k -eq 'amSharedKeys') { continue }
    if ($shared -contains $k) { $out += "$k = $($prof[$k])"; continue }
    if ($listKeys -contains $k -and $own.ContainsKey($k.ToLower())) {
      $both = @(@($prof[$k] -split '\s*,\s*') + @($ownVal[$k.ToLower()] -split '\s*,\s*') | Where-Object { $_ } | Select-Object -Unique)
      $out += "$k = $($both -join ',')"; continue
    }
    if ($own.ContainsKey($k.ToLower()) -and $k -ne 'cabinetTypeEffective') { $skipped += $k; continue }; $out += "$k = $($prof[$k])"
  }
  $old = if (Test-Path $p8) { [IO.File]::ReadAllText($p8) } else { '' }
  $new = ($out -join "`r`n") + "`r`n"
  if (-not $ours) { $actions += "WARNING: $p8 is not ours (a CoinOPS file?) - left alone, no type settings applied" }
  elseif ($new -ne $old) { [IO.File]::WriteAllText($p8, $new, (New-Object Text.UTF8Encoding $false)); $actions += "frontend settings for $($eff.id): settings8.conf from $($from -join ', ')$(if ($skipped) { " (this cabinet's own: $($skipped -join ', '))" })" }
}

# The notice on the menu: <layout>\images\am_notice.png, drawn here at every start (an empty picture when all is well).
# It says which control to look at, and whether Windows sees it but could not start it or does not see it at all.
$check = @($eff.check)
try {
  $noticeLines = @()
  if ($check) {
    $failed = @(); try { $failed = @(Get-PnpDevice -PresentOnly -ErrorAction Stop | Where-Object { $_.Status -eq 'Error' -and "$($_.FriendlyName)" -match '(?i)wheel|racing|driving|G2\d|G9\d\d|flight|hotas|stick|thrustmaster|logitech' }) } catch { }
    foreach ($c in $check) {
      $rx = if ($c -eq 'wheel') { '(?i)wheel|racing|driving|G2\d|G9\d\d' } else { '(?i)flight|hotas|stick' }
      $bad = @($failed | Where-Object { "$($_.FriendlyName)" -match $rx }) | Select-Object -First 1
      $noticeLines += if ($bad) { "CHECK THE $($c.ToUpper()): WINDOWS COULD NOT START IT - UNPLUG IT AND PLUG IT BACK IN" } else { "CHECK THE $($c.ToUpper()): IT IS NOT ANSWERING - IS IT PLUGGED IN AND SWITCHED ON?" }
    }
  }
  $layoutName = Get-Setting 'layout'; if (-not $layoutName) { $layoutName = 'ArcadeMaster' }
  $imgDir = Join-Path $RetroFE "layouts\$layoutName\images"
  if (Test-Path -LiteralPath $imgDir) {
    $nf = Join-Path $imgDir 'am_notice.png'; $nkey = Join-Path $ManifestDir 'controls-notice.txt'
    $want = $noticeLines -join '|'; $last = if (Test-Path -LiteralPath $nkey) { "$(Get-Content -LiteralPath $nkey -Raw)".Trim() } else { $null }
    if ($want -ne $last -or -not (Test-Path -LiteralPath $nf)) {
      Add-Type -AssemblyName System.Drawing
      $w = 1500; $h = 100; $rows = [Math]::Max(1, $noticeLines.Count); $rowH = 84 / $rows
      $bmp = New-Object Drawing.Bitmap($w, $h, [Drawing.Imaging.PixelFormat]::Format32bppArgb); $g = [Drawing.Graphics]::FromImage($bmp)
      try {
        $g.Clear([Drawing.Color]::Transparent)
        if ($noticeLines) {
          $g.SmoothingMode = 'AntiAlias'; $g.TextRenderingHint = 'AntiAliasGridFit'
          $back = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(235, 30, 18, 0)); $edge = New-Object Drawing.Pen([Drawing.Color]::FromArgb(255, 255, 196, 0), 5)
          $g.FillRectangle($back, 3, 3, $w - 6, $h - 6); $g.DrawRectangle($edge, 3, 3, $w - 6, $h - 6)
          $font = New-Object Drawing.Font('Segoe UI', $(if ($rows -gt 1) { 22 } else { 26 }), [Drawing.FontStyle]::Bold, [Drawing.GraphicsUnit]::Pixel); $ink = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(255, 255, 226, 89))
          $fmt = New-Object Drawing.StringFormat; $fmt.Alignment = 'Center'; $fmt.LineAlignment = 'Center'
          for ($i = 0; $i -lt $noticeLines.Count; $i++) { $g.DrawString($noticeLines[$i], $font, $ink, (New-Object Drawing.RectangleF(10, (8 + $rowH * $i), ($w - 20), $rowH)), $fmt) }
          foreach ($o in $back, $edge, $font, $ink, $fmt) { $o.Dispose() }
        }
        $bmp.Save($nf, [Drawing.Imaging.ImageFormat]::Png)
      } finally { $g.Dispose(); $bmp.Dispose() }
      Set-Content -LiteralPath $nkey $want -Encoding ascii
      $actions += $(if ($noticeLines) { "notice on the menu: $($noticeLines -join ' / ')" } elseif ($null -ne $last) { 'notice on the menu: taken away (the controls answer again)' })
      # the page is drawn again so the notice shows (or goes) in a running menu too
      if ($ownFrontend) { try { $udp = New-Object Net.Sockets.UdpClient; $b = [Text.Encoding]::UTF8.GetBytes('reload'); [void]$udp.Send($b, $b.Length, '127.0.0.1', 47802); $udp.Close() } catch { } }
    }
  }
} catch { $actions += "notice on the menu not drawn: $($_.Exception.Message)" }

# the CAMERA ON sign (Tools > Cabinet Settings > PLAYER CAMERA, and only while a camera is plugged in)
try {
  $o = & (Join-Path $PSScriptRoot 'Set-CameraSign.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -NoReload:(-not $ownFrontend) 6>&1 | Out-String
  $o = (($o.Trim() -split "`r?`n") | Select-Object -Last 1); if ($o -notmatch 'unchanged') { $actions += $o }
} catch { $actions += "camera sign not drawn: $($_.Exception.Message)" }

$state = [ordered]@{ at = (Get-Date).ToString('s'); configured = $eff.configured; effective = $eff.id; switched = $eff.switched; reason = $eff.reason; followHardware = $follow; theme = (Get-Setting 'layout'); check = $check; actions = $actions }
$state | ConvertTo-Json | Set-Content (Join-Path $ManifestDir 'cabinet-mode.json') -Encoding UTF8
Write-Host ("cabinet mode: {0}{1} - {2}" -f $eff.id, $(if ($eff.switched) { " (configured: $($eff.configured))" } else { '' }), $eff.reason)
$actions | ForEach-Object { Write-Host "  $_" }
