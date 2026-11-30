<#
  Is a recorded clip worth keeping as a game's menu video? Not when most of it is a black screen or one still picture:
  a start-up file check (Halo Fireteam Raven: 45 s of white text on black, 2P stand-up 2026-11-29), a "loading" screen,
  or a game that hung. The outer tenth of each side is left out of the check, so a window's title bar and the Windows
  taskbar around a windowed game do not count as picture.
  Get-ClipDull returns the share (0..1) of the clip that is black or not moving; -1 when ffmpeg could not tell.
#>
function Get-ClipDull([string]$FFmpeg, [string]$File) {
  try {
    $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    $out = & $FFmpeg -hide_banner -nostats -i $File -vf 'crop=iw*0.8:ih*0.8,blackdetect=d=1:pic_th=0.95,freezedetect=n=0.003:d=5' -an -f null - 2>&1 | Out-String
    $ErrorActionPreference = $eap
    $len = if ($out -match 'Duration:\s*(\d+):(\d+):([\d.]+)') { [int]$Matches[1] * 3600 + [int]$Matches[2] * 60 + [double]$Matches[3] } else { 0 }
    if ($len -le 0) { return -1 }
    $black = ([regex]::Matches($out, 'black_duration:\s*([\d.]+)') | ForEach-Object { [double]$_.Groups[1].Value } | Measure-Object -Sum).Sum
    $still = ([regex]::Matches($out, 'freeze_duration:\s*([\d.]+)') | ForEach-Object { [double]$_.Groups[1].Value } | Measure-Object -Sum).Sum
    # a black stretch is usually also a still one, so the two are not added: the larger counts
    return [Math]::Min(1, ([Math]::Max($black, $still)) / $len)
  } catch { return -1 }
}
