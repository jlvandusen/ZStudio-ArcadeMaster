<#
  Point the frontend's lists at the cabinet's game library (tools\Build-RomLibrary.py builds it).
  For every system that has a library folder, the list's games folder (<retrofe>\collections\<system>\roms, a folder
  link) is pointed at <library>\<system>. Only the link is replaced: no game file is touched or removed. A system whose
  launcher finds the game by name in the emulator's own folder (no %ITEM_FILEPATH%, e.g. Model 2) is left as it is.
  The old targets are kept in <manifest>\library-links.json; -Revert puts them back.
    powershell -ExecutionPolicy Bypass -File tools\Use-RomLibrary.ps1 -RetroFE D:\ArcadeMaster\frontend\CORE-am
        -ManifestDir D:\ArcadeMaster\manifest [-Library F:\ArcadeMaster\library\roms] [-Revert] [-WhatIf]
#>
param(
    [Parameter(Mandatory)][string]$RetroFE,
    [Parameter(Mandatory)][string]$ManifestDir,
    [string]$Library = 'F:\ArcadeMaster\library\roms',
    [switch]$Revert,
    [switch]$WhatIf
)
$ErrorActionPreference = 'Stop'
$save = Join-Path $ManifestDir 'library-links.json'
$old = @{}
if (Test-Path $save) { (Get-Content $save -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $old[$_.Name] = $_.Value } }

function Set-Link([string]$Path, [string]$Target) {
    if ($WhatIf) { "  would link $Path -> $Target"; return }
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($item) {
        if (-not $item.LinkType) { "  skipped (a real folder, not a link): $Path"; return }
        cmd /c rmdir "$Path" | Out-Null          # removes the link only, never what it points at
    }
    cmd /c mklink /J "$Path" "$Target" | Out-Null
    "  $Path -> $Target"
}

if ($Revert) {
    foreach ($k in @($old.Keys)) { Set-Link (Join-Path $RetroFE "collections\$k\roms") $old[$k]; $old.Remove($k) }
    if (-not $WhatIf) { $old | ConvertTo-Json | Set-Content $save -Encoding UTF8 }
    return
}

foreach ($dir in Get-ChildItem -LiteralPath $Library -Directory) {
    $sys = $dir.Name
    $coll = Join-Path $RetroFE "collections\$sys"
    $conf = Join-Path $coll 'settings.conf'
    if (-not (Test-Path $conf)) { "  no list yet: $sys"; continue }
    $launcher = (Select-String -LiteralPath $conf -Pattern '^\s*launcher\s*=\s*(.+)$' | Select-Object -First 1).Matches.Groups[1].Value.Trim()
    $launcher = $launcher -replace '%ITEM_COLLECTION_NAME%', $sys
    $lconf = Join-Path $RetroFE "launchers.windows\$launcher.conf"
    if (-not (Test-Path $lconf) -or -not (Select-String -LiteralPath $lconf -Pattern '%ITEM_FILEPATH%' -Quiet)) {
        "  left as it is (the emulator finds games by name): $sys"; continue
    }
    $roms = Join-Path $coll 'roms'
    $cur = Get-Item -LiteralPath $roms -Force -ErrorAction SilentlyContinue
    if ($cur -and $cur.LinkType -and ($cur.Target -join '') -eq $dir.FullName) { continue }
    if ($cur -and $cur.LinkType -and -not $old.ContainsKey($sys)) { $old[$sys] = ($cur.Target -join '') }
    Set-Link $roms $dir.FullName
}
if (-not $WhatIf) { $old | ConvertTo-Json | Set-Content $save -Encoding UTF8 }
