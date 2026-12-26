<#
.SYNOPSIS
  The "camera on" sign on the menu: <layout>\images\am_camera.png, a small red-dot badge that tells players the
  cabinet films them while they play (tools\Record-PlayerCam.ps1). It is drawn when the player camera is switched on
  (Tools > Cabinet Settings > PLAYER CAMERA, manifest\ui.json playerCam) and a camera is plugged in; otherwise the
  picture is empty. Every game list view shows the picture (layouts\ArcadeMaster\layout.xml and the AM-* views), so
  changing it needs no layout edit.
  Runs at every start (Set-CabinetMode.ps1) and when the switch changes. A running menu is told to draw the page again.
.EXAMPLE
  Set-CameraSign.ps1 -RetroFE <frontend folder> -ManifestDir <manifest folder>
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [Parameter(Mandatory)][string]$ManifestDir,
  [string]$Layout,
  [switch]$NoReload
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmSettings.ps1')

if (-not $Layout) {
  $Layout = Get-AmConf (Join-Path $RetroFE 'settings.conf') 'layout'
  foreach ($n in 8, 9) { $v = Get-AmConf (Join-Path $RetroFE "settings$n.conf") 'layout'; if ($v) { $Layout = $v } }
  if (-not $Layout) { $Layout = 'ArcadeMaster' }
}
$imgDir = Join-Path $RetroFE "layouts\$Layout\images"
if (-not (Test-Path -LiteralPath $imgDir)) { Write-Host "camera sign: no $imgDir - nothing drawn"; return }

$on = [bool](Read-AmUi $ManifestDir).playerCam
$cam = $null
if ($on) {
  # the same kind of device Record-PlayerCam.ps1 records from: a working webcam Windows sees right now
  try { $cam = Get-PnpDevice -PresentOnly -ErrorAction Stop | Where-Object { $_.Status -eq 'OK' -and $_.Class -in 'Camera', 'Image' } | Select-Object -First 1 } catch { }
}
$show = $on -and $cam
$want = if ($show) { 'on' } else { 'off' }

$f = Join-Path $imgDir 'am_camera.png'; $key = Join-Path $ManifestDir 'camera-sign.txt'
$last = if (Test-Path -LiteralPath $key) { "$(Get-Content -LiteralPath $key -Raw)".Trim() } else { $null }
if ($want -eq $last -and (Test-Path -LiteralPath $f)) { Write-Host "camera sign: $want (unchanged)"; return }

Add-Type -AssemblyName System.Drawing
$w = 300; $h = 76
$bmp = New-Object Drawing.Bitmap($w, $h, [Drawing.Imaging.PixelFormat]::Format32bppArgb); $g = [Drawing.Graphics]::FromImage($bmp)
try {
  $g.Clear([Drawing.Color]::Transparent)
  if ($show) {
    $g.SmoothingMode = 'AntiAlias'; $g.TextRenderingHint = 'AntiAliasGridFit'
    $back = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(215, 12, 12, 16))
    $edge = New-Object Drawing.Pen([Drawing.Color]::FromArgb(255, 230, 40, 40), 3)
    $path = New-Object Drawing.Drawing2D.GraphicsPath; $r = 18
    $path.AddArc(2, 2, $r * 2, $r * 2, 180, 90); $path.AddArc($w - 3 - $r * 2, 2, $r * 2, $r * 2, 270, 90)
    $path.AddArc($w - 3 - $r * 2, $h - 3 - $r * 2, $r * 2, $r * 2, 0, 90); $path.AddArc(2, $h - 3 - $r * 2, $r * 2, $r * 2, 90, 90); $path.CloseFigure()
    $g.FillPath($back, $path); $g.DrawPath($edge, $path)
    $dot = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(255, 235, 30, 30)); $g.FillEllipse($dot, 20, 22, 32, 32)
    $big = New-Object Drawing.Font('Segoe UI', 26, [Drawing.FontStyle]::Bold, [Drawing.GraphicsUnit]::Pixel)
    $small = New-Object Drawing.Font('Segoe UI', 17, [Drawing.FontStyle]::Regular, [Drawing.GraphicsUnit]::Pixel)
    $ink = New-Object Drawing.SolidBrush([Drawing.Color]::White); $grey = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(255, 210, 210, 215))
    $g.DrawString('CAMERA ON', $big, $ink, 64, 6); $g.DrawString('games are filmed', $small, $grey, 66, 42)
    foreach ($o in $back, $edge, $path, $dot, $big, $small, $ink, $grey) { $o.Dispose() }
  }
  $bmp.Save($f, [Drawing.Imaging.ImageFormat]::Png)
} finally { $g.Dispose(); $bmp.Dispose() }
Set-Content -LiteralPath $key $want -Encoding ascii
Write-Host ("camera sign: {0}" -f $(if ($show) { "on ($($cam.FriendlyName))" } elseif ($on) { 'off (no camera plugged in)' } else { 'off (PLAYER CAMERA switched off)' }))

# the page is drawn again so the sign shows (or goes) in a running menu too
if (-not $NoReload -and (Get-Process retrofe -ErrorAction SilentlyContinue)) {
  try { $udp = New-Object Net.Sockets.UdpClient; $b = [Text.Encoding]::UTF8.GetBytes('reload'); [void]$udp.Send($b, $b.Length, '127.0.0.1', 47802); $udp.Close() } catch { }
}
