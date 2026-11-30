<#
.SYNOPSIS
  Keeps a cabinet's ArcadeMaster.exe (the launcher: setup, updates, the start of everything) in step with the repo, the
  way Update-AmPanel.ps1 does for AmPanel. Before this, a change to src\launcher reached a cabinet only when somebody
  ran Build-Launcher.ps1 by hand: the 2P stand-up still ran the 26 Nov build on 29 Nov (James: "arcademaster exe still
  shows 11/26 4:36pm"). The boot (Start-ArcadeMaster) runs it:

  - key = a fingerprint of src\launcher\*.cs and Build-Launcher.ps1 (line endings do not count);
    <ArcadeMaster>\ArcadeMaster.build.txt records the key that is installed
  - same key: nothing happens
  - new key: Build-Launcher.ps1 compiles dist\ArcadeMaster.exe and it is staged as <ArcadeMaster>\ArcadeMaster.exe.new.
    The running launcher cannot be overwritten; it swaps .new in itself at its next start (SwapInStagedExe). A compile
    that fails changes nothing.
  - a cabinet without ArcadeMaster.exe next to the manifest folder is left alone
.EXAMPLE
  tools\Update-Launcher.ps1 -ManifestDir D:\ArcadeMaster\manifest
  tools\Update-Launcher.ps1 -ManifestDir D:\ArcadeMaster\manifest -Show
#>
param(
  [Parameter(Mandatory)][string]$ManifestDir,
  [switch]$Show,
  [switch]$Force
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
$amRoot = Split-Path $ManifestDir
$exe = Join-Path $amRoot 'ArcadeMaster.exe'
$stamp = Join-Path $amRoot 'ArcadeMaster.build.txt'
if (-not (Test-Path $exe)) { if ($Show) { Write-Host "ArcadeMaster.exe is not installed in $amRoot" }; return }

$parts = @(Get-ChildItem (Join-Path $repo 'src\launcher') -Filter *.cs -File | Sort-Object Name) + @(Get-Item (Join-Path $PSScriptRoot 'Build-Launcher.ps1'))
$sha = [Security.Cryptography.SHA1]::Create(); $all = New-Object IO.MemoryStream
foreach ($p in $parts) {
  $b = [Text.Encoding]::UTF8.GetBytes($p.Name + "`n"); $all.Write($b, 0, $b.Length)
  $c = [Text.Encoding]::UTF8.GetBytes(([IO.File]::ReadAllText($p.FullName) -replace "`r", '')); $all.Write($c, 0, $c.Length)
}
$key = (-join ($sha.ComputeHash($all.ToArray()) | ForEach-Object { $_.ToString('x2') })).Substring(0, 10)
$have = if (Test-Path $stamp) { ((Get-Content $stamp | Where-Object { $_ -match '^key=' } | Select-Object -First 1) -replace '^key=', '').Trim() } else { '' }
if ($Show) { Write-Host "ArcadeMaster.exe: installed $(if ($have) { $have } else { 'unknown' }), repo wants $key"; return }
if ($have -eq $key -and -not $Force) { return }

$built = Join-Path $repo 'dist\ArcadeMaster.exe'
try { $null = & (Join-Path $PSScriptRoot 'Build-Launcher.ps1') 6>&1 2>&1 }
catch { Write-Host "ArcadeMaster.exe $key not built ($($_.Exception.Message)) - the installed one stays"; return }
if (-not (Test-Path $built)) { Write-Host "ArcadeMaster.exe $key not built - the installed one stays"; return }
Copy-Item $built "$exe.new" -Force
# a release install has no git: '& git' would throw here, the stamp was never written and every boot built it again
$commit = if (Get-Command git -ErrorAction SilentlyContinue) { "$(& git -C $repo rev-parse --short HEAD 2>$null)".Trim() } else { '' }
Set-Content $stamp "key=$key`r`nstaged=$(Get-Date -Format s)`r`ncommit=$commit" -Encoding ascii
Write-Host "ArcadeMaster.exe $key staged (was $(if ($have) { $have } else { 'unknown' })) - used from the next start"
