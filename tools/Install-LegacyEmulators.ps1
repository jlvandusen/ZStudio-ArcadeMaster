<#
.SYNOPSIS
  Restores the older CoinOPS / Pipmick emulators (MAME 0.196 / 0.215 / 0.231, RetroArchPlus / SEGA / Xiso, Daphne,
  Dolphin Triforce, Supermodel, TeknoParrot, Pipmick WinUAE, Bit Wars ...) from the packs that
  tools\Export-LegacyEmulators.ps1 made on the NAS, into <root>\frontend\<build>\emulators\<name>, so the LEGENDS lists
  that still name them work on a new cabinet. Also run by: tools\Update-Emulators.ps1 -Root <root> -All -Legacy.
  - each zip is checked against its manifest's SHA-256 before it is unpacked;
  - a pack whose folder already has its program is skipped; files already there are never overwritten (7-Zip -aos);
  - packs with base "root" (Model 2) are installed by Update-Emulators from the emulator catalog, not here;
  - game data was never packed: ROMs, Daphne video, TeknoParrot games come from the game staging guide.
.EXAMPLE
  tools\Install-LegacyEmulators.ps1 -Root C:\ArcadeMaster -Build LEGENDS-am
  tools\Install-LegacyEmulators.ps1 -Root C:\ArcadeMaster -Build LEGENDS-am -Only mame,Daphne -DryRun
#>
param(
  [Parameter(Mandatory)][string]$Root,
  [string]$Build = 'LEGENDS-am',
  [string]$From,                                 # default: the legacy catalog's "mirror"
  [string]$Catalog,
  [string[]]$Only,
  [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
if (-not $Catalog) { $Catalog = Join-Path (Split-Path $PSScriptRoot) 'catalog\legacy-emulators.json' }
$lc = Get-Content -LiteralPath $Catalog -Raw | ConvertFrom-Json
if (-not $From) { $From = [string]$lc.mirror }
$sevenZip = @('C:\Program Files\7-Zip\7z.exe', 'C:\Program Files (x86)\7-Zip\7z.exe') | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $sevenZip) { throw '7-Zip is needed (Install-Prerequisites installs it)' }
$reach = $false; try { $reach = Test-Path -LiteralPath $From } catch { }
if (-not $reach) { Write-Host "legacy emulators: $From is not reachable (the NAS) - nothing restored"; return }
$emus = Join-Path (Join-Path (Join-Path $Root 'frontend') $Build) 'emulators'
$list = @($lc.emulators)
if ($Only) { $o = @($Only | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() }); $list = @($list | Where-Object { $o -contains $_.name }) }
$done = 0; $skipped = 0; $failed = @()
foreach ($e in $list) {
  if ($e.base -eq 'root') { Write-Host ("{0,-20} installed by Update-Emulators (catalog\emulators.json), not here" -f $e.name); continue }
  $safe = $e.name -replace '[^\w.\-]', '_'
  $zip = Join-Path $From "$safe.zip"; $man = Join-Path $From "$safe.manifest.json"
  if (-not (Test-Path -LiteralPath $zip) -or -not (Test-Path -LiteralPath $man)) { Write-Host ("{0,-20} no pack in $From (run tools\Export-LegacyEmulators.ps1 on a cabinet that has it)" -f $e.name); $failed += $e.name; continue }
  $m = Get-Content -LiteralPath $man -Raw | ConvertFrom-Json
  $dest = Join-Path $emus $e.path
  $exe = @($e.exes)[0]
  if (Test-Path -LiteralPath (Join-Path $dest $exe)) { Write-Host ("{0,-20} already in $dest" -f $e.name); $skipped++; continue }
  Write-Host ("{0,-20} {1:N0} files, {2:N2} GB zip -> $dest" -f $e.name, $m.files, ($m.zipSize / 1GB))
  if ($DryRun) { continue }
  try {
    if ((Get-Item -LiteralPath $zip).Length -ne [long]$m.zipSize) { throw "the zip is $((Get-Item -LiteralPath $zip).Length) bytes, the manifest says $($m.zipSize)" }
    $sha = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLower()
    if ($sha -ne $m.sha256) { throw "the zip's SHA-256 $sha is not the manifest's $($m.sha256)" }
    New-Item -ItemType Directory -Force $dest | Out-Null
    & $sevenZip x -aos -y "-o$dest" $zip -bd | Out-Null
    if ($LASTEXITCODE) { throw "7-Zip could not unpack it (exit $LASTEXITCODE)" }
    $miss = @($e.exes | Where-Object { -not (Test-Path -LiteralPath (Join-Path $dest $_)) })
    if ($miss) { throw "unpacked, but $($miss -join ', ') is missing" }
    Write-Host "  restored (SHA-256 checked)"; $done++
  } catch { Write-Host "  FAILED: $($_.Exception.Message)"; $failed += $e.name }
}
Write-Host "legacy emulators: $done restored, $skipped already there$(if ($failed) { '; not restored: ' + ($failed -join ', ') }) (into $emus)"
