<#
.SYNOPSIS
  Makes an emulator that the frontend reaches through a folder link (a junction onto another frontend's drive, such as
  E:\CORE-TYPE R on the 2P stand-up) ArcadeMaster's own, so its settings can be fixed without touching the other
  frontend. James 2026-11-29: "Copy to ArcadeMaster" for RetroArch, Supermodel, PPSSPP, Dolphin for LightGuns, Dolphin
  Triforce and PCSX2 1.4, whose controls were broken and lived on E:, which is never edited.

  <frontend>\emulators\<name> is a link -> it becomes a real folder:
    - files (the program, its settings) are copied
    - a subfolder bigger than -LinkOverMB (ROMs, discs, laserdisc videos) is not copied: it becomes a link back to the
      original, so no space is used and the game data stays where it is (mame-extended is 91 GB, almost all ROMs)
  The launchers do not change (they name emulators\<name>). The original is only read, never written or removed.
  <frontend>\emulators\<name>.am-adopted.json records where it came from; -Undo removes the copy and puts the link back.
.EXAMPLE
  tools\Adopt-Emulator.ps1 -RetroFE D:\ArcadeMaster\frontend\CORE-am -Name Supermodel -WhatIf
  tools\Adopt-Emulator.ps1 -RetroFE D:\ArcadeMaster\frontend\CORE-am -Name Supermodel, PPSSPP
  tools\Adopt-Emulator.ps1 -RetroFE D:\ArcadeMaster\frontend\CORE-am -Name Supermodel -Undo
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [Parameter(Mandatory)][string[]]$Name,
  [int]$LinkOverMB = 300,
  [switch]$Undo,
  [switch]$WhatIf
)
$ErrorActionPreference = 'Stop'

function Get-FolderMB([string]$p) {
  # sizes only - links inside are not followed (they point at data counted elsewhere)
  $sum = 0L
  $stack = New-Object System.Collections.Stack; $stack.Push((Get-Item -LiteralPath $p))
  while ($stack.Count) {
    $d = $stack.Pop()
    foreach ($e in $d.EnumerateFileSystemInfos()) {
      if ($e.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
      if ($e -is [IO.DirectoryInfo]) { $stack.Push($e) } else { $sum += $e.Length }
    }
  }
  [math]::Round($sum / 1MB, 1)
}

# copies $src into $dst; a subfolder over the limit becomes a link to the original instead
function Copy-Adopted([string]$src, [string]$dst, [System.Collections.Generic.List[string]]$linked) {
  New-Item -ItemType Directory -Force $dst | Out-Null
  foreach ($e in (Get-Item -LiteralPath $src).EnumerateFileSystemInfos()) {
    $to = Join-Path $dst $e.Name
    if ($e -is [IO.DirectoryInfo]) {
      $isLink = [bool]($e.Attributes -band [IO.FileAttributes]::ReparsePoint)
      $mb = if ($isLink) { 0 } else { Get-FolderMB $e.FullName }
      if ($isLink -or $mb -gt $LinkOverMB) {
        # a link inside the original, or a big data folder: linked back, never copied
        $target = if ($isLink -and $e.Target) { [string]@($e.Target)[0] } else { $e.FullName }
        New-Item -ItemType Junction -Path $to -Target $target | Out-Null
        $linked.Add(("{0} -> {1} ({2} MB)" -f $e.Name, $target, $mb))
      } else {
        Copy-Adopted $e.FullName $to $linked
      }
    } else {
      Copy-Item -LiteralPath $e.FullName -Destination $to -Force
    }
  }
}

$emuRoot = Join-Path $RetroFE 'emulators'
foreach ($n in $Name) {
  $path = Join-Path $emuRoot $n
  $rec = "$path.am-adopted.json"
  if ($Undo) {
    if (-not (Test-Path -LiteralPath $rec)) { Write-Warning "$n was not adopted by this tool - left alone"; continue }
    $r = Get-Content -LiteralPath $rec -Raw | ConvertFrom-Json
    if ($WhatIf) { Write-Host "would remove the copy $path and link it back to $($r.source)"; continue }
    # the copy is ours; links inside it are removed as links (rmdir never follows a junction)
    $bak = "$path.am-undo-" + (Get-Date -Format 'yyyyMMddHHmmss')
    Rename-Item -LiteralPath $path -NewName (Split-Path $bak -Leaf)
    New-Item -ItemType Junction -Path $path -Target $r.source | Out-Null
    Remove-Item -LiteralPath $rec
    Write-Host "$n is a link to $($r.source) again; the adopted copy is kept as $bak (remove it once you are sure)"
    continue
  }
  $item = Get-Item -LiteralPath $path -ErrorAction SilentlyContinue
  if (-not $item) { Write-Warning "no $path"; continue }
  if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Write-Host "$n is already a real folder - nothing to do"; continue }
  $source = [string]@($item.Target)[0]
  if (-not (Test-Path -LiteralPath $source)) { Write-Warning "$n links to $source, which is not there - left alone"; continue }
  if ($WhatIf) {
    $big = @(Get-ChildItem -LiteralPath $source -Directory | Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } | ForEach-Object { $mb = Get-FolderMB $_.FullName; if ($mb -gt $LinkOverMB) { "$($_.Name) ($mb MB)" } })
    $total = Get-FolderMB $source
    $bigMB = 0; foreach ($b in $big) { if ($b -match '\(([\d.]+) MB\)') { $bigMB += [double]$Matches[1] } }
    Write-Host ("would adopt {0} from {1}: copy about {2:N0} MB, link back {3}" -f $n, $source, ($total - $bigMB), $(if ($big) { $big -join ', ' } else { 'nothing' }))
    continue
  }
  # build the copy beside the link first; the link is swapped for it only when the copy is complete
  $tmp = "$path.am-adopting"
  if (Test-Path -LiteralPath $tmp) { throw "$tmp is left from an earlier run - look at it and remove it first" }
  $linked = New-Object System.Collections.Generic.List[string]
  Copy-Adopted $source $tmp $linked
  # removing a junction removes the link only (cmd's rmdir never follows it into the original)
  & cmd.exe /c rmdir "$path" | Out-Null
  if (Test-Path -LiteralPath $path) { throw "could not remove the link $path - the copy is in $tmp" }
  Rename-Item -LiteralPath $tmp -NewName $n
  [IO.File]::WriteAllText($rec, (@{ name = $n; source = $source; adopted = (Get-Date).ToString('s'); linkedBack = @($linked) } | ConvertTo-Json))
  Write-Host ("{0}: adopted from {1}{2}" -f $n, $source, $(if ($linked.Count) { "; linked back: " + ($linked -join '; ') } else { '' }))
}
