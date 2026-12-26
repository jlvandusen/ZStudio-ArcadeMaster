<#
.SYNOPSIS
  Installs ArcadeMaster on a Windows PC from start to finish (James 2026-12-04: "a complete and robust installer that
  we can then run on RACE1 and 2 as well as 2P and all future systems that will install everything necessary, download
  and install all emulators, configure and provide staging for all games").

  Run it from an unpacked release (Get-ArcadeMaster.ps1 downloads and unpacks one, then starts this):
    powershell -ExecutionPolicy Bypass -File C:\ArcadeMaster\repo\tools\Install-ArcadeMaster.ps1

  The steps, in order. Each one is recorded in <root>\manifest\install-state.json when it finishes, so running the
  installer again skips what is done and carries on where a failure stopped it (-Redo <step> runs one again).
    preflight   Windows 10/11 64-bit, free space, internet, winget, the NAS (optional)
    runtimes    Visual C++ 2005-2022, DirectX 9, .NET 6/8/10, .NET 3.5 (catalog\runtimes.json)
    tools       Python 3.12 + Pillow and ffmpeg (Install-Prerequisites.ps1 -Runtime; -Developer: the full set)
    core        the frontend points at this folder, the cabinet type, the Tools menu, start with Windows
    folders     a folder per system for the games, the BIOS tree and the guide (New-GameStaging.ps1)
    emulators   every emulator, downloaded at its tested version (Update-Emulators.ps1)
    bios        BIOS / firmware from -BiosFrom (or the NAS kit) into <root>\bios and each emulator; then checked
    controls    what is plugged in is recognised and every emulator set up for it (Set-CabinetInput.ps1)
    setup       the game lists, launchers, panel keys, art, lights, system helpers (Invoke-FirstRun.ps1 -Apply)
    cabinet     the cabinet profile's extras (G HUB on a racing cabinet), power plan, never sleep
    check       the health check, then INSTALL-REPORT.md in the root: what is ready, what is missing, what is
                left for a person to do
  Log: <root>\manifest\install.log. -Check reports what each step would do and changes nothing.

  Cabinet profiles: catalog\cabinets\<id>.json (generic, pedestal, racing, standup-2p). Known PCs get theirs from
  catalog\cabinets\machines.json; -Cabinet picks one.
.EXAMPLE
  tools\Install-ArcadeMaster.ps1                                   # an unpacked release: its own folder is the root
  tools\Install-ArcadeMaster.ps1 -Root D:\ArcadeMaster -Cabinet racing
  tools\Install-ArcadeMaster.ps1 -Check                            # what would happen, nothing changes
  tools\Install-ArcadeMaster.ps1 -Redo emulators,bios              # run two steps again
  tools\Install-ArcadeMaster.ps1 -BiosFrom E:\my-bios              # BIOS files from your own folder
#>
param(
  [string]$Root,                         # the install folder (default: the release this script sits in)
  [string]$Cabinet,                      # a profile id from catalog\cabinets (default: machines.json, else generic)
  [string]$BiosFrom,                     # a folder of BIOS / firmware files to copy into <root>\bios
  [string]$Nas,                          # the studio's NAS: emulator cache, older emulators, BIOS kit (default: catalog\studio.json)
  [string[]]$Redo = @(),                 # steps to run again even though they are done
  [string[]]$Only = @(),                 # run only these steps
  [string[]]$Skip = @(),                 # never run these steps
  [switch]$Check,                        # report only, change nothing
  [switch]$Developer,                    # also Git, the compiler and GStreamer (a cabinet that builds RetroFE itself)
  [switch]$NoStartup,                    # do not start ArcadeMaster with Windows
  [switch]$DefenderExclusion,            # ask Windows Defender to skip <root> (faster game loads; off unless asked)
  [switch]$LegacyEmulators,              # also the older emulators the CoinOPS / Pipmick game packs use (NAS, 27 GB)
  [switch]$NoElevate,                    # do not ask for administrator rights (tests)
  [switch]$Test                          # a test install beside a live cabinet: no Startup shortcut, the system helpers,
                                         # power plan, Defender and extra programs are left alone
)
$ErrorActionPreference = 'Stop'
# "-Redo a,b" reaches a script started with -File as ONE string: split every list
$Redo = @($Redo | ForEach-Object { $_ -split ',' } | Where-Object { $_ }); $Only = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ }); $Skip = @($Skip | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
if ($Test) { $NoStartup = [switch]$true }
$tools = $PSScriptRoot
$repo = Split-Path $tools
$steps = 'preflight', 'runtimes', 'tools', 'core', 'folders', 'emulators', 'bios', 'controls', 'setup', 'cabinet', 'check'

# --- the root: a release has <root>\repo\tools\Install-ArcadeMaster.ps1 --------------------------------------------
if (-not $Root) {
  $cand = Split-Path $repo
  if (Test-Path (Join-Path $cand 'frontend\ArcadeMaster')) { $Root = $cand }
  else { throw 'Which folder? Pass -Root <folder> (for example -Root C:\ArcadeMaster), or run Get-ArcadeMaster.ps1 to download and unpack a release first.' }
}
$Root = [IO.Path]::GetFullPath($Root)
$manifest = Join-Path $Root 'manifest'
$fe = Join-Path $Root 'frontend\ArcadeMaster'
New-Item -ItemType Directory -Force $manifest | Out-Null
$log = Join-Path $manifest 'install.log'
$statePath = Join-Path $manifest 'install-state.json'

# --- administrator rights: one prompt for the whole install --------------------------------------------------------
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin -and -not $Check -and -not $NoElevate) {
  Write-Host 'ArcadeMaster needs administrator rights once (runtimes, drivers, power settings). Windows will ask now.'
  $argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-Root', "`"$Root`"")
  foreach ($k in $PSBoundParameters.Keys) {
    if ($k -eq 'Root') { continue }
    $v = $PSBoundParameters[$k]
    if ($v -is [switch]) { if ($v.IsPresent) { $argv += "-$k" } }
    elseif ($v -is [array]) { $argv += @("-$k", ('"' + ($v -join ',') + '"')) }
    else { $argv += @("-$k", "`"$v`"") }
  }
  $p = Start-Process powershell -Verb RunAs -ArgumentList $argv -Wait -PassThru
  exit $p.ExitCode
}

function Say([string]$m) {
  Write-Host $m
  # opened shared, a few tries: a log viewer, tail or a virus scan holding the file must never stop the install
  $line = "[{0:yyyy-MM-dd HH:mm:ss}] {1}`r`n" -f (Get-Date), $m
  for ($i = 0; $i -lt 5; $i++) {
    try {
      $fs = New-Object IO.FileStream($log, [IO.FileMode]::Append, [IO.FileAccess]::Write, [IO.FileShare]::ReadWrite)
      try { $b = [Text.Encoding]::UTF8.GetBytes($line); $fs.Write($b, 0, $b.Length) } finally { $fs.Dispose() }
      return
    } catch { Start-Sleep -Milliseconds 200 }
  }
}
$state = @{}
if (Test-Path $statePath) {
  $j = Get-Content $statePath -Raw | ConvertFrom-Json
  foreach ($p in $j.PSObject.Properties) { $state[$p.Name] = $p.Value }
}
function Save-State([string]$step, [string]$status, [string]$detail) {
  $state[$step] = [pscustomobject]@{ status = $status; at = (Get-Date).ToString('s'); detail = $detail }
  if (-not $Check) { $state | ConvertTo-Json -Depth 4 | Set-Content $statePath -Encoding UTF8 }
}

# a tool's parameters are passed only when it takes them, so the installer keeps working while a tool grows
function Invoke-Tool([string]$name, [hashtable]$params, [string[]]$switches = @()) {
  $path = Join-Path $tools $name
  if (-not (Test-Path $path)) { Say "    (not in this release: $name)"; return $null }
  $accepts = @((Get-Command $path).Parameters.Keys)
  $argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $path)
  foreach ($k in $params.Keys) { if ($accepts -contains $k -and $null -ne $params[$k] -and $params[$k] -ne '') { $argv += @("-$k", [string]$params[$k]) } }
  foreach ($s in $switches) { if ($accepts -contains $s) { $argv += "-$s" } }
  $ErrorActionPreference = 'Continue'
  & powershell @argv 2>&1 | ForEach-Object { Say "    $_" }
  return $LASTEXITCODE
}
. (Join-Path $tools 'lib\AmPython.ps1')
function Invoke-Py([string]$name, [string[]]$argv) {
  $py = Find-AmPython
  if (-not $py) { Say '    Python is missing - the tools step installs it'; return 1 }
  $path = Join-Path $tools $name
  if (-not (Test-Path $path)) { Say "    (not in this release: $name)"; return $null }
  $ErrorActionPreference = 'Continue'
  & $py -u $path @argv 2>&1 | ForEach-Object { Say "    $_" }
  return $LASTEXITCODE
}
function Update-Path { $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User') }
function Find-Winget {
  $c = Get-Command winget -ErrorAction SilentlyContinue
  if ($c) { return $c.Source }
  $p = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\winget.exe'
  if (Test-Path $p) { return $p }
  return $null
}
function Install-Winget([string]$id, [string]$what) {
  $wg = Find-Winget
  if (-not $wg) { Say "    FAILED  $what - winget is missing"; return $false }
  $listed = & $wg list --id $id -e --accept-source-agreements 2>$null | Out-String
  if ($listed -match [regex]::Escape($id)) { Say "    ok      $what (already installed)"; return $true }
  if ($Check) { Say "    would install  $what (winget $id)"; return $true }
  Say "    installing $what ..."
  $o = & $wg install --id $id -e --silent --accept-package-agreements --accept-source-agreements --scope machine 2>&1 | ForEach-Object { "$_" }
  $code = $LASTEXITCODE
  if ($code -ne 0 -and ($o -join ' ') -match 'scope') {   # some packages have no machine scope
    $o = & $wg install --id $id -e --silent --accept-package-agreements --accept-source-agreements 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
  }
  Update-Path
  # 0 = installed; 0x8A15002B = already installed / nothing newer; 3010 = installed, restart wanted
  if ($code -eq 0 -or $code -eq -1978335189 -or $code -eq 3010) { Say "    ok      $what"; return $true }
  $last = @($o | Where-Object { $_ -match '[A-Za-z]{3}' -and $_ -notmatch '\d+(\.\d+)?\s*[KMG]B\s*/' }) | Select-Object -Last 2
  Say "    FAILED  $what (winget exit $code) $($last -join ' | ')"
  return $false
}

# --- the cabinet profile ---------------------------------------------------------------------------------------------
$cabDir = Join-Path $repo 'catalog\cabinets'
if (-not $Cabinet) {
  $map = Get-Content (Join-Path $cabDir 'machines.json') -Raw | ConvertFrom-Json
  $hit = $map.PSObject.Properties | Where-Object { $_.Name -eq $env:COMPUTERNAME } | Select-Object -First 1
  $Cabinet = if ($hit) { $hit.Value } else { 'generic' }
}
$profilePath = Join-Path $cabDir "$Cabinet.json"
if (-not (Test-Path $profilePath)) {
  throw ("No cabinet profile '{0}'. Choose one of: {1}" -f $Cabinet, ((Get-ChildItem $cabDir -Filter *.json | Where-Object Name -ne 'machines.json' | ForEach-Object BaseName) -join ', '))
}
$cab = Get-Content $profilePath -Raw | ConvertFrom-Json
if (-not $Nas) {
  $studio = Join-Path $repo 'catalog\studio.json'
  if (Test-Path $studio) { $Nas = (Get-Content $studio -Raw | ConvertFrom-Json).nasInstaller }
}
$nasOk = $Nas -and (Test-Path $Nas)

Say ''
Say ("=== ArcadeMaster install on {0}: {1} ({2}) in {3}{4}" -f $env:COMPUTERNAME, $cab.title, $cab.id, $Root, $(if ($Check) { ' - CHECK ONLY, nothing changes' } else { '' }))

# --- the steps -------------------------------------------------------------------------------------------------------
function Step-Preflight {
  $problems = @()
  $os = Get-CimInstance Win32_OperatingSystem
  Say ("    Windows {0} build {1}, {2}" -f $os.Caption, $os.BuildNumber, $os.OSArchitecture)
  if ($os.OSArchitecture -notmatch '64') { $problems += 'Windows must be 64-bit' }
  if ([int]$os.BuildNumber -lt 17763) { $problems += 'Windows 10 1809 or newer is needed (winget)' }
  $drive = (Split-Path $Root -Qualifier)
  $disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$drive'"
  if ($disk) {
    $free = [math]::Round($disk.FreeSpace / 1GB)
    Say "    $drive has $free GB free (emulators need about 40 GB; games are extra)"
    if ($free -lt 40) { $problems += "$drive has only $free GB free - at least 40 GB is needed for the emulators" }
  }
  $net = $false
  try { $null = Invoke-WebRequest 'https://api.github.com' -UseBasicParsing -TimeoutSec 15 -Method Head; $net = $true } catch { }
  Say $(if ($net) { '    internet: ok' } else { '    internet: NOT reachable - emulators come only from the NAS / cache' })
  if (-not $net -and -not $nasOk) { $problems += 'no internet and no NAS: nothing to download emulators from' }
  $wg = Find-Winget
  if (-not $wg -and -not $Check) {
    Say '    winget is missing - installing App Installer from Microsoft (aka.ms/getwinget) ...'
    try {
      $tmp = Join-Path $env:TEMP 'AppInstaller.msixbundle'
      Invoke-WebRequest 'https://aka.ms/getwinget' -OutFile $tmp -UseBasicParsing
      Add-AppxPackage -Path $tmp
      $wg = Find-Winget
    } catch { Say "    could not install winget: $($_.Exception.Message)" }
  }
  Say $(if ($wg) { "    winget: ok" } else { '    winget: MISSING (install "App Installer" from the Microsoft Store)' })
  if (-not $wg -and -not $Check) { $problems += 'winget is missing' }
  Say $(if ($nasOk) { "    NAS: $Nas (emulator cache, older emulators, BIOS kit)" } else { "    NAS: not reachable ($Nas) - fine, everything comes from the internet" })
  Say ("    cabinet profile: {0} - {1}" -f $cab.id, $cab.title)
  if ($problems) { foreach ($p in $problems) { Say "    STOP  $p" }; return 'failed' }
  return 'ok'
}

function Step-Runtimes {
  $rt = Get-Content (Join-Path $repo 'catalog\runtimes.json') -Raw | ConvertFrom-Json
  $bad = 0
  foreach ($w in $rt.winget) { if (-not (Install-Winget $w.id $w.what) -and $w.required) { $bad++ } }
  foreach ($f in $rt.features) {
    if (-not $isAdmin) { Say "    (checked by the real install: reading Windows features needs administrator rights) $($f.what)"; continue }
    $feat = $null
    try { $feat = Get-WindowsOptionalFeature -Online -FeatureName $f.name -ErrorAction Stop } catch { }
    if ($feat -and $feat.State -eq 'Enabled') { Say "    ok      $($f.what)"; continue }
    if ($Check) { Say "    would turn on  $($f.what)"; continue }
    try { Enable-WindowsOptionalFeature -Online -FeatureName $f.name -All -NoRestart -ErrorAction Stop | Out-Null; Say "    ok      $($f.what)" }
    catch { Say "    FAILED  $($f.what): $($_.Exception.Message)"; if ($f.required) { $bad++ } }
  }
  if ($bad) { return 'failed' } else { return 'ok' }
}

function Step-Tools {
  $sw = @(); if ($Check) { $sw += 'Check' }; if (-not $Developer) { $sw += 'Runtime' }
  $code = Invoke-Tool 'Install-Prerequisites.ps1' @{ ToolsRoot = (Join-Path $Root '_tools') } $sw
  Update-Path
  if (-not $Check -and -not (Find-AmPython)) { Say '    STOP  Python did not install'; return 'failed' }
  return 'ok'
}

function Step-Core {
  if (-not (Test-Path (Join-Path $fe 'core\retrofe.exe'))) {
    # -Check on a cabinet set up before the installer (RACE1 2026-12-05: frontend\DRIVE-coinops) reports and goes on,
    # so the other steps still say what they would do; a real run needs an unpacked release in a new folder
    if ($Check) {
      $script:noRelease = $true
      $other =@(Get-ChildItem (Join-Path $Root 'frontend') -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path (Join-Path $_.FullName 'core\retrofe.exe') } | ForEach-Object Name)
      Say "    note  $fe\core\retrofe.exe is missing: $Root is not an unpacked ArcadeMaster release$(if ($other) { " (frontends here: $($other -join ', '))" })."
      Say "          A real install goes into a new folder: Get-ArcadeMaster.ps1 -Root <new folder>. The steps below assume that."
      return 'ok'
    }
    Say "    STOP  $fe\core\retrofe.exe is missing: this folder is not an unpacked ArcadeMaster release (run Get-ArcadeMaster.ps1)"
    return 'failed'
  }
  if ($Check) { Say "    would point the frontend and ArcadeMaster.config.json at $Root, cabinet type '$($cab.cabinetType)'"; return 'ok' }
  # the frontend's settings: the root and the cabinet type
  $sc = Join-Path $fe 'settings.conf'
  $txt = (Get-Content $sc -Raw).Replace('{ROOT}', $Root)
  if ($txt -match '(?m)^\s*cabinetType\s*=') { $txt = [regex]::Replace($txt, '(?m)^\s*cabinetType\s*=.*$', "cabinetType = $($cab.cabinetType)") }
  else { $txt = $txt.TrimEnd() + "`r`ncabinetType = $($cab.cabinetType)`r`n" }
  Set-Content $sc $txt -Encoding UTF8
  $cfgPath = Join-Path $Root 'ArcadeMaster.config.json'
  $git = Test-Path (Join-Path $Root 'repo\.git')
  $cfg = [ordered]@{
    RepoPath = (Join-Path $Root 'repo'); RepoUrl = 'https://github.com/jlvandusen/ZStudio-ArcadeMaster.git'; Branch = 'main'
    RetroFERoot = $fe; ManifestDir = $manifest; AutoUpdate = $git; ReleaseUpdate = (-not $git); CheckOnly = $false
    CabinetType = $cab.cabinetType; FollowHardware = $true; ShowAllModes = $false; CabinetTitle = ''; CabinetTagline = ''; SecondScreen = $true
    CabinetProfile = $cab.id
  }
  if (Test-Path $cfgPath) {   # a choice made on the cabinet earlier is kept; only the paths and the profile are refreshed
    $old = Get-Content $cfgPath -Raw | ConvertFrom-Json
    foreach ($p in $old.PSObject.Properties) { if ($p.Name -notin 'RepoPath', 'RetroFERoot', 'ManifestDir', 'CabinetProfile') { $cfg[$p.Name] = $p.Value } }
  }
  $cfg | ConvertTo-Json | Set-Content $cfgPath -Encoding UTF8
  Say "    ok      the frontend and ArcadeMaster.config.json point at $Root (cabinet type $($cab.cabinetType))"
  try { & (Join-Path $tools 'New-CabinetToolsCollection.ps1') -RetroFE $fe -ToolsDir $tools -ManifestDir $manifest | Out-Null; Say '    ok      Tools menu' }
  catch { Say "    note    Tools menu not made: $($_.Exception.Message)" }
  if (-not $NoStartup) {
    $lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'ArcadeMaster.lnk'
    $ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut($lnk)
    $s.TargetPath = Join-Path $Root 'ArcadeMaster.exe'; $s.WorkingDirectory = $Root; $s.Save()
    Say "    ok      starts with Windows ($lnk)"
  }
  foreach ($f in 'AmPanel.exe', 'ArcadeMaster.exe', 'AmPads.exe') {
    if (-not (Test-Path (Join-Path $Root $f))) { Say "    note    $f is not in this release" }
  }
  return 'ok'
}

function Step-Folders {
  if ($Check) { Say "    would make a folder per system in $Root\library\roms (each with a _README), the BIOS tree, saves and GAMES-AND-BIOS.html"; return 'ok' }
  $code = Invoke-Tool 'New-GameStaging.ps1' @{ Root = $Root; RetroFE = $fe } @()
  if ($null -eq $code) {   # an older release: at least the folders
    foreach ($d in 'library\roms', 'bios', 'saves', 'emulators') {
      if (-not $Check) { New-Item -ItemType Directory -Force (Join-Path $Root $d) | Out-Null }
      Say "    ok      $Root\$d"
    }
  }
  if ($code) { return 'failed' } else { return 'ok' }
}

function Step-Emulators {
  if ($Check) {
    $code = Invoke-Tool 'Update-Emulators.ps1' @{ Root = $Root; RetroFE = $fe; ManifestDir = $manifest } @()
    return 'ok'
  }
  New-Item -ItemType Directory -Force (Join-Path $Root 'emulators') | Out-Null
  # every emulator at its tested version (catalog\emulators.lock.json), read from the NAS mirror first
  $p = @{ Root = $Root; RetroFE = $fe; ManifestDir = $manifest; DownloadDir = (Join-Path $Root '_downloads\emulators') }
  $sw = @('All')
  if ($nasOk) { $p['Mirror'] = (Join-Path $Nas 'emulators') } else { $sw += 'NoMirror' }
  # the older emulators the CoinOPS / Pipmick lists use (27 GB, from the NAS only): asked for with -LegacyEmulators
  if ($LegacyEmulators) {
    if ($nasOk) { $sw += 'Legacy'; $p['Build'] = (Split-Path $fe -Leaf); $p['LegacyDir'] = (Join-Path $Nas 'legacy') }
    else { Say '    note    -LegacyEmulators needs the NAS (the older emulators are kept only there)' }
  }
  $code = Invoke-Tool 'Update-Emulators.ps1' $p $sw
  if ($code) { return 'failed' } else { return 'ok' }
}

function Step-Bios {
  $from = $BiosFrom
  if (-not $from -and $nasOk -and (Test-Path (Join-Path $Nas 'bios-kit'))) { $from = Join-Path $Nas 'bios-kit' }
  if ($from) { Say "    BIOS from $from" } else { Say '    no BIOS folder given (-BiosFrom) and no NAS kit: put your files in <root>\bios (see GAMES-AND-BIOS in the root)' }
  if ($from) {
    if ($Check) { Say "    would copy the BIOS files from $from that $Root\bios lacks" }
    else { $null = Invoke-Tool 'New-GameStaging.ps1' @{ Root = $Root; RetroFE = $fe; BiosFrom = $from } @() }
  }
  $sw2 = @(); if (-not $Check) { $sw2 += 'Apply' }
  $null = Invoke-Tool 'Set-EmulatorBios.ps1' @{ Root = $Root } $sw2
  $null = Invoke-Tool 'Test-Bios.ps1' @{ Root = $Root; ManifestDir = $manifest } @()
  return 'ok'   # missing BIOS is reported, never a stop: the games that need it say so
}

function Step-Controls {
  # -Live: Set-CabinetInput refuses to write into a configured install unless told this is the one being set up
  $sw = @(); if ($Check) { $sw += 'DryRun' } else { $sw += 'Live' }
  $pj = Join-Path $manifest 'panel.json'
  if ($cab.panel -and $cab.panel -ne 'detect') {
    $src = Join-Path $tools $cab.panel
    if (-not (Test-Path $pj) -and (Test-Path $src)) {
      if ($Check) { Say "    would use the profile's panel $($cab.panel)" } else { Copy-Item $src $pj; Say "    ok      panel from the profile ($($cab.panel))" }
    }
  }
  $code = Invoke-Tool 'Set-CabinetInput.ps1' @{ Root = $Root; Manifest = $manifest; ManifestDir = $manifest } $sw
  if ($null -eq $code -and -not (Test-Path $pj)) {
    if ($Check) { Say '    would use the standard I-PAC / MAME keyboard layout' }
    else { Copy-Item (Join-Path $tools 'panels\default-ipac.json') $pj; Say '    ok      the standard I-PAC / MAME keyboard layout (panel.json)' }
  }
  if ($code) { return 'failed' } else { return 'ok' }
}

function Step-Setup {
  $sw = @('NoEmulatorDownloads'); if (-not $Check) { $sw += 'Apply' }; if ($Test) { $sw += 'NoSystemTasks' }
  $code = Invoke-Tool 'Invoke-FirstRun.ps1' @{ RetroFE = $fe; ManifestDir = $manifest; Library = (Join-Path $Root 'library\roms') } $sw
  if ($code) { return 'failed' } else { return 'ok' }
}

function Step-Cabinet {
  # a test install leaves the PC's own settings alone, but runs the profile's tools: they only touch the install's folders
  if ($Test) { Say '    test install: the profile''s programs, cabinet mode, power plan and Defender are left alone' }
  else { foreach ($w in @($cab.winget)) { if ($w) { $null = Install-Winget $w.id $w.what } } }
  if ($Test) { }
  elseif (-not $Check) {
    $null = Invoke-Tool 'Set-CabinetMode.ps1' @{ RetroFE = $fe; ManifestDir = $manifest } @()
    # never sleep, never turn the screen off, the high-performance plan
    & powercfg /setactive SCHEME_MIN 2>$null | Out-Null
    foreach ($s in 'monitor-timeout-ac', 'standby-timeout-ac', 'hibernate-timeout-ac', 'disk-timeout-ac') { & powercfg /change $s 0 2>$null | Out-Null }
    Say '    ok      power: high performance, never sleeps, screen stays on'
    # Teams / OneDrive / Edge stop launching with Windows, and Windows keeps its version and never restarts by itself
    # (James 2026-12-26: "set as part of the installation"). The install is already elevated, so no extra prompt.
    $null = Invoke-Tool 'Set-CabinetSystem.ps1' @{ Set = 'quietStartup=on,noWinUpgrade=on' } @('NoUi')
    if ($DefenderExclusion) {
      try { Add-MpPreference -ExclusionPath $Root -ErrorAction Stop; Say "    ok      Windows Defender skips $Root" }
      catch { Say "    note    Defender exclusion not added: $($_.Exception.Message)" }
    }
  } else { Say '    would set the cabinet mode, the power plan (never sleep)' + $(if ($DefenderExclusion) { ', a Defender exclusion' } else { '' }) }
  # the profile's own tools, in order (a racing rig: wheel rotation, force-feedback plug-ins ...). In the profile:
  #   "tools": [{"what": "wheel rotation per game", "tool": "Set-WheelRange.ps1", "params": {"Root": "{ROOT}"}, "switches": ["Apply"]}]
  # {ROOT}, {RETROFE} and {MANIFEST} are filled in; in -Check a tool that takes -DryRun gets it, any other is only named
  $bad = 0
  foreach ($t in @($cab.tools)) {
    if (-not $t -or -not $t.tool) { continue }
    $ps = @{}
    if ($t.params) { foreach ($p in $t.params.PSObject.Properties) { $ps[$p.Name] = ([string]$p.Value).Replace('{ROOT}', $Root).Replace('{RETROFE}', $fe).Replace('{MANIFEST}', $manifest) } }
    $sw = @($t.switches | Where-Object { $_ })
    $what = if ($t.what) { $t.what } else { $t.tool }
    if ($Check) {
      $path = Join-Path $tools $t.tool
      if ((Test-Path $path) -and @((Get-Command $path).Parameters.Keys) -contains 'DryRun') { $null = Invoke-Tool $t.tool $ps (@($sw | Where-Object { $_ -ne 'Apply' -and $_ -ne 'Live' }) + 'DryRun') }
      else { Say "    would run  $what ($($t.tool))" }
      continue
    }
    $code = Invoke-Tool $t.tool $ps $sw
    if ($null -eq $code) { continue }
    if ($code) { $bad++; Say "    FAILED  $what ($($t.tool) exit $code)" } else { Say "    ok      $what" }
  }
  if ($bad) { return 'failed' }
  return 'ok'
}

function Step-Check {
  # the self-test's result is the step's result (RACE1 2026-12-05: 14 of 15 passed and the install still said
  # "ArcadeMaster is installed"); the report is written either way and shows it
  $code = Invoke-Tool 'Test-ArcadeMaster.ps1' @{} @('Cabinet')
  $script:checkResult = if ($null -eq $code) { 'not in this release' } elseif ($code) { 'failed: the self-test found a problem (see the log)' } else { 'ok' }
  Write-InstallReport
  if ($code) { return 'failed' }
  return 'ok'
}

function Write-InstallReport {
  $L = New-Object System.Collections.Generic.List[string]
  $L.Add("# ArcadeMaster on $env:COMPUTERNAME"); $L.Add('')
  $L.Add(("Installed {0:yyyy-MM-dd HH:mm} in ``{1}``, cabinet profile **{2}** ({3})." -f (Get-Date), $Root, $cab.id, $cab.title)); $L.Add('')
  $L.Add('## Steps'); $L.Add(''); $L.Add('| step | result | when |'); $L.Add('|---|---|---|')
  foreach ($s in $steps) {
    $v = $state[$s]
    # the check step writes this report before its own result is saved
    if ($s -eq 'check' -and $script:checkResult) { $L.Add(("| check | {0} | {1:s} |" -f $script:checkResult, (Get-Date))); continue }
    $L.Add(("| {0} | {1} | {2} |" -f $s, $(if ($v) { $v.status } elseif ($Skip -contains $s) { 'skipped' } else { 'not run' }), $(if ($v) { $v.at } else { '' })))
  }
  $L.Add('')
  $ev = Join-Path $manifest 'emulator-versions.json'
  if (Test-Path $ev) {
    $L.Add('## Emulators'); $L.Add('')
    $j = Get-Content $ev -Raw | ConvertFrom-Json
    # { checked, emulators: [{ name, installed, latest, status }] } (tools/Update-Emulators)
    foreach ($e in @($j.emulators)) {
      if (-not $e) { continue }
      $ver = if ($e.installed) { $e.installed } else { 'not installed' }
      $L.Add(("- {0}: {1}{2}" -f $(if ($e.name) { $e.name } else { $e.id }), $ver, $(if ($e.status -eq 'newer' -and $e.latest) { " (newer: $($e.latest))" } else { '' })))
    }
    $L.Add('')
  }
  $br = Join-Path $manifest 'bios-report.json'
  if (Test-Path $br) {
    $j = Get-Content $br -Raw | ConvertFrom-Json
    $L.Add('## BIOS and firmware'); $L.Add('')
    if ($j.summary) {
      $s = $j.summary
      if ($s -is [string]) { $L.Add($s) }
      else { $L.Add(("{0} systems: {1} ready ({2} need no BIOS, {3} of {4} that need one have it); {5} missing, {6} wrong, {7} not checked." -f $s.systems, $s.ready, $s.noBiosNeeded, $s.needBiosReady, $s.needBios, $s.missing, $s.wrong, $s.unverified)) }
      $L.Add('')
    }
    $miss = @($j.systems | Where-Object { $_.status -and $_.status -ne 'ready' })
    if ($miss) { $L.Add('Systems that cannot start yet:'); foreach ($m in $miss) { $L.Add("- $($m.name): $($m.status) $($m.missing -join ', ')") }; $L.Add('') }
  }
  $lib = Join-Path $Root 'library\roms'
  if (Test-Path $lib) {
    $L.Add('## Games'); $L.Add('')
    $with = 0; $empty = @()
    foreach ($d in Get-ChildItem $lib -Directory) {
      $n = @(Get-ChildItem $d.FullName -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike '_README*' }).Count
      if ($n) { $with++; $L.Add("- $($d.Name): $n files") } else { $empty += $d.Name }
    }
    # game lists that read games from somewhere else on this PC (discovery found them: D:\LaunchBox\Games ...)
    $cols = Join-Path $fe 'collections'
    $other = @()
    foreach ($c in @(Get-ChildItem $cols -Directory -ErrorAction SilentlyContinue)) {
      $conf = Join-Path $c.FullName 'settings.conf'
      if (-not (Test-Path -LiteralPath $conf) -or (Test-Path -LiteralPath (Join-Path $c.FullName 'menu.txt'))) { continue }
      $lp = Select-String -LiteralPath $conf -Pattern '^\s*list\.path\s*=\s*(.+?)\s*$' | Select-Object -First 1
      if (-not $lp) { continue }
      $dir = $lp.Matches[0].Groups[1].Value
      if (-not [IO.Path]::IsPathRooted($dir)) { $dir = Join-Path $fe $dir }
      if ($dir.StartsWith($lib, [StringComparison]::OrdinalIgnoreCase)) { continue }
      $n = 0; try { $n = @([IO.Directory]::EnumerateFileSystemEntries($dir)).Count } catch { }
      if ($n) { $other += "- $($c.Name): $dir ($n entries)" }
    }
    if ($other) { $with += $other.Count; $L.Add(''); $L.Add('Game lists reading games from elsewhere on this PC:'); foreach ($o in $other) { $L.Add($o) } }
    if (-not $with) { $L.Add('No games yet.') }
    if ($empty) { $L.Add(''); $L.Add("Empty folders, ready for games: $($empty -join ', ')") }
    $L.Add(''); $L.Add('Where each system''s games go, and which BIOS files they need: GAMES-AND-BIOS in this folder.'); $L.Add('')
  }
  $L.Add('## Left for a person to do'); $L.Add('')
  foreach ($h in @($cab.handSteps)) { $L.Add("- $h") }
  $L.Add('- Add games: copy them into library\roms\<system>, then AmPanel tray menu > Set up this PC (or run this installer again with -Redo setup).')
  $L.Add(''); $L.Add("Log: ``$log``")
  $out = Join-Path $Root 'INSTALL-REPORT.md'
  if (-not $Check) {
    $L | Set-Content $out -Encoding UTF8
    Say "    report: $out"
    # the studio keeps every cabinet's install report on the NAS
    $rep = Join-Path (Split-Path $Nas) 'reports\installs'
    if ($nasOk) {
      try { New-Item -ItemType Directory -Force $rep | Out-Null; Copy-Item $out (Join-Path $rep ("{0}-{1:yyyyMMdd-HHmm}.md" -f $env:COMPUTERNAME, (Get-Date))); Say "    report copied to $rep" } catch { }
    }
  } else { Say '    (the report is written by a real install)' }
}

# --- run -------------------------------------------------------------------------------------------------------------
$failed = @()
foreach ($s in $steps) {
  if ($Only.Count -and $Only -notcontains $s) { continue }
  if ($Skip -contains $s) { Say "--- $s (skipped)"; continue }
  # -Check on a cabinet that is not an unpacked release: these steps need the release's frontend (RACE1 2026-12-05:
  # setup threw FileNotFoundError for frontend\ArcadeMaster\collections)
  if ($Check -and $script:noRelease -and $s -in 'folders', 'emulators', 'bios', 'controls', 'setup', 'check') {
    Say "--- $s"; Say '    not checked: this step needs an unpacked release'; continue
  }
  $prev = $state[$s]
  if ($prev -and $prev.status -eq 'ok' -and $Redo -notcontains $s -and -not $Only.Count -and $s -ne 'check' -and $s -ne 'preflight') {
    Say "--- ${s}: done $($prev.at) (-Redo $s runs it again)"; continue
  }
  Say "--- $s"
  $t0 = Get-Date
  try {
    $r = & "Step-$s"
    $r = @($r)[-1]
  } catch {
    $r = 'failed'; Say "    FAILED  $($_.Exception.Message)"
  }
  Say ("    {0} in {1:N0} s" -f $r, ((Get-Date) - $t0).TotalSeconds)
  Save-State $s $r ''
  if ($r -ne 'ok') {
    $failed += $s
    if ($s -in 'preflight', 'core') { Say "=== stopped: the $s step must pass first. Fix what it says, then run the installer again (it carries on from here)."; exit 1 }
  }
}
if ($failed) {
  Say "=== finished with problems in: $($failed -join ', '). Run the installer again to retry them (finished steps are skipped). Log: $log"
  exit 1
}
if ($Check) { Say "=== check finished: nothing was changed. Log: $log"; exit 0 }
Say "=== ArcadeMaster is installed. Report: $Root\INSTALL-REPORT.md  Start it with $Root\ArcadeMaster.exe"
