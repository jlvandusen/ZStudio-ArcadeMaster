<#
.SYNOPSIS
  No menu picture bigger than the screen can show it. A game logo of 4096x2048 takes 32 MB of picture memory and
  about 90 ms to open while the list scrolls (RACE1, Burnout Paradise) and is then drawn 600 wide. This makes such
  pictures as big as they are drawn and keeps the original.

  What is looked at: collections\<list>\medium_artwork\<kind>\*.png / *.jpg of the frontend.
    logo                               at most half the screen each way (the layouts draw a logo up to 880x495 on a
                                       1920x1080 screen)
    everything else (backdrops, fanart, marquees, covers, box art, bezels ...)   as small as still covers the screen
  A picture already small enough, or less than a tenth over, is left alone, and so is a link to a picture kept elsewhere.

  (nothing)   lists what would be made smaller and how much picture memory that saves. Changes nothing.
  -Apply      makes them smaller. The original is first MOVED to <Originals>\<list>\<kind>\<name> (default: the
              "media\art-originals" folder beside the manifest folder); nothing is deleted. Running it twice does
              nothing the second time. When a menu rebuild brings a big picture back, it is made to fit again.
  -Restore    puts every kept original back.
  The screen is this PC's main screen unless -ScreenWidth / -ScreenHeight say otherwise.
.EXAMPLE
  tools\Optimize-MenuArt.ps1 -RetroFE D:\ArcadeMaster\frontend\DRIVE-coinops -ManifestDir D:\ArcadeMaster\manifest
  tools\Optimize-MenuArt.ps1 -RetroFE ... -ManifestDir ... -Apply
  tools\Optimize-MenuArt.ps1 -RetroFE ... -ManifestDir ... -Restore
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [string]$ManifestDir,
  [string]$Originals,
  [int]$ScreenWidth,
  [int]$ScreenHeight,
  [switch]$Apply,
  [switch]$Restore
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
if (-not $Originals) {
  if (-not $ManifestDir) { throw 'give -ManifestDir (the originals are kept beside it) or -Originals <folder>' }
  $Originals = Join-Path (Split-Path $ManifestDir) 'media\art-originals'
}
if (-not $ScreenWidth -or -not $ScreenHeight) {
  Add-Type -AssemblyName System.Windows.Forms
  $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds; $ScreenWidth = $b.Width; $ScreenHeight = $b.Height
}
# never below a 1920x1080 screen's worth: a cabinet started on a small or odd desktop must not shrink its art for good
$ScreenWidth = [Math]::Max(1920, $ScreenWidth); $ScreenHeight = [Math]::Max(1080, $ScreenHeight)
$cols = Join-Path $RetroFE 'collections'
if (-not (Test-Path -LiteralPath $cols)) { throw "no collections folder in $RetroFE" }
$opt = [IO.SearchOption]::AllDirectories        # Windows PowerShell 5.1: no EnumerationOptions there

if ($Restore) {
  $n = 0
  if (Test-Path -LiteralPath $Originals) {
    foreach ($o in [IO.Directory]::EnumerateFiles($Originals, '*.*', $opt)) {
      $rel = $o.Substring($Originals.TrimEnd('\').Length + 1); $parts = $rel -split '\\'
      if ($parts.Count -ne 3) { continue }
      $dst = Join-Path $cols (Join-Path $parts[0] (Join-Path 'medium_artwork' (Join-Path $parts[1] $parts[2])))
      if (-not (Test-Path -LiteralPath (Split-Path $dst))) { continue }
      Copy-Item -LiteralPath $o -Destination $dst -Force; Remove-Item -LiteralPath $o -Force; $n++
    }
  }
  "menu pictures: $n original(s) put back"
  return
}

$jpg = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
$found = 0; $made = 0; $kept = 0; $memBefore = [long]0; $memAfter = [long]0; $failed = @()
foreach ($p in [IO.Directory]::EnumerateFiles($cols, '*.*', $opt)) {
  if ($p -notmatch '\\collections\\([^\\]+)\\medium_artwork\\([^\\]+)\\([^\\]+\.(png|jpe?g))$') { continue }
  $list = $Matches[1]; $kind = $Matches[2]; $name = $Matches[3]; $isPng = $Matches[4] -eq 'png'
  $fi = New-Object IO.FileInfo $p
  if ($fi.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
  $maxW = $ScreenWidth; $maxH = $ScreenHeight
  if ($kind -eq 'logo') { $maxW = [int]($ScreenWidth / 2); $maxH = [int]($ScreenHeight / 2) }
  try {
    $fs = [IO.File]::OpenRead($p); try { $im = [Drawing.Image]::FromStream($fs, $false, $false); $w = $im.Width; $h = $im.Height; $im.Dispose() } finally { $fs.Dispose() }
  } catch { continue }
  # How much smaller it can get. A logo is drawn whole inside its box, so it only has to fit the limit. Any other
  # picture may be drawn to fill the screen with its overhang cut off, so it must still cover the limit: a 1920x1200
  # backdrop stays as it is (at 1728x1080 it would be stretched back to 1920 wide and look soft).
  # [double]: with a whole number first (1920 / 1920 = 1) PowerShell took the whole-number Min and rounded 0.9 up to 1,
  # so such a backdrop was saved again at its own size at every run.
  $fw = [double]$maxW / $w; $fh = [double]$maxH / $h
  $f = if ($kind -eq 'logo') { [Math]::Min($fw, $fh) } else { [Math]::Max($fw, $fh) }
  # only a picture clearly too big is worth making smaller (by more than a tenth). A tools label of 1000x200 against a
  # 960 limit saves nothing, and was fitted and drawn again at every rebuild (RACE1: 21 of them).
  if ($f -gt 0.9) { continue }
  $nw = [Math]::Max(1, [int][Math]::Round($w * $f)); $nh = [Math]::Max(1, [int][Math]::Round($h * $f))
  $found++; $memBefore += [long]$w * $h * 4; $memAfter += [long]$nw * $nh * 4
  $orig = Join-Path $Originals (Join-Path $list (Join-Path $kind $name))
  if (-not $Apply) { '{0,-5} {1}x{2} -> {3}x{4}  {5}\{6}\{7}' -f $kind, $w, $h, $nw, $nh, $list, $kind, $name; continue }
  # An original is kept already, and the big picture is back (a menu rebuild copied it in again): when it is the same
  # file, it is simply made to fit again; when it is another picture, that one is kept too, in a folder of its own.
  $same = $false
  if (Test-Path -LiteralPath $orig) {
    $same = ((Get-Item -LiteralPath $orig).Length -eq $fi.Length) -and ((Get-FileHash -LiteralPath $orig).Hash -eq (Get-FileHash -LiteralPath $p).Hash)
    if (-not $same) { $orig = Join-Path $Originals (Join-Path $list (Join-Path $kind (Join-Path ("older-" + (Get-Date -Format yyyyMMdd-HHmmss)) $name))) }
  }
  $tmp = "$p.am-fit.tmp"
  try {
    $src = [Drawing.Image]::FromFile($p)
    try {
      $bmp = New-Object Drawing.Bitmap $nw, $nh, ([Drawing.Imaging.PixelFormat]::Format32bppArgb)
      $g = [Drawing.Graphics]::FromImage($bmp)
      $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic; $g.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::HighQuality
      $g.CompositingMode = [Drawing.Drawing2D.CompositingMode]::SourceCopy; $g.CompositingQuality = [Drawing.Drawing2D.CompositingQuality]::HighQuality
      $ia = New-Object Drawing.Imaging.ImageAttributes; $ia.SetWrapMode([Drawing.Drawing2D.WrapMode]::TileFlipXY)     # no dark fringe at the edges
      $g.DrawImage($src, (New-Object Drawing.Rectangle 0, 0, $nw, $nh), 0, 0, $src.Width, $src.Height, [Drawing.GraphicsUnit]::Pixel, $ia)
      $ia.Dispose(); $g.Dispose()
      if ($isPng) { $bmp.Save($tmp, [Drawing.Imaging.ImageFormat]::Png) }
      else { $ep = New-Object Drawing.Imaging.EncoderParameters 1; $ep.Param[0] = New-Object Drawing.Imaging.EncoderParameter ([Drawing.Imaging.Encoder]::Quality), 92L; $bmp.Save($tmp, $jpg, $ep) }
      $bmp.Dispose()
    } finally { $src.Dispose() }
    if ($same) { Move-Item -LiteralPath $tmp -Destination $p -Force; $kept++ }      # the very same file is kept already
    else {
      New-Item -ItemType Directory -Force (Split-Path $orig) | Out-Null
      Move-Item -LiteralPath $p -Destination $orig                     # the original is kept, never deleted
      Move-Item -LiteralPath $tmp -Destination $p
    }
    $made++
  } catch {
    $failed += "$list\$kind\$name ($($_.Exception.Message))"
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
    if (-not (Test-Path -LiteralPath $p) -and (Test-Path -LiteralPath $orig)) { Move-Item -LiteralPath $orig -Destination $p }   # put it back
  }
}
$mb = { param($v) [int]($v / 1MB) }
if (-not $Apply) { "menu pictures: $found bigger than a ${ScreenWidth}x${ScreenHeight} screen shows them; making them fit would take their picture memory from $(& $mb $memBefore) MB to $(& $mb $memAfter) MB. Nothing changed - run with -Apply." }
else { "menu pictures: $made made to fit a ${ScreenWidth}x${ScreenHeight} screen ($(& $mb $memBefore) MB of picture memory -> $(& $mb $memAfter) MB), $kept of them were kept before, $($failed.Count) failed; originals in $Originals"; $failed | ForEach-Object { "  failed: $_" } }
