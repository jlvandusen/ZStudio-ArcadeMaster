<#
.SYNOPSIS
  A game logo drawn in black or dark blue cannot be read on the menu's dark screens (RACE1: Wreckfest and GTI Club 3
  were only a shadow in the logo row). This gives such a logo a white edge with a soft glow, so it reads on any
  backdrop. The logo's own drawing and colours are not changed.

  What is looked at: collections\<list>\medium_artwork\logo\*.png of the frontend. A logo counts as dark when its
  visible part is dark on average (-MeanBelow, 45 of 255) and almost none of it is bright (under 3 in 100 at -MaxBelow, 100 of 255) - a
  logo with dark letters and one bright stripe is left alone. A link to a picture kept elsewhere is left alone.

  (nothing)   lists the dark logos. Changes nothing.
  -Apply      gives them the white edge. The original is first COPIED to <Originals>\<list>\<name> (default: the
              "media\art-dark-logos" folder beside the manifest folder); nothing is deleted. Running it twice does
              nothing the second time. When a menu rebuild brings the dark logo back, it gets its edge again.
  -Restore    puts every kept original back.
.EXAMPLE
  tools\Repair-DarkLogos.ps1 -RetroFE D:\ArcadeMaster\frontend\DRIVE-coinops -ManifestDir D:\ArcadeMaster\manifest
  tools\Repair-DarkLogos.ps1 -RetroFE ... -ManifestDir ... -Apply
  tools\Repair-DarkLogos.ps1 -RetroFE ... -ManifestDir ... -Restore
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [string]$ManifestDir,
  [string]$Originals,
  [int]$MeanBelow = 45,
  [int]$MaxBelow = 100,
  [switch]$Apply,
  [switch]$Restore
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
if (-not $Originals) {
  if (-not $ManifestDir) { throw 'give -ManifestDir (the originals are kept beside it) or -Originals <folder>' }
  $Originals = Join-Path (Split-Path $ManifestDir) 'media\art-dark-logos'
}
$colRoot = Join-Path $RetroFE 'collections'
if (-not (Test-Path -LiteralPath $colRoot)) { throw "no collections folder in $RetroFE" }
$doneFile = Join-Path $Originals 'done.json'   # "<list>\<name>" -> the SHA-256 of the logo as this tool left it

function Get-Sha([string]$path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }

function Read-Done {
  $h = @{}
  if (Test-Path -LiteralPath $doneFile) {
    try { $o = Get-Content -LiteralPath $doneFile -Raw | ConvertFrom-Json; foreach ($p in $o.PSObject.Properties) { $h[$p.Name] = [string]$p.Value } } catch { }
  }
  $h
}

# the picture as 32-bit pixels, loaded without keeping the file open
function Read-Bitmap([string]$path) {
  $bytes = [IO.File]::ReadAllBytes($path); $ms = New-Object IO.MemoryStream (, $bytes)
  $src = [Drawing.Image]::FromStream($ms)
  try {
    $bmp = New-Object Drawing.Bitmap $src.Width, $src.Height, ([Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [Drawing.Graphics]::FromImage($bmp); $g.DrawImage($src, 0, 0, $src.Width, $src.Height); $g.Dispose()
    $bmp
  } finally { $src.Dispose(); $ms.Dispose() }
}

# how bright the visible part is: mean and brightest (0..255), and how many pixels are visible
function Measure-Logo([Drawing.Bitmap]$bmp) {
  $rect = New-Object Drawing.Rectangle 0, 0, $bmp.Width, $bmp.Height
  $data = $bmp.LockBits($rect, [Drawing.Imaging.ImageLockMode]::ReadOnly, [Drawing.Imaging.PixelFormat]::Format32bppArgb)
  try {
    $buf = New-Object byte[] ($data.Stride * $bmp.Height)
    [Runtime.InteropServices.Marshal]::Copy($data.Scan0, $buf, 0, $buf.Length)
  } finally { $bmp.UnlockBits($data) }
  # about 20,000 samples are plenty
  $step = [Math]::Max(1, [int][Math]::Floor([Math]::Sqrt(($bmp.Width * $bmp.Height) / 20000.0)))
  $n = 0; $sum = 0.0; $bright = 0; $seen = 0
  for ($y = 0; $y -lt $bmp.Height; $y += $step) {
    $row = $y * $data.Stride
    for ($x = 0; $x -lt $bmp.Width; $x += $step) {
      $i = $row + $x * 4; $seen++
      if ($buf[$i + 3] -gt 128) {
        $lum = 0.114 * $buf[$i] + 0.587 * $buf[$i + 1] + 0.299 * $buf[$i + 2]
        $n++; $sum += $lum; if ($lum -ge $MaxBelow) { $bright++ }
      }
    }
  }
  [pscustomobject]@{ Visible = $n; Seen = $seen; Mean = $(if ($n) { $sum / $n } else { 255 }); BrightShare = $(if ($n) { $bright / $n } else { 1 }) }
}

# the logo on a slightly bigger sheet, with its own shape in white behind it: a solid edge and a fainter, wider glow
function New-EdgedLogo([Drawing.Bitmap]$bmp) {
  $r = [Math]::Max(2, [int][Math]::Round($bmp.Height / 55.0))
  $pad = $r * 3 + 2
  $out = New-Object Drawing.Bitmap ($bmp.Width + 2 * $pad), ($bmp.Height + 2 * $pad), ([Drawing.Imaging.PixelFormat]::Format32bppArgb)
  $g = [Drawing.Graphics]::FromImage($out)
  try {
    $g.Clear([Drawing.Color]::Transparent)
    $dest = { param($dx, $dy) New-Object Drawing.Rectangle ([int]($pad + $dx)), ([int]($pad + $dy)), $bmp.Width, $bmp.Height }
    foreach ($ring in @(@{ rad = $r * 3; alpha = 0.10; n = 24 }, @{ rad = $r * 2; alpha = 0.22; n = 20 }, @{ rad = $r; alpha = 1.0; n = 16 })) {
      # every colour becomes white, the logo's own see-through shape is kept (times the ring's strength)
      $cm = New-Object Drawing.Imaging.ColorMatrix
      $cm.Matrix00 = 0; $cm.Matrix11 = 0; $cm.Matrix22 = 0; $cm.Matrix33 = [single]$ring.alpha
      $cm.Matrix40 = 1; $cm.Matrix41 = 1; $cm.Matrix42 = 1
      $ia = New-Object Drawing.Imaging.ImageAttributes; $ia.SetColorMatrix($cm)
      for ($k = 0; $k -lt $ring.n; $k++) {
        $a = 2 * [Math]::PI * $k / $ring.n
        $g.DrawImage($bmp, (& $dest ($ring.rad * [Math]::Cos($a)) ($ring.rad * [Math]::Sin($a))), 0, 0, $bmp.Width, $bmp.Height, [Drawing.GraphicsUnit]::Pixel, $ia)
      }
      $ia.Dispose()
    }
    $g.DrawImage($bmp, (& $dest 0 0), 0, 0, $bmp.Width, $bmp.Height, [Drawing.GraphicsUnit]::Pixel)
  } finally { $g.Dispose() }
  $out
}

if ($Restore) {
  $back = 0
  if (Test-Path -LiteralPath $Originals) {
    foreach ($listDir in [IO.Directory]::GetDirectories($Originals)) {
      $list = Split-Path $listDir -Leaf
      foreach ($f in [IO.Directory]::GetFiles($listDir, '*.png')) {
        $dst = Join-Path $colRoot (Join-Path $list (Join-Path 'medium_artwork\logo' (Split-Path $f -Leaf)))
        if (-not (Test-Path -LiteralPath (Split-Path $dst))) { Write-Host "skipped (its list is gone): $list\$(Split-Path $f -Leaf)"; continue }
        Copy-Item -LiteralPath $f -Destination $dst -Force; $back++
      }
    }
    if (Test-Path -LiteralPath $doneFile) { Remove-Item -LiteralPath $doneFile -Force }
  }
  Write-Host "dark logos: $back original(s) put back"
  return
}

$done = Read-Done
$found = New-Object Collections.Generic.List[object]
$looked = 0
foreach ($listDir in [IO.Directory]::GetDirectories($colRoot)) {
  $logoDir = Join-Path $listDir 'medium_artwork\logo'
  if (-not [IO.Directory]::Exists($logoDir)) { continue }
  $list = Split-Path $listDir -Leaf
  foreach ($f in [IO.Directory]::GetFiles($logoDir, '*.png')) {
    $fi = New-Object IO.FileInfo $f
    if ($fi.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }   # a link: the picture is kept elsewhere
    $looked++
    $key = "$list\$($fi.Name)"
    if ($done.ContainsKey($key) -and $done[$key] -eq (Get-Sha $f)) { continue }   # already has its edge
    $bmp = $null
    try {
      $bmp = Read-Bitmap $f
      $m = Measure-Logo $bmp
      # too few visible pixels to judge, or a full sheet with no see-through part (an edge would only frame the sheet)
      if ($m.Visible -lt 50 -or $m.Visible -ge $m.Seen * 0.97) { continue }
      if ($m.Mean -ge $MeanBelow -or $m.BrightShare -gt 0.03) { continue }
      $found.Add([pscustomobject]@{ Key = $key; List = $list; File = $f; Name = $fi.Name; Mean = [int]$m.Mean })
      if (-not $Apply) { continue }
      $keepDir = Join-Path $Originals $list; New-Item -ItemType Directory -Force $keepDir | Out-Null
      $keep = Join-Path $keepDir $fi.Name
      if ((Test-Path -LiteralPath $keep) -and (Get-Sha $keep) -ne (Get-Sha $f)) {
        # a different picture under the same name was kept before: it moves aside, nothing is lost
        $older = Join-Path $keepDir ('older-' + (Get-Date -Format 'yyyyMMdd-HHmmss')); New-Item -ItemType Directory -Force $older | Out-Null
        Move-Item -LiteralPath $keep -Destination (Join-Path $older $fi.Name)
      }
      if (-not (Test-Path -LiteralPath $keep)) { Copy-Item -LiteralPath $f -Destination $keep }
      $edged = New-EdgedLogo $bmp
      try { $tmp = "$f.am-tmp"; $edged.Save($tmp, [Drawing.Imaging.ImageFormat]::Png) } finally { $edged.Dispose() }
      Move-Item -LiteralPath $tmp -Destination $f -Force
      $done[$key] = Get-Sha $f
    } catch { Write-Host "skipped $key : $($_.Exception.Message)" }
    finally { if ($bmp) { $bmp.Dispose() } }
  }
}
foreach ($x in $found) { Write-Host ("  {0}  (brightness {1} of 255)" -f $x.Key, $x.Mean) }
if ($Apply) {
  if ($found.Count) {
    New-Item -ItemType Directory -Force $Originals | Out-Null
    $o = [ordered]@{}; foreach ($k in ($done.Keys | Sort-Object)) { $o[$k] = $done[$k] }
    [IO.File]::WriteAllText($doneFile, ($o | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))
  }
  Write-Host "dark logos: $($found.Count) of $looked logo(s) given a white edge; originals kept in $Originals"
} else {
  Write-Host "dark logos: $($found.Count) of $looked logo(s) are too dark to read (nothing changed; -Apply gives them a white edge)"
}
