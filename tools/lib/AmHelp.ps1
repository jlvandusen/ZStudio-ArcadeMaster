<#
  ArcadeMaster Help pages - read docs\wiki\Help-<Topic>.md and pick the ones this cabinet can use.
  Dot-source it. Used by Show-HelpScreen.ps1 (the Help page in the Tools menu), New-ToolsArt.ps1 (its menu card) and
  Test-ArcadeMaster.ps1 (the parser check).

  A Help page is a Markdown file in exactly this shape (anything else in the file is skipped, never an error):
    # <Title>                                  first line
    <!-- needs: <capability> -->               second line: any | lightgun | touch | wii | leap | wheel | trackball | spinner
    ## <heading>                               2 to 6 sections ...
    - <bullet>                                 ... each with up to 5 bullets
  A page with no needs line counts as 'any'. More than 6 sections or 5 bullets: the extra ones are left out.
#>

# the order topics are shown in; any other Help-*.md comes after these, by name
# the Controls-<family> pages are made by tools/New-ControlsHelp.py from tools/system_buttons.py (AmPanel's game menu opens
# the one of the highlighted game's system)
$script:AmHelpOrder = @('Getting-Around', 'Playing-a-Game', 'Controls-Card', 'Controls-Nintendo', 'Controls-Nintendo-Classic',
  'Controls-PlayStation', 'Controls-Xbox', 'Controls-Sega', 'Controls-Arcade-Boards', 'Controls-Other-Systems', 'Favourites-and-Search', 'Racing', 'Light-Guns',
  'Touch-Screen', 'Wii-Remotes', 'Leap-Motion', 'Getting-Unstuck')
$script:AmHelpIcons = @{ 'Getting-Around' = 'joystick'; 'Playing-a-Game' = 'gamepad'; 'Controls-Card' = 'buttons'; 'Controls-Nintendo' = 'gamepad'; 'Controls-Nintendo-Classic' = 'gamepad'
  'Controls-PlayStation' = 'gamepad'; 'Controls-Xbox' = 'gamepad'; 'Controls-Sega' = 'gamepad'; 'Controls-Arcade-Boards' = 'joystick'
  'Controls-Other-Systems' = 'gamepad'; 'Favourites-and-Search' = 'list'
  'Racing' = 'wheel'; 'Light-Guns' = 'gun'; 'Touch-Screen' = 'touch'; 'Wii-Remotes' = 'wiimote'; 'Leap-Motion' = 'hand'; 'Getting-Unstuck' = 'repair' }
$script:AmHelpNeedIcons = @{ lightgun = 'gun'; touch = 'touch'; wii = 'wiimote'; leap = 'hand'; wheel = 'wheel'; trackball = 'trackball'; spinner = 'trackball' }
$script:AmHelpNeeds = @('any', 'lightgun', 'touch', 'wii', 'leap', 'wheel', 'trackball', 'spinner')

# Markdown inline marks off: **bold**, *em*, `code`, [text](link), <tags>, backslash escapes
function ConvertTo-AmHelpText([string]$s) {
  $s = $s -replace '!?\[([^\]]*)\]\([^)]*\)', '$1'
  $s = $s -replace '<[^>]+>', ''
  $s = $s -replace '(\*\*|__)(.+?)\1', '$2'
  $s = $s -replace '(?<![\w*])[*_](\S(?:.*?\S)?)[*_](?![\w*])', '$1'
  $s = $s -replace '`([^`]*)`', '$1'
  $s = $s -replace '\\([\\`*_{}\[\]()#+\-.!>])', '$1'
  return ($s -replace '\s+', ' ').Trim()
}

# -> @{ id; file; title; needs; icon; sections = @( @{ heading; bullets = @(...) } ) }, or $null when the file cannot be read
function Read-AmHelpPage([string]$Path) {
  try {
    $lines = [IO.File]::ReadAllLines($Path, [Text.Encoding]::UTF8)
    $id = [IO.Path]::GetFileNameWithoutExtension($Path) -replace '^Help-', ''
    $page = @{ id = $id; file = $Path; title = ($id -replace '-', ' '); needs = 'any'; sections = New-Object Collections.ArrayList }
    $sec = $null; $seenTitle = $false; $inComment = $false; $inFence = $false
    foreach ($raw in $lines) {
      $l = "$raw".Trim([char]0xFEFF, ' ', "`t")
      if ($l -match '^(```|~~~)') { $inFence = -not $inFence; continue }
      if ($inFence) { continue }
      if ($l -match '^<!--\s*needs\s*:\s*([A-Za-z-]+)\s*-->$') { $page.needs = $Matches[1].ToLowerInvariant(); continue }
      # other HTML comments, also over several lines
      if ($inComment) { if ($l -match '-->') { $inComment = $false }; continue }
      if ($l -match '^<!--') { if ($l -notmatch '-->') { $inComment = $true }; continue }
      if (-not $seenTitle -and $l -match '^#\s+(.+)$') { $t = ConvertTo-AmHelpText $Matches[1]; if ($t) { $page.title = $t }; $seenTitle = $true; continue }
      if ($l -match '^##\s+(.+)$') {
        $sec = $null
        if ($page.sections.Count -ge 6) { continue }
        $h = ConvertTo-AmHelpText $Matches[1]; if (-not $h) { continue }
        $sec = @{ heading = $h; bullets = New-Object Collections.ArrayList }; [void]$page.sections.Add($sec); continue
      }
      if ($l -match '^#') { $sec = $null; continue }          # a deeper heading ends the section's bullets
      if ($sec -and $l -match '^-\s+(.+)$' -and "$raw" -notmatch '^\s{2,}-') {
        if ($sec.bullets.Count -ge 5) { continue }
        $b = ConvertTo-AmHelpText $Matches[1]; if ($b) { [void]$sec.bullets.Add($b) }
      }
    }
    $page.icon = if ($script:AmHelpIcons.ContainsKey($id)) { $script:AmHelpIcons[$id] } elseif ($script:AmHelpNeedIcons.ContainsKey($page.needs)) { $script:AmHelpNeedIcons[$page.needs] } else { 'help' }
    $page.sections = @($page.sections | ForEach-Object { @{ heading = $_.heading; bullets = @($_.bullets) } })
    return $page
  } catch { return $null }
}

# every readable Help-*.md in the folder, in topic order (pages with no sections are left out)
function Get-AmHelpPages([string]$Dir) {
  if (-not $Dir -or -not (Test-Path -LiteralPath $Dir)) { return @() }
  $pages = @(Get-ChildItem -LiteralPath $Dir -Filter 'Help-*.md' -File -ErrorAction SilentlyContinue | ForEach-Object { Read-AmHelpPage $_.FullName } | Where-Object { $_ -and @($_.sections).Count })
  $rank = { param($p) $i = [array]::IndexOf($script:AmHelpOrder, $p.id); if ($i -lt 0) { 1000 } else { $i } }
  return @($pages | Sort-Object @{ Expression = { & $rank $_ } }, @{ Expression = { $_.id } })
}

# what this cabinet has, by Help capability: a hashtable name -> bool, or $null when it cannot be told (show everything).
# Same source as the Tools menu: manifest\cabinet.json from Get-CabinetDevices.ps1. The Leap Motion has no field there;
# like AmPanel, it counts when its Windows service (LeapService) is installed.
function Get-AmHelpCapabilities([string]$ManifestDir) {
  $f = if ($ManifestDir) { Join-Path $ManifestDir 'cabinet.json' }
  if (-not $f -or -not (Test-Path -LiteralPath $f)) { return $null }
  try { $k = (Get-Content -LiteralPath $f -Raw | ConvertFrom-Json).capabilities } catch { return $null }
  if (-not $k) { return $null }
  $leap = [bool]$k.leap
  if (-not $leap) { try { $leap = Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Services\LeapService' } catch { } }
  $wii = $false; if ($k.wii) { $wii = ([int]$k.wii.wiimotes -gt 0) -or [bool]$k.wii.dolphinBar }
  return @{
    any = $true
    lightgun = [int]$k.lightguns -gt 0
    touch = ([int]$k.touchScreens -gt 0) -or (@($k.touchControllers | Where-Object { $_ }).Count -gt 0)
    wii = $wii
    leap = $leap
    wheel = [bool]$k.wheel
    trackball = [bool]$k.trackball
    spinner = [bool]$k.trackball -or [bool]$k.spinner     # spinners are found with the trackballs (same mouse makers)
  }
}

# true when the cabinet can use the page. $Caps = $null (unknown) or a needs value nobody knows: shown.
function Test-AmHelpNeeds($Page, $Caps) {
  if (-not $Caps) { return $true }
  $n = "$($Page.needs)".ToLowerInvariant()
  if (-not $n -or $n -eq 'any' -or -not $Caps.ContainsKey($n)) { return $true }
  return [bool]$Caps[$n]
}

# the topics the Help screen lists. -Have any,wheel,... stands in for the cabinet (tests, renders); -ShowAll skips the check.
function Get-AmHelpTopics([string]$Dir, [string]$ManifestDir, [string[]]$Have, [switch]$ShowAll) {
  $caps = $null
  if ($ShowAll) { $caps = $null }
  elseif ($Have) { $caps = @{}; foreach ($n in $script:AmHelpNeeds) { $caps[$n] = $false }; $caps.any = $true; foreach ($h in ($Have -split '[,\s]+' | Where-Object { $_ })) { $caps[$h.ToLowerInvariant()] = $true } }
  else { $caps = Get-AmHelpCapabilities $ManifestDir }
  return @(Get-AmHelpPages $Dir | Where-Object { Test-AmHelpNeeds $_ $caps })
}
