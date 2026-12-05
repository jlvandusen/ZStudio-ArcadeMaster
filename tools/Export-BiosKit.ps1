<#
.SYNOPSIS
  Copies a cabinet's checked BIOS / firmware / key files into a BIOS kit folder, in the staging layout
  (<kit>\bios\..., <kit>\saves\xbox\...), with kit-manifest.json listing each file's MD5. A new cabinet's installer
  fills its <root>\bios from the kit: tools\New-GameStaging.ps1 -Root <root> -BiosFrom <kit>.
  Only files catalog\staging.json lists are taken, and only when they check out (Test-Bios: a known-good hash, or a
  file with no standard hash such as keys and firmware, or a zip from another MAME version). A file that matches no
  known-good dump is left out and named. Each file is taken from <root>\bios, or from where an emulator keeps its own
  copy (emulators\<yuzu>\user\keys, emulators\cemu\portable\keys.txt ...). The source is only read.
  Nothing in the kit is replaced or deleted: a file already there is left as it is (a different one is named).
  The kit is for your own cabinets only: BIOS files are copyrighted and are never shared or downloaded.
  Dry run by default; -Apply copies.
.EXAMPLE
  tools\Export-BiosKit.ps1 -Root C:\ArcadeMaster -KitDir \\nas\share\ArcadeMaster\installer\bios-kit -Apply
#>
param(
  [Parameter(Mandatory)][string]$Root,     # the cabinet to take the files from (read only)
  [Parameter(Mandatory)][string]$KitDir,   # the kit folder (made when missing)
  [switch]$Apply
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmStaging.ps1')
$Root = (Resolve-Path -LiteralPath $Root).Path.TrimEnd('\')
$st = Get-AmStaging
$done = @{}; $entries = New-Object Collections.Generic.List[object]; $skipped = New-Object Collections.Generic.List[string]
$copied = 0; $bytes = 0L; $kept = 0

function Put([string]$src, [string]$rel, [string]$state, [string]$group) {
  $key = $rel.ToLowerInvariant(); if ($done.ContainsKey($key)) { return }; $done[$key] = $true
  $dst = Join-Path $KitDir ($rel -replace '/', '\')
  $len = (Get-Item -LiteralPath $src -Force).Length
  $md5 = Get-AmMd5 $src
  if (Test-Path -LiteralPath $dst) {
    if ((Get-AmMd5 $dst) -ne $md5) { $skipped.Add("$rel - the kit already has a different file; left as it is") }
    $script:kept++
  } elseif ($Apply) {
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    Copy-Item -LiteralPath $src -Destination $dst
    if ((Get-AmMd5 $dst) -ne $md5) { throw "copy check failed: $dst" }
    $script:copied++; $script:bytes += $len
  } else { $script:copied++; $script:bytes += $len }
  $entries.Add([ordered]@{ path = $rel; size = $len; md5 = $md5; state = $state; group = $group; from = $src })
}

foreach ($gid in (Get-AmBiosGroupIds $st)) {
  $g = Get-AmBiosGroup $st $gid
  foreach ($f in $g.files) {
    $r = Test-AmBiosFile -Root $Root -File $f
    switch ($f.kind) {
      'folder' {
        if ($r.state -ne 'ok') { continue }
        foreach ($x in @(Get-ChildItem -LiteralPath $r.found -Recurse -File -Force)) {
          Put $x.FullName ($f.path + '/' + $x.FullName.Substring($r.found.Length + 1).Replace('\', '/')) 'ok' $gid
        }
      }
      'match' {
        # every good PS2 BIOS found, with the .MEC / .NVM files PCSX2 keeps beside it
        foreach ($c in @($r.candidates | Where-Object { $_.state -in 'ok', 'unlisted' })) {
          Put $c.file ('bios/' + (Split-Path $c.file -Leaf)) $c.state $gid
          foreach ($side in @(Get-ChildItem -LiteralPath (Split-Path $c.file) -File -Force | Where-Object { $_.BaseName -eq [IO.Path]::GetFileNameWithoutExtension($c.file) -and $_.Extension -match '^\.(mec|nvm)$' })) {
            Put $side.FullName ('bios/' + $side.Name) 'ok' $gid
          }
        }
        foreach ($c in @($r.candidates | Where-Object { $_.state -eq 'wrong' })) { $skipped.Add("$($c.file) - not a known-good dump (md5 $($c.md5))") }
      }
      default {
        if ($r.state -in 'ok', 'unlisted') { Put $r.found $f.path $r.state $gid }
        elseif ($r.state -eq 'wrong') { $skipped.Add("$($r.found) - not a known-good dump (md5 $($r.md5)), left out") }
      }
    }
    # a wrong copy at the main place while a good one was found elsewhere: say so (the kit gets the good one)
    if ($f.kind -eq 'file' -and $r.state -eq 'ok' -and $r.where -eq 'elsewhere') {
      $main = ConvertTo-AmOsPath $Root $f.path
      if (Test-Path -LiteralPath $main -PathType Leaf) { $skipped.Add("$main - not on the known-good list; the kit takes $($r.found) instead") }
    }
  }
}

$mb = [math]::Round($bytes / 1MB, 1)
Write-Host ("BIOS kit {0}: {1} file(s), {2} MB {3}; {4} already in the kit" -f $KitDir, $copied, $mb, $(if ($Apply) { 'copied' } else { 'to copy (dry run - -Apply copies)' }), $kept)
foreach ($s in $skipped) { Write-Host "  left out: $s" }
if ($Apply) {
  New-Item -ItemType Directory -Force $KitDir | Out-Null
  $mf = Join-Path $KitDir 'kit-manifest.json'
  $old = @(); if (Test-Path -LiteralPath $mf) { $old = @((Get-Content -LiteralPath $mf -Raw | ConvertFrom-Json).files) }
  $all = @($old | Where-Object { $p = $_.path; -not @($entries | Where-Object { $_.path -eq $p }).Count }) + $entries.ToArray()
  $doc = [ordered]@{
    made = (Get-Date).ToString('s'); machine = $env:COMPUTERNAME; from = $Root; layout = 'staging (catalog\staging.json): bios\..., saves\xbox\...'
    use = 'tools\New-GameStaging.ps1 -Root <root> -BiosFrom <this folder>, then tools\Test-Bios.ps1 -Root <root>'
    note = 'Private: for this owner''s own cabinets only. Never share or upload these files.'
    files = @($all | Sort-Object { $_.path })
  }
  [IO.File]::WriteAllText($mf, ($doc | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
  $txt = @('ArcadeMaster BIOS kit (private: for your own cabinets only - never share or upload these files)', '',
           "Made $($doc.made) on $($doc.machine) from $Root by tools\Export-BiosKit.ps1.", '',
           'To fill a new cabinet:  tools\New-GameStaging.ps1 -Root <root> -BiosFrom <this folder>',
           'To check it:            tools\Test-Bios.ps1 -Root <root>', '',
           'kit-manifest.json lists every file with its size and MD5. docs\25-games-and-bios.md explains the layout.')
  [IO.File]::WriteAllLines((Join-Path $KitDir 'README.txt'), $txt)
  Write-Host "manifest: $mf ($(@($all).Count) files)"
}
