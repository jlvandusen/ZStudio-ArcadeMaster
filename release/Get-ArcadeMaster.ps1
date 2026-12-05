<#
.SYNOPSIS
  ArcadeMaster in one file: downloads the latest release, checks it, unpacks it and installs it. This is the only
  file a new PC needs.
    powershell -ExecutionPolicy Bypass -File Get-ArcadeMaster.ps1
    powershell -ExecutionPolicy Bypass -File Get-ArcadeMaster.ps1 -Root D:\ArcadeMaster -Cabinet racing
  1. the release: the latest GitHub release of jlvandusen/ZStudio-ArcadeMaster (its SHA-256 is checked), or a zip /
     a folder of zips given with -From (the studio's NAS: Z:\ArcadeMaster\releases), so a cabinet with no internet
     installs too
  2. unpacked into -Root (default: <the fixed drive with the most free space>:\ArcadeMaster). An install that is
     there already is updated in place: games, BIOS, saves, the manifest and settings are never touched.
  3. tools\Install-ArcadeMaster.ps1 runs: runtimes, emulators, game folders, BIOS, controls, lists, the check.
     Every other parameter (-Cabinet, -BiosFrom, -Check, -DefenderExclusion ...) is passed on to it.
  GPL-3.0: https://github.com/jlvandusen/ZStudio-ArcadeMaster
#>
param(
  [string]$Root,
  [string]$From,                    # a release zip, or a folder holding them (the newest is used)
  [string]$Repo = 'jlvandusen/ZStudio-ArcadeMaster',
  [Parameter(ValueFromRemainingArguments)]$Rest
)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
function Say([string]$m) { Write-Host $m }

if (-not $Root) {
  $disks = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Sort-Object FreeSpace -Descending)
  $pick = $disks | Where-Object { $_.DeviceID -ne $env:SystemDrive } | Select-Object -First 1
  if (-not $pick -or $pick.FreeSpace -lt 60GB) { $pick = $disks | Select-Object -First 1 }
  $Root = "$($pick.DeviceID)\ArcadeMaster"
  Say ("Installing into {0} ({1:N0} GB free). Use -Root to choose another folder." -f $Root, ($pick.FreeSpace / 1GB))
}
$tmp = Join-Path $env:TEMP ("am-release-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Force $tmp | Out-Null

# 1. the release zip and its checksum
$zip = $null; $sha = $null
if ($From) {
  if (Test-Path $From -PathType Container) { $zip = Get-ChildItem $From -Filter 'ArcadeMaster-*-win64.zip' -Recurse | Sort-Object LastWriteTime -Descending | Select-Object -First 1 -Expand FullName }
  else { $zip = $From }
  if (-not $zip -or -not (Test-Path $zip)) { throw "no ArcadeMaster-*-win64.zip in $From" }
  if (Test-Path "$zip.sha256") { $sha = ((Get-Content "$zip.sha256" -Raw) -split '\s+')[0] }
  Say "release: $zip"
} else {
  $rel = Invoke-RestMethod "https://api.github.com/repos/$Repo/releases/latest" -Headers @{ 'User-Agent' = 'ArcadeMaster-installer' }
  $asset = $rel.assets | Where-Object { $_.name -like 'ArcadeMaster-*-win64.zip' } | Select-Object -First 1
  if (-not $asset) { throw "the latest release ($($rel.tag_name)) has no ArcadeMaster-*-win64.zip" }
  $shaAsset = $rel.assets | Where-Object { $_.name -eq "$($asset.name).sha256" } | Select-Object -First 1
  $zip = Join-Path $tmp $asset.name
  Say ("downloading {0} ({1:N0} MB) ..." -f $asset.name, ($asset.size / 1MB))
  Invoke-WebRequest $asset.browser_download_url -OutFile $zip -UseBasicParsing
  if ($shaAsset) {
    $c = (Invoke-WebRequest $shaAsset.browser_download_url -UseBasicParsing).Content
    if ($c -is [byte[]]) { $c = [Text.Encoding]::ASCII.GetString($c) }   # GitHub serves .sha256 as bytes
    $sha = ($c.Trim() -split '\s+')[0]
  }
  elseif ($asset.digest -match 'sha256:(\w+)') { $sha = $Matches[1] }
}
if ($sha) {
  $got = (Get-FileHash $zip -Algorithm SHA256).Hash
  if ($got -ne $sha.ToUpper()) { throw "checksum does not match ($got, expected $sha): the download is damaged - run again" }
  Say 'checksum ok'
} else { Say 'note: no checksum published for this zip' }

# 2. unpack: the zip holds one folder, ArcadeMaster\
Say 'unpacking ...'
Expand-Archive $zip (Join-Path $tmp 'x') -Force
$top = Get-ChildItem (Join-Path $tmp 'x') -Directory | Select-Object -First 1
New-Item -ItemType Directory -Force $Root | Out-Null
# what belongs to the person is never overwritten: games, BIOS, saves, the manifest, the frontend's settings
$keep = @('library', 'bios', 'saves', 'manifest', 'emulators')
foreach ($item in Get-ChildItem $top.FullName -Force) {
  if ($keep -contains $item.Name -and (Test-Path (Join-Path $Root $item.Name))) { continue }
  if ($item.PSIsContainer) {
    $code = (Start-Process robocopy -ArgumentList @("`"$($item.FullName)`"", "`"$(Join-Path $Root $item.Name)`"", '/E', '/XJ', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/XF', 'settings.conf', 'controls.conf', '/R:1', '/W:1') -Wait -PassThru -NoNewWindow).ExitCode
    if ($code -ge 8) { throw "copying $($item.Name) failed (robocopy $code)" }
  } else { Copy-Item $item.FullName (Join-Path $Root $item.Name) -Force }
}
# a first install has no settings yet: take the release's
foreach ($f in 'frontend\ArcadeMaster\settings.conf', 'frontend\ArcadeMaster\controls.conf') {
  if (-not (Test-Path (Join-Path $Root $f)) -and (Test-Path (Join-Path $top.FullName $f))) { Copy-Item (Join-Path $top.FullName $f) (Join-Path $Root $f) }
}
# the download folder: deleted with the release's own Remove-AmTree, which never follows a folder link
$amfs = Join-Path $Root 'repo\tools\lib\AmFs.ps1'
if (Test-Path $amfs) { . $amfs; try { Remove-AmTree $tmp } catch { } }
Say "unpacked into $Root"

# 3. install
$inst = Join-Path $Root 'repo\tools\Install-ArcadeMaster.ps1'
if (-not (Test-Path $inst)) { throw "$inst is missing: this release is older than the installer - use its Install.ps1" }
$argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $inst, '-Root', $Root) + @($Rest)
& powershell @argv
exit $LASTEXITCODE
