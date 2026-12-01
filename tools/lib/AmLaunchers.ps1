# The launcher lock and guard rails, PowerShell side (the Python side is tools\lib\am_launchers.py: same file, same
# rules). James 2026-11-30: "WE DO NOT WANT TO USE RETROBAT"; "this regression shite needs protection measures".
#   <manifest>\launchers-lock.json   the launcher each list uses. A tool may not change a locked list's launcher
#                                    ("locked: <list> keeps <launcher>") unless it runs with -Relock, which updates the lock.
#   Refused always: a launcher .conf that runs RetroBat's emulatorLauncher.exe, and a list pointed at AM_RB_*.
# Dot-source it:  . (Join-Path $PSScriptRoot 'lib\AmLaunchers.ps1')

function Get-AmLauncherLock([string]$ManifestDir) {
  $h = @{}
  $p = Join-Path $ManifestDir 'launchers-lock.json'
  if (-not (Test-Path -LiteralPath $p)) { return $h }
  try { $j = Get-Content -LiteralPath $p -Raw | ConvertFrom-Json } catch { return $h }
  if ($j.collections) { foreach ($pr in $j.collections.PSObject.Properties) { $h[$pr.Name] = [string]$pr.Value } }
  $h
}

function Save-AmLauncherLock([string]$ManifestDir, [hashtable]$Lock, [string]$By) {
  $p = Join-Path $ManifestDir 'launchers-lock.json'
  if (Test-Path -LiteralPath $p) { Copy-Item -LiteralPath $p "$p.bak" -Force }
  $cols = [ordered]@{}; foreach ($k in ($Lock.Keys | Sort-Object)) { $cols[$k] = $Lock[$k] }
  $o = [ordered]@{ written = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'); by = $By; note = 'the launcher each list uses; tools change a locked one only with --relock (tools/lib/am_launchers.py)'; collections = $cols }
  [IO.File]::WriteAllText($p, ($o | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding $false))
}

function Assert-AmLauncherName([string]$Launcher) {
  if ($Launcher -match '^AM_RB_') { throw "refused: $Launcher is a RetroBat (emulatorLauncher) launcher - lists use direct launchers" }
}

# $true when the list may be pointed at $Launcher (a locked list keeps its launcher unless -Relock, which updates the lock)
function Test-AmLauncherChange([string]$ManifestDir, [string]$Collection, [string]$Launcher, [switch]$Relock) {
  Assert-AmLauncherName $Launcher
  $lock = Get-AmLauncherLock $ManifestDir
  if (-not $lock.ContainsKey($Collection) -or $lock[$Collection] -eq $Launcher) { return $true }
  if (-not $Relock) { Write-Host "locked: $Collection keeps $($lock[$Collection])"; return $false }
  $was = $lock[$Collection]; $lock[$Collection] = $Launcher
  Save-AmLauncherLock $ManifestDir $lock "relock ($was -> $Launcher)"
  Write-Host "relocked: $Collection now $Launcher (was $was)"
  $true
}

# a launchers.windows\<name>.conf, after the guard (never one that runs RetroBat's emulatorLauncher)
function Write-AmLauncherConf([string]$Path, [string]$Text) {
  $n = [IO.Path]::GetFileNameWithoutExtension($Path)
  if ($Text -match '(?i)emulatorLauncher' -or $n -match '^AM_RB_') { throw "refused: launcher $n would run RetroBat's emulatorLauncher.exe" }
  Set-Content -LiteralPath $Path $Text -Encoding ascii
}

# a collection's settings.conf, after the lock and the guard. A list locked to another launcher: an existing file is
# left as it is ($false); a missing one (the tool deleted the list to make it again) is written with the locked launcher.
function Write-AmCollectionSettings([string]$ManifestDir, [string]$Collection, [string]$Path, [string]$Text, [switch]$Relock) {
  $m = [regex]::Match($Text, '(?m)^[ \t]*launcher[ \t]*=[ \t]*([^\r\n]*?)[ \t]*\r?$')
  if ($m.Success -and -not (Test-AmLauncherChange $ManifestDir $Collection $m.Groups[1].Value -Relock:$Relock)) {
    if (Test-Path -LiteralPath $Path) { return $false }
    $keep = (Get-AmLauncherLock $ManifestDir)[$Collection]
    $Text = $Text.Substring(0, $m.Groups[1].Index) + $keep + $Text.Substring($m.Groups[1].Index + $m.Groups[1].Length)
  }
  Set-Content -LiteralPath $Path $Text -Encoding ascii
  $true
}

# a path inside a folder named RetroBat
function Test-AmInRetroBat([string]$Path) { @($Path -split '[\\/]+' | Where-Object { $_ -eq 'RetroBat' }).Count -gt 0 }

# problems: each @{ collection; launcher; kind (lock / rbname / emulatorlauncher / rbpath); why; locked } - a list off its locked launcher, on RetroBat's launcher, or a
# launcher that runs emulatorLauncher.exe or a program / core inside a RetroBat folder
function Get-AmLauncherAudit([string]$RetroFE, [string]$ManifestDir) {
  $lock = Get-AmLauncherLock $ManifestDir
  foreach ($c in Get-ChildItem (Join-Path $RetroFE 'collections') -Directory -ErrorAction SilentlyContinue) {
    $cs = Join-Path $c.FullName 'settings.conf'; if (-not (Test-Path -LiteralPath $cs)) { continue }
    $m = [regex]::Match([IO.File]::ReadAllText($cs), '(?m)^[ \t]*launcher[ \t]*=[ \t]*([^\r\n]*?)[ \t]*\r?$'); if (-not $m.Success) { continue }
    $ln = $m.Groups[1].Value; $name = $ln.Replace('%ITEM_COLLECTION_NAME%', $c.Name)
    $want = if ($lock.ContainsKey($c.Name)) { $lock[$c.Name] } else { $null }
    if ($want -and $want -ne $ln) { [pscustomobject]@{ collection = $c.Name; launcher = $ln; kind = 'lock'; why = "launcher $ln differs from the lock ($want)"; locked = $want } }
    if ($name -match '^AM_RB_') { [pscustomobject]@{ collection = $c.Name; launcher = $ln; kind = 'rbname'; why = "uses RetroBat's launcher $name"; locked = $want } }
    $lc = Join-Path $RetroFE "launchers.windows\$name.conf"; if (-not (Test-Path -LiteralPath $lc)) { continue }
    $t = [IO.File]::ReadAllText($lc)
    if ($t -match '(?i)emulatorLauncher') { [pscustomobject]@{ collection = $c.Name; launcher = $ln; kind = 'emulatorlauncher'; why = "$name.conf runs RetroBat's emulatorLauncher.exe"; locked = $want } }
    foreach ($mm in [regex]::Matches($t, '(?m)^\s*(executable|currentDirectory)\s*=\s*(.+?)\s*$')) {
      if (Test-AmInRetroBat $mm.Groups[2].Value) { [pscustomobject]@{ collection = $c.Name; launcher = $ln; kind = 'rbpath'; why = "$name.conf $($mm.Groups[1].Value) is inside a RetroBat folder ($($mm.Groups[2].Value))"; locked = $want } }
    }
    foreach ($mm in [regex]::Matches($t, '-L\s+"([^"]+)"')) {
      if (Test-AmInRetroBat $mm.Groups[1].Value) { [pscustomobject]@{ collection = $c.Name; launcher = $ln; kind = 'rbpath'; why = "$name.conf core is inside a RetroBat folder ($($mm.Groups[1].Value))"; locked = $want } }
    }
  }
}

# put a list back on its locked launcher (settings.conf copied to <manifest>\backups\launcher-lock-<stamp>\ first)
function Restore-AmLockedLauncher([string]$RetroFE, [string]$ManifestDir, [string]$Collection, [string]$Launcher, [string]$Stamp) {
  Assert-AmLauncherName $Launcher
  $cs = Join-Path $RetroFE "collections\$Collection\settings.conf"
  if (-not $Stamp) { $Stamp = Get-Date -Format 'yyyyMMdd-HHmmss' }
  $bd = Join-Path $ManifestDir "backups\launcher-lock-$Stamp\collections\$Collection"
  New-Item -ItemType Directory -Force $bd | Out-Null
  Copy-Item -LiteralPath $cs (Join-Path $bd 'settings.conf') -Force
  $t = [IO.File]::ReadAllText($cs)
  $rx = New-Object regex '(?m)^([ \t]*launcher[ \t]*=[ \t]*)[^\r\n]*?([ \t]*\r?)$'
  $t = $rx.Replace($t, [Text.RegularExpressions.MatchEvaluator] { param($x) $x.Groups[1].Value + $Launcher + $x.Groups[2].Value }, 1)
  [IO.File]::WriteAllText($cs, $t, (New-Object Text.UTF8Encoding $false))
}
