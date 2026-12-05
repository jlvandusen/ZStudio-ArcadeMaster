<#
.SYNOPSIS
  Installs every emulator in catalog\emulators.json fresh into a scratch root and checks each one: the exe is there and
  is a Windows program, and - where the emulator can run with no window ("smoke" in the catalog: mame -version,
  retroarch --version ...) - that it starts and answers. Writes a table (emulator, version, source, size, SHA-256,
  result) to <root>\emulator-install-report.md and .json.

  Refreshing the tested builds (catalog\emulators.lock.json):
    tools\Test-EmulatorInstall.ps1 -Root <empty scratch folder> -Latest -UpdateLock
  installs the NEWEST release of each, tests it, and writes the ones that passed into the lock (the others keep their
  old entry). Commit the lock; every cabinet then installs those builds. Run -FillMirror afterwards
  (tools\Update-Emulators.ps1 -Root <root> -FillMirror) if a download was not written through to the NAS.
  Never point -Root at a cabinet's own folder: it is a test install.
.EXAMPLE
  tools\Test-EmulatorInstall.ps1 -Root E:\AM-InstallTest
  tools\Test-EmulatorInstall.ps1 -Root E:\AM-LockTest -Latest -UpdateLock
  tools\Test-EmulatorInstall.ps1 -Root E:\AM-InstallTest -Only retroarch,ppsspp -NoInstall
#>
param(
  [Parameter(Mandatory)][string]$Root,
  [string[]]$Only,
  [switch]$Latest,
  [switch]$UpdateLock,
  [switch]$NoInstall,              # test what is already in <root>\emulators
  [switch]$NoMirror,
  [string]$Catalog,
  [string]$Lock,
  [int]$SmokeSeconds = 20
)
$ErrorActionPreference = 'Stop'
if (-not $Catalog) { $Catalog = Join-Path (Split-Path $PSScriptRoot) 'catalog\emulators.json' }
if (-not $Lock) { $Lock = Join-Path (Split-Path $Catalog) 'emulators.lock.json' }
$cat = @((Get-Content -LiteralPath $Catalog -Raw | ConvertFrom-Json).emulators | Where-Object { $_.install })
if ($Only) { $o = @($Only | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() }); $cat = @($cat | Where-Object { $o -contains $_.id }) }
New-Item -ItemType Directory -Force $Root | Out-Null
$Root = (Resolve-Path -LiteralPath $Root).Path
$emus = Join-Path $Root 'emulators'
$upd = Join-Path $PSScriptRoot 'Update-Emulators.ps1'

function Test-Pe([string]$p) {
  # a Windows x64 / x86 program: MZ header, PE signature, machine type
  $b = [IO.File]::ReadAllBytes($p)
  if ($b.Length -lt 0x100 -or $b[0] -ne 0x4D -or $b[1] -ne 0x5A) { return $null }
  $o = [BitConverter]::ToInt32($b, 0x3C)
  if ($o -lt 0 -or $o + 6 -gt $b.Length -or [Text.Encoding]::ASCII.GetString($b, $o, 4) -ne "PE`0`0") { return $null }
  switch ([BitConverter]::ToUInt16($b, $o + 4)) { 0x8664 { 'x64' } 0x14c { 'x86' } 0xAA64 { 'arm64' } default { 'other' } }
}
function Invoke-Smoke([string]$exe, $s) {
  $psi = New-Object Diagnostics.ProcessStartInfo $exe, $s.args
  $psi.UseShellExecute = $false; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.CreateNoWindow = $true
  $psi.StandardOutputEncoding = [Text.Encoding]::UTF8; $psi.StandardErrorEncoding = [Text.Encoding]::UTF8
  $psi.WorkingDirectory = Split-Path $exe
  $p = [Diagnostics.Process]::Start($psi)
  $outT = $p.StandardOutput.ReadToEndAsync(); $errT = $p.StandardError.ReadToEndAsync()
  if (-not $p.WaitForExit($SmokeSeconds * 1000)) { try { $p.Kill() } catch { }; return @{ ok = $false; text = "no answer in $SmokeSeconds s (stopped)" } }
  $txt = ($outT.Result + "`n" + $errT.Result).Trim()
  $first = (@($txt -split "`r?`n" | Where-Object { $_.Trim() }) | Select-Object -First 1)
  $ok = [bool]($txt -match $s.expect)
  @{ ok = $ok; text = "exit $($p.ExitCode): $first" }
}

$rows = @()
foreach ($e in $cat) {
  Write-Host "=== $($e.id)"
  $log = ''
  if (-not $NoInstall) {
    $a = @{ Root = $Root; Update = $e.id; Catalog = $Catalog; Lock = $Lock }
    if ($Latest) { $a.Latest = $true }
    if ($NoMirror) { $a.NoMirror = $true }
    $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'   # its errors are read from the log, not thrown here
    $log = (& powershell -NoProfile -ExecutionPolicy Bypass -File $upd @(foreach ($k in $a.Keys) { if ($a[$k] -is [bool]) { "-$k" } else { "-$k"; $a[$k] } }) 2>&1 | ForEach-Object { "$_" } | Out-String)
    $ErrorActionPreference = $eap
    Write-Host $log.TrimEnd()
  }
  # where it went: the folder whose am-install.json names this emulator
  $rec = $null; $dir = $null
  foreach ($d in @(Get-ChildItem -LiteralPath $emus -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $e.folder })) {
    $j = Join-Path $d.FullName 'am-install.json'
    if (Test-Path -LiteralPath $j) { $r0 = Get-Content -LiteralPath $j -Raw | ConvertFrom-Json; if ($r0.id -eq $e.id) { $rec = $r0; $dir = $d.FullName } }
  }
  $row = [ordered]@{ id = $e.id; name = $e.name; version = $null; source = $null; size = 0; sha256 = $null; files = 0; exe = $null; test = $null; result = 'FAIL'; detail = $null }
  if (-not $rec) {
    $row.detail = (@($log -split "`r?`n" | Where-Object { $_ -match 'fail|error|not reachable|refused|cannot|exception|no download|kept on the NAS' -and $_ -notmatch '^\s*(At |\+|CategoryInfo|FullyQualifiedErrorId)' }) | Select-Object -First 2) -join ' / '
    if (-not $row.detail) { $row.detail = 'not installed' }
    $rows += [pscustomobject]$row; continue
  }
  $row.version = $rec.version
  $row.source = (@($rec.files | ForEach-Object { $_.url }) | Select-Object -First 1)
  if (-not $row.source) { $row.source = 'NAS mirror: ' + (@($rec.files)[0].file) }
  $row.size = (@($rec.files | ForEach-Object { [long]$_.size }) | Measure-Object -Sum).Sum
  $row.sha256 = (@($rec.files)[0]).sha256
  $row.files = @($rec.files).Count
  $exe = Join-Path $dir $e.exe
  $pe = if (Test-Path -LiteralPath $exe) { Test-Pe $exe } else { $null }
  $row.exe = if ($pe) { "$($e.exe) ($pe)" } else { "$($e.exe) missing" }
  if (-not $pe) { $row.detail = 'the exe is missing or not a Windows program'; $rows += [pscustomobject]$row; continue }
  if ($rec.missingCores) { $row.detail = 'cores not in this RetroArch: ' + ($rec.missingCores -join ', ') }
  if ($e.smoke) {
    $s = Invoke-Smoke $exe $e.smoke
    $row.test = "$($e.exe) $($e.smoke.args)"
    $row.result = if ($s.ok) { 'PASS' } else { 'FAIL' }
    $row.detail = (@($row.detail, $s.text) | Where-Object { $_ }) -join '; '
  } else {
    $row.test = 'exe present, Windows program (no windowless start)'
    $row.result = 'PASS'
  }
  $rows += [pscustomobject]$row
}

# the table
$md = New-Object Collections.Generic.List[string]
$md.Add("# Emulator fresh install test"); $md.Add('')
$md.Add("$(Get-Date -Format 'yyyy-MM-dd HH:mm') on $env:COMPUTERNAME into $Root, $(if ($Latest) { 'newest releases' } else { 'the tested builds in the lock' }).") ; $md.Add('')
$md.Add('| Emulator | Version | Source | Size | SHA-256 | Install result |'); $md.Add('|---|---|---|---:|---|---|')
foreach ($r in $rows) {
  $sz = if ($r.size) { '{0:N1} MB' -f ($r.size / 1MB) } else { '-' }
  $res = "$($r.result)$(if ($r.test) { ': ' + $r.test })$(if ($r.detail) { ' - ' + $r.detail })" -replace '\|', '/'
  $md.Add("| $($r.id) | $($r.version) | $($r.source)$(if ($r.files -gt 1) { " (+$($r.files - 1) more)" }) | $sz | $(if ($r.sha256) { $r.sha256.Substring(0, 16) + '...' } else { '-' }) | $res |")
}
[IO.File]::WriteAllText((Join-Path $Root 'emulator-install-report.md'), ($md -join "`n") + "`n", (New-Object Text.UTF8Encoding($false)))
[IO.File]::WriteAllText((Join-Path $Root 'emulator-install-report.json'), ($rows | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding($false)))
$md | ForEach-Object { Write-Host $_ }
$pass = @($rows | Where-Object { $_.result -eq 'PASS' }).Count
Write-Host "emulator install test: $pass of $($rows.Count) passed (report: $(Join-Path $Root 'emulator-install-report.md'))"

# write the passing ones into the lock
if ($UpdateLock) {
  $lk = [ordered]@{}
  if (Test-Path -LiteralPath $Lock) { $old = Get-Content -LiteralPath $Lock -Raw | ConvertFrom-Json; foreach ($p in $old.emulators.PSObject.Properties) { $lk[$p.Name] = $p.Value } }
  $n = 0
  foreach ($r in @($rows | Where-Object { $_.result -eq 'PASS' })) {
    $e = $cat | Where-Object { $_.id -eq $r.id }
    $dir = @(Get-ChildItem -LiteralPath $emus -Directory | Where-Object { $_.Name -match $e.folder -and (Test-Path -LiteralPath (Join-Path $_.FullName 'am-install.json')) } | Where-Object { (Get-Content -LiteralPath (Join-Path $_.FullName 'am-install.json') -Raw | ConvertFrom-Json).id -eq $r.id }) | Select-Object -First 1
    $rec = Get-Content -LiteralPath (Join-Path $dir.FullName 'am-install.json') -Raw | ConvertFrom-Json
    $lk[$r.id] = [ordered]@{
      version = $rec.version; tag = $rec.tag
      tested = "$(Get-Date -Format 'yyyy-MM-dd') ${env:COMPUTERNAME}: $($r.test)$(if ($r.detail) { ' - ' + $r.detail })"
      files = @(foreach ($f in $rec.files) { [ordered]@{ name = $f.name; url = $f.url; file = $f.file; sha256 = $f.sha256; size = [long]$f.size } })
    }
    $n++
  }
  # written by hand, one line per file, so a lock change reads well in a diff
  $j = { param($v) (ConvertTo-Json $v -Compress -Depth 4) -replace '\\u003c', '<' -replace '\\u003e', '>' -replace '\\u0027', "'" -replace '\\u0026', '&' }
  $L = New-Object Collections.Generic.List[string]
  $L.Add('{')
  $L.Add(' "_comment": ' + (& $j 'The tested emulator builds every fresh install uses (tools/Update-Emulators.ps1 -Root <root> -All; -Latest ignores this file). Written by tools/Test-EmulatorInstall.ps1 -Latest -UpdateLock after each one installed and passed its test. url null = kept on the NAS mirror only.') + ',')
  $L.Add(' "updated": ' + (& $j (Get-Date -Format s)) + ',')
  $L.Add(' "emulators": {')
  $keys = @($lk.Keys | Sort-Object)
  for ($i = 0; $i -lt $keys.Count; $i++) {
    $v = $lk[$keys[$i]]
    $L.Add('  ' + (& $j $keys[$i]) + ': { "version": ' + (& $j ([string]$v.version)) + ', "tag": ' + (& $j ([string]$v.tag)) + ', "tested": ' + (& $j ([string]$v.tested)) + ', "files": [')
    $fs = @($v.files)
    for ($k = 0; $k -lt $fs.Count; $k++) {
      $f = $fs[$k]
      $L.Add('    ' + (& $j ([ordered]@{ name = [string]$f.name; url = $(if ($f.url) { [string]$f.url } else { $null }); file = [string]$f.file; sha256 = [string]$f.sha256; size = [long]$f.size })) + $(if ($k -lt $fs.Count - 1) { ',' }))
    }
    $L.Add('  ]}' + $(if ($i -lt $keys.Count - 1) { ',' }))
  }
  $L.Add(' }'); $L.Add('}')
  [IO.File]::WriteAllText($Lock, ($L -join "`n") + "`n", (New-Object Text.UTF8Encoding($false)))
  Write-Host "lock: $n emulator(s) written to $Lock"
}
