<#
  Is a recorded clip worth keeping as a game's menu video? Not when most of it is a black screen or one picture that
  does not change: a start-up file check (Halo Fireteam Raven: 45 s of white text on black), a gun calibration screen
  (Halo again: "Pull trigger when ready to calibrate" over a slowly glowing background), a loading screen, a hung game.
  The outer tenth of each side is left out, so a window's title bar and the Windows taskbar around a windowed game do
  not count as picture.
  "Not changing" is measured on one picture every 5 s against the one before (mean difference, 0..255): Halo's
  calibration screen scored 0.0-0.2, real attract modes 8-100 (2P stand-up, 2026-11-29). ffmpeg's freezedetect missed
  that screen at any setting because of its moving background.
  Get-ClipDull returns the share (0..1) of the clip that is black or not changing; -1 when ffmpeg could not tell.
#>
function Get-ClipDull([string]$FFmpeg, [string]$File) {
  try {
    $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    $out = & $FFmpeg -hide_banner -nostats -i $File -vf 'crop=iw*0.8:ih*0.8,blackdetect=d=1:pic_th=0.95' -an -f null - 2>&1 | Out-String
    $chg = & $FFmpeg -hide_banner -nostats -i $File -vf 'crop=iw*0.8:ih*0.8,fps=0.2,scale=320:-1,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG' -an -f null - 2>&1 | Out-String
    $ErrorActionPreference = $eap
    $len = if ($out -match 'Duration:\s*(\d+):(\d+):([\d.]+)') { [int]$Matches[1] * 3600 + [int]$Matches[2] * 60 + [double]$Matches[3] } else { 0 }
    if ($len -le 0) { return -1 }
    $black = ([regex]::Matches($out, 'black_duration:\s*([\d.]+)') | ForEach-Object { [double]$_.Groups[1].Value } | Measure-Object -Sum).Sum / $len
    # the first value compares the first picture with nothing: skipped
    $steps = @([regex]::Matches($chg, 'YAVG=([\d.]+)') | ForEach-Object { [double]$_.Groups[1].Value } | Select-Object -Skip 1)
    $still = if ($steps.Count) { @($steps | Where-Object { $_ -lt 1 }).Count / $steps.Count } else { 0 }
    return [Math]::Min(1, [Math]::Max($black, $still))
  } catch { return -1 }
}
