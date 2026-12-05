<#
.SYNOPSIS
  Packs the older emulators that exist only in the CoinOPS / Pipmick packs (MAME 0.196 / 0.215 / 0.231, the three
  RetroArch builds, Daphne, Dolphin Triforce, Supermodel, TeknoParrot, Pipmick WinUAE, Bit Wars, Model 2 ...) into
  <mirror>\<name>.zip on the NAS, each with <name>.manifest.json (size, SHA-256, file count, source path, what was left
  out), so a new cabinet gets them back with tools\Install-LegacyEmulators.ps1 (Update-Emulators -Legacy).
  catalog\legacy-emulators.json lists them and what is left out: game data (ROMs, Daphne video and framefiles, the
  TeknoParrot games and patches, installed PS3 / Wii U games), saves, states and caches. It only READS the live
  folders: nothing there is changed, and folder links are never followed.
  The zip is made in -Stage (local, default %TEMP%), checked, hashed, then copied to the NAS; a pack whose manifest
  already matches the source (same files, same bytes) is skipped unless -Force.
.EXAMPLE
  tools\Export-LegacyEmulators.ps1 -Build R:\ArcadeMaster\frontend\LEGENDS-am -DryRun
  tools\Export-LegacyEmulators.ps1 -Build R:\ArcadeMaster\frontend\LEGENDS-am
  tools\Export-LegacyEmulators.ps1 -Build R:\ArcadeMaster\frontend\LEGENDS-am -Only mame,Daphne
#>
param(
  [Parameter(Mandatory)][string]$Build,          # the frontend build whose emulators folder holds them
  [string]$Root,                                 # the ArcadeMaster folder (default: two levels above -Build)
  [string]$Out,                                  # default: the legacy catalog's "mirror"
  [string]$Catalog,
  [string[]]$Only,
  [string]$Stage = $env:TEMP,
  [switch]$DryRun,
  [switch]$Force
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (-not $Catalog) { $Catalog = Join-Path (Split-Path $PSScriptRoot) 'catalog\legacy-emulators.json' }
$lc = Get-Content -LiteralPath $Catalog -Raw | ConvertFrom-Json
if (-not $Out) { $Out = [string]$lc.mirror }
$Build = (Resolve-Path -LiteralPath $Build).Path
if (-not $Root) { $Root = Split-Path (Split-Path $Build) }
$sevenZip = @('C:\Program Files\7-Zip\7z.exe', 'C:\Program Files (x86)\7-Zip\7z.exe') | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $sevenZip) { throw '7-Zip is needed (Install-Prerequisites installs it)' }
$list = @($lc.emulators)
if ($Only) { $o = @($Only | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() }); $list = @($list | Where-Object { $o -contains $_.name }) }
$rp = [IO.FileAttributes]::ReparsePoint

# every file under $dir that is packed, and what is left out (with its size); links are listed, never followed
function Get-PackList([string]$src, $e) {
  $dirRx = @(@($lc.excludeDirs) + @($e.excludeDirs) | Where-Object { $_ } | ForEach-Object { New-Object regex ($_, 'IgnoreCase') })
  $pathRx = @(@($e.excludePaths) | Where-Object { $_ } | ForEach-Object { New-Object regex ($_, 'IgnoreCase') })
  $ext = @(@($lc.excludeExt) | ForEach-Object { $_.ToLower() })
  $files = New-Object Collections.Generic.List[string]; $bytes = [long]0
  $left = New-Object Collections.Generic.List[object]; $links = New-Object Collections.Generic.List[string]
  $extLeft = @{}
  function Measure-Tree([string]$d) {
    $b = [long]0; $n = 0
    foreach ($x in [IO.Directory]::EnumerateFileSystemEntries($d)) {
      $a = [IO.File]::GetAttributes($x)
      if ($a -band $rp) { continue }
      if ($a -band [IO.FileAttributes]::Directory) { $m = Measure-Tree $x; $b += $m[0]; $n += $m[1] } else { $b += (New-Object IO.FileInfo $x).Length; $n++ }
    }
    , @($b, $n)
  }
  # \\?\: packs hold paths longer than 260 characters (Bit Wars' bezel configs)
  $srcL = '\\?\' + $src
  $stack = New-Object Collections.Generic.Stack[string]; $stack.Push($srcL)
  while ($stack.Count) {
    $d = $stack.Pop()
    foreach ($x in [IO.Directory]::EnumerateFileSystemEntries($d)) {
      $rel = $x.Substring($srcL.Length).TrimStart('\')
      $a = [IO.File]::GetAttributes($x)
      if ($a -band $rp) { $links.Add($rel); continue }
      $leaf = [IO.Path]::GetFileName($x)
      if ($a -band [IO.FileAttributes]::Directory) {
        if (@($dirRx | Where-Object { $_.IsMatch($leaf) }).Count -or @($pathRx | Where-Object { $_.IsMatch($rel) }).Count) {
          $m = Measure-Tree $x; $left.Add([ordered]@{ path = $rel; bytes = $m[0]; files = $m[1] }); continue
        }
        $stack.Push($x); continue
      }
      $fx = [IO.Path]::GetExtension($leaf).ToLower()
      $len = (New-Object IO.FileInfo $x).Length
      if ($ext -contains $fx -or @($pathRx | Where-Object { $_.IsMatch($rel) }).Count) {
        if (-not $extLeft[$fx]) { $extLeft[$fx] = @([long]0, 0) }; $extLeft[$fx] = @(($extLeft[$fx][0] + $len), ($extLeft[$fx][1] + 1)); continue
      }
      $files.Add($rel); $bytes += $len
    }
  }
  foreach ($k in $extLeft.Keys) { $left.Add([ordered]@{ path = "*$k files"; bytes = $extLeft[$k][0]; files = $extLeft[$k][1] }) }
  @{ files = $files; bytes = $bytes; left = $left; links = $links }
}

$index = @()
$okDir = $true; if (-not $DryRun) { try { New-Item -ItemType Directory -Force $Out | Out-Null } catch { $okDir = $false } }
if (-not $okDir) { throw "cannot write to $Out (the NAS is not reachable?)" }
foreach ($e in $list) {
  $src = if ($e.base -eq 'root') { Join-Path $Root $e.path } else { Join-Path (Join-Path $Build 'emulators') $e.path }
  Write-Host "=== $($e.name)  ($src)"
  if (-not (Test-Path -LiteralPath $src)) { Write-Host "  not on this PC - skipped"; continue }
  $src = (Get-Item -LiteralPath $src).FullName.TrimEnd('\')
  $miss = @($e.exes | Where-Object { -not (Test-Path -LiteralPath (Join-Path $src $_)) })
  if ($miss) { Write-Host "  missing: $($miss -join ', ') - skipped"; continue }
  $p = Get-PackList $src $e
  $leftB = ($p.left | ForEach-Object { $_.bytes } | Measure-Object -Sum).Sum
  Write-Host ("  pack {0:N0} files, {1:N2} GB; left out {2:N2} GB: {3}" -f $p.files.Count, ($p.bytes / 1GB), ($leftB / 1GB), (($p.left | Sort-Object { -$_.bytes } | Select-Object -First 6 | ForEach-Object { '{0} ({1:N2} GB)' -f $_.path, ($_.bytes / 1GB) }) -join ', '))
  if ($p.links.Count) { Write-Host "  folder links not followed: $(($p.links | Select-Object -First 5) -join ', ')" }
  $safe = $e.name -replace '[^\w.\-]', '_'
  $zip = Join-Path $Out "$safe.zip"; $man = Join-Path $Out "$safe.manifest.json"
  if ($DryRun) {
    $big = $p.files | ForEach-Object { New-Object IO.FileInfo ('\\?\' + (Join-Path $src $_)) } | Sort-Object Length -Descending | Select-Object -First 5
    $big | ForEach-Object { Write-Host ("    {0,8:N1} MB  {1}" -f ($_.Length / 1MB), $_.FullName.Substring($src.Length + 5)) }
    continue
  }
  if (-not $Force -and (Test-Path -LiteralPath $man) -and (Test-Path -LiteralPath $zip)) {
    $old = Get-Content -LiteralPath $man -Raw | ConvertFrom-Json
    if ([long]$old.sourceBytes -eq $p.bytes -and [int]$old.files -eq $p.files.Count -and (Get-Item -LiteralPath $zip).Length -eq [long]$old.zipSize) { Write-Host "  already packed ($zip) - same files"; $index += $old; continue }
  }
  $tmpDir = Join-Path $Stage ("am-legacy-" + $safe); New-Item -ItemType Directory -Force $tmpDir | Out-Null
  $lst = Join-Path $tmpDir 'files.txt'; $tz = Join-Path $tmpDir "$safe.zip"
  if (Test-Path -LiteralPath $tz) { Remove-Item -LiteralPath $tz -Force }
  [IO.File]::WriteAllLines($lst, $p.files, (New-Object Text.UTF8Encoding($false)))
  Push-Location -LiteralPath $src
  try { & $sevenZip a -tzip -mx=1 -mmt=on -scsUTF-8 -bd $tz "@$lst" | Out-Null; $code = $LASTEXITCODE } finally { Pop-Location }
  if ($code) { throw "7-Zip could not pack $($e.name) (exit $code)" }
  & $sevenZip t $tz -bd | Out-Null; if ($LASTEXITCODE) { throw "the new $($e.name) zip failed its own test" }
  $sha = (Get-FileHash -LiteralPath $tz -Algorithm SHA256).Hash.ToLower(); $zs = (Get-Item -LiteralPath $tz).Length
  Copy-Item -LiteralPath $tz "$zip.part" -Force
  if ((Get-Item -LiteralPath "$zip.part").Length -ne $zs) { throw "copy to $zip came out a different size" }
  Move-Item -LiteralPath "$zip.part" $zip -Force
  $vers = [ordered]@{}; foreach ($x in $e.exes) { $vi = (Get-Item -LiteralPath (Join-Path $src $x)).VersionInfo; $vers[$x] = (@($vi.ProductVersion, $vi.FileVersion) | Where-Object { $_ } | Select-Object -First 1) }
  $m = [ordered]@{
    name = $e.name; path = $e.path; base = $(if ($e.base) { $e.base } else { 'build' }); source = $src; host = $env:COMPUTERNAME; packed = (Get-Date -Format s)
    exes = $vers; files = $p.files.Count; sourceBytes = $p.bytes; zip = "$safe.zip"; zipSize = $zs; sha256 = $sha
    leftOut = @($p.left | Sort-Object { -$_.bytes }); linksNotFollowed = @($p.links); note = $e.note
  }
  [IO.File]::WriteAllText($man, ($m | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
  if ($e.alsoMirror -and $lc.emulatorMirror) {
    $am = Join-Path $lc.emulatorMirror $e.alsoMirror
    if (-not (Test-Path -LiteralPath $am)) { New-Item -ItemType Directory -Force (Split-Path $am) | Out-Null; Copy-Item -LiteralPath $tz "$am.part" -Force; Move-Item -LiteralPath "$am.part" $am -Force; Write-Host "  also on the emulator mirror: $am" }
  }
  Remove-Item -LiteralPath $tz, $lst -Force; Remove-Item -LiteralPath $tmpDir -Force -ErrorAction SilentlyContinue
  Write-Host ("  PACKED {0}: {1:N0} files, zip {2:N2} GB, SHA-256 {3}" -f $zip, $p.files.Count, ($zs / 1GB), $sha)
  $index += [pscustomobject]$m
}
if (-not $DryRun -and $index) {
  # the index of every pack in the folder (packs made earlier keep their line)
  $all = [ordered]@{}
  $ix = Join-Path $Out 'index.json'
  if (Test-Path -LiteralPath $ix) { foreach ($x in @((Get-Content -LiteralPath $ix -Raw | ConvertFrom-Json).packs)) { $all[$x.name] = $x } }
  foreach ($x in $index) { $all[$x.name] = [ordered]@{ name = $x.name; zip = $x.zip; zipSize = $x.zipSize; sha256 = $x.sha256; files = $x.files; sourceBytes = $x.sourceBytes; source = $x.source; path = $x.path; base = $x.base; packed = $x.packed } }
  [IO.File]::WriteAllText($ix, (@{ updated = (Get-Date -Format s); packs = @($all.Values) } | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding($false)))
  Write-Host "legacy emulators: $($index.Count) pack(s) in $Out (index.json)"
}
