<#
.SYNOPSIS
  A menu video for a game that has none, recorded from the game itself (James 2026-11-28: "we should have that
  whenever any game is missing it ... add as on by default in tools settings").

  Started by tools\Record-GamePlay.ps1 at a game's start when Tools > Cabinet Settings > RECORD GAME VIDEOS is on
  (manifest\ui.json recordClips, on by default) and the game has no video yet. It waits for the game to load, records
  the main screen (Windows desktop duplication, so full-screen games are caught too; NVIDIA's encoder when there is
  one), and saves the clip as the game's video:
    collections\<list>\medium_artwork\am_video\<item>.mp4   (what the game list plays)
    collections\<list>\medium_artwork\video\<item>.mp4
  If the game ends before the clip is long enough, nothing is kept (the end hook stops the recording). No sound is
  recorded. Every clip made is listed in <manifest>\clips-recorded.txt.
.EXAMPLE
  tools\Record-GameClip.ps1 -Item "Mad Dog McCree" -Collection "American Laser Games" -RetroFE D:\ArcadeMaster\frontend\CORE-am -ManifestDir D:\ArcadeMaster\manifest
  tools\Record-GameClip.ps1 -Stop -ManifestDir D:\ArcadeMaster\manifest     # the end hook: stop a recording that is running
#>
param(
  [string]$Item,
  [string]$Collection,
  [string]$RetroFE,
  [string]$ManifestDir = 'D:\ArcadeMaster\manifest',
  [int]$Wait = 25,                   # seconds for the game to load before recording
  [int]$Seconds = 45,
  [int]$MinSeconds = 15,             # a shorter clip (the game ended early) is not kept
  [string]$FFmpeg,
  [switch]$Stop
)
$ErrorActionPreference = 'Stop'
$playDir = Join-Path $ManifestDir 'play'; New-Item -ItemType Directory -Force $playDir | Out-Null
$state = Join-Path $playDir 'clip.json'
$logFile = Join-Path $playDir 'play.log'
function Write-ClipLog([string]$s) { try { Add-Content $logFile ("[{0}] clip: {1}" -f (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'), $s) -Encoding UTF8 } catch { } }

if ($Stop) {
  # the game ended: a recording still running is stopped; the recorder sees ffmpeg gone and decides what to keep
  if (Test-Path $state) {
    try { $s = Get-Content $state -Raw | ConvertFrom-Json; if ($s.ffmpeg) { Stop-Process -Id ([int]$s.ffmpeg) -Force -ErrorAction SilentlyContinue } } catch { }
  }
  return
}

$art = Join-Path $RetroFE "collections\$Collection\medium_artwork"
# a video made from the game's pictures (New-MadeVideos.py, listed in art-generated.txt) is only there until real play
# is: it makes way now, and ArcadeDB's video or the recording below takes its place. If neither comes, the next
# made-videos run makes it again.
$genFile = Join-Path $ManifestDir 'art-generated.txt'
if (Test-Path -LiteralPath $genFile) {
  $gen = @(Get-Content -LiteralPath $genFile -Encoding UTF8)
  $mine = @('am_video', 'video' | ForEach-Object { "$_`t$Collection`t$Item" })
  if (@($gen | Where-Object { $mine -contains $_ }).Count) {
    foreach ($k in 'am_video', 'video') { Get-ChildItem -LiteralPath (Join-Path $art $k) -Filter "$Item.*" -File -ErrorAction SilentlyContinue | Where-Object { $_.BaseName -eq $Item } | Remove-Item -Force -ErrorAction SilentlyContinue }
    [IO.File]::WriteAllLines($genFile, [string[]]@($gen | Where-Object { $mine -notcontains $_ }), (New-Object Text.UTF8Encoding $false))   # no BOM: Python tools read it too
    Write-ClipLog "$Collection / $Item had a made video - it makes way for real play"
  }
}
foreach ($k in 'am_video', 'video') {
  if (Get-ChildItem -LiteralPath (Join-Path $art $k) -Filter "$Item.*" -File -ErrorAction SilentlyContinue | Select-Object -First 1) { Write-ClipLog "$Collection / $Item has a video ($k) - not recorded"; return }
}
# no video yet: an arcade game (its item is a MAME set name - propcycl, smashdrv) first gets ArcadeDB's gameplay video,
# and is recorded only when ArcadeDB has none (James 2026-11-29: "if there is no video then download from arcadedb if not
# found then record"). Fetched while the game loads, so it costs no extra wait.
if ($Item -cmatch '^[a-z0-9_]{2,20}$') {
  try {
    . (Join-Path $PSScriptRoot 'lib\AmPython.ps1'); $py = Find-AmPython
    if ($py) {
      $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
      & $py (Join-Path $PSScriptRoot 'Get-ArcadeDbArt.py') --retrofe $RetroFE --manifest $ManifestDir --list $Collection --item $Item --kinds video 2>&1 | Out-Null
      $ErrorActionPreference = $eap
      $got = Get-ChildItem -LiteralPath (Join-Path $art 'video') -Filter "$Item.*" -File -ErrorAction SilentlyContinue | Select-Object -First 1
      if ($got) { Write-ClipLog "$Collection / $Item video from ArcadeDB ($([int]($got.Length / 1MB)) MB) - not recorded"; return }
      Write-ClipLog "$Collection / $Item has no ArcadeDB video - recording it"
    }
  } catch { Write-ClipLog "$Collection / $Item ArcadeDB not reached ($($_.Exception.Message)) - recording it" }
}
if (-not $FFmpeg) { . (Join-Path $PSScriptRoot 'lib\AmFFmpeg.ps1'); $FFmpeg = Find-AmFFmpeg -Root (Split-Path $ManifestDir) }
if (-not $FFmpeg) { Write-ClipLog "no ffmpeg - $Collection / $Item not recorded"; return }

$key = "_$($Collection):$Item"
$cur = Join-Path $playDir 'current.json'
function Test-StillPlaying { try { (Get-Content $cur -Raw | ConvertFrom-Json).key -eq $key } catch { $false } }

Start-Sleep -Seconds $Wait
# every reason not to record is in the log (2P stand-up 2026-11-29: Club Kart was played 101 s and left no line)
if (-not (Test-StillPlaying)) { Write-ClipLog "$Collection / $Item ended (or another game started) within $Wait s - not recorded"; return }

# only when a game is what is in front: not the frontend, not a launcher's own window (TeknoParrot's "Game Running" or
# its Privacy Notice), not Explorer, and big enough to be a game (a windowed game is 640x480, a box far smaller). Halo
# was "recorded" as 45 s of the menu behind TeknoParrot's Privacy Notice (2P stand-up, 2026-11-29).
if (-not ('AmClipFg' -as [type])) {
  Add-Type @'
using System; using System.Runtime.InteropServices;
public static class AmClipFg {
  [StructLayout(LayoutKind.Sequential)] struct R { public int L, T, Rt, B; }
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out R r);
  public static int[] Front() { IntPtr h = GetForegroundWindow(); if (h == IntPtr.Zero) return new int[] { 0, 0, 0 }; uint p; GetWindowThreadProcessId(h, out p); R r; GetWindowRect(h, out r); return new int[] { (int)p, r.Rt - r.L, r.B - r.T }; }
}
'@
}
# Checked every 3 s until the game is in front, up to $GameWaitMax s from the start: a TeknoParrot game shows its window
# only after about 40 s (Halo: BudgieLoader at 40 s, the check at 25 s had given up - 2026-11-29)
$GameWaitMax = 90
$waited = $Wait
while ($true) {
  $fg = [AmClipFg]::Front()
  $fgName = if ($fg[0]) { try { (Get-Process -Id $fg[0] -ErrorAction Stop).ProcessName } catch { '?' } } else { 'nothing' }
  $isGame = -not ($fgName -match '^(retrofe|explorer|TeknoParrotUi|AmPanel|ArcadeMaster|LEDBlinky|powershell|pwsh|conhost|cmd|WindowsTerminal|OpenConsole|ShellExperienceHost|nothing)$' -or ($fg[1] * $fg[2]) -lt (600 * 400))
  if ($isGame) { break }
  if ($waited -ge $GameWaitMax -or -not (Test-StillPlaying)) {
    Write-ClipLog ("$Collection / $Item not recorded: no game in front after $waited s (in front: {0}, {1}x{2})" -f $fgName, $fg[1], $fg[2])
    return
  }
  Start-Sleep -Seconds 3; $waited += 3
}
# a few seconds past its first picture (a loading or warning screen comes first)
if ($waited -gt $Wait) { Start-Sleep -Seconds 6 }

$tmp = Join-Path $env:TEMP ("am-clip-{0}.mp4" -f [guid]::NewGuid().ToString('N'))
if (-not (Get-Command Test-AmNvenc -ErrorAction SilentlyContinue)) { . (Join-Path $PSScriptRoot 'lib\AmFFmpeg.ps1') }
$enc = if (Test-AmNvenc $FFmpeg) { @('-c:v', 'h264_nvenc', '-preset', 'p4', '-b:v', '3M') } else { @('-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23') }
$ffArgs = @('-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'ddagrab=output_idx=0:framerate=30', '-t', "$Seconds",
  '-vf', 'hwdownload,format=bgra,scale=1280:720,format=yuv420p') + $enc + @('-movflags', '+faststart', $tmp)
# The capture can end early while the game is still running: Windows' screen capture (ddagrab) drops out when the game
# switches its screen mode at start (Gunslinger Stratos 3 on the 2P stand-up, 2026-11-29: 3 s, ffmpeg exit 0). Then it
# tries again, at most twice; ffmpeg's own error text goes into the play log.
$errFile = Join-Path $env:TEMP ("am-clip-{0}.err" -f [guid]::NewGuid().ToString('N'))
. (Join-Path $PSScriptRoot 'lib\AmClipCheck.ps1')
$try = 0; $dullTry = 0
while ($true) {
  $try++
  $started = Get-Date
  $p = Start-Process -FilePath $FFmpeg -ArgumentList ($ffArgs | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -WindowStyle Hidden -PassThru -RedirectStandardError $errFile
  $null = $p.Handle   # without it PowerShell loses the exit code of a process started with -RedirectStandardError
  [IO.File]::WriteAllText($state, (@{ ffmpeg = $p.Id; item = $Item; collection = $Collection; out = $tmp } | ConvertTo-Json))
  try { $p.PriorityClass = 'BelowNormal' } catch { }
  $p.WaitForExit()
  $took = ((Get-Date) - $started).TotalSeconds
  Remove-Item $state -ErrorAction SilentlyContinue
  $err = if (Test-Path $errFile) { ([IO.File]::ReadAllText($errFile) -replace '\s+', ' ').Trim() } else { '' }
  $good = $p.ExitCode -eq 0 -and $took -ge $MinSeconds -and (Test-Path $tmp) -and (Get-Item $tmp).Length -ge 100KB
  if ($good) {
    # not kept when most of it is a black or still screen. A set-up screen comes first in some games (Halo's gun
    # calibration, 2P stand-up 2026-11-29: the one clip was all calibration, then 5 minutes of play went unrecorded),
    # so while the game still runs it tries again 30 s later, at most 3 times
    $dull = Get-ClipDull $FFmpeg $tmp
    if ($dull -lt 0.6) { break }
    Remove-Item $tmp -ErrorAction SilentlyContinue
    $dullTry++
    if ($dullTry -le 3 -and (Test-StillPlaying)) {
      Write-ClipLog ("$Collection / $Item clip {0} not kept: {1:P0} of it is a black or still screen - trying again in 30 s" -f $dullTry, $dull)
      Start-Sleep -Seconds 30
      if (-not (Test-StillPlaying)) { Remove-Item $errFile -ErrorAction SilentlyContinue; Write-ClipLog "$Collection / $Item ended before another clip - not recorded"; return }
      $try = 0; continue
    }
    Remove-Item $errFile -ErrorAction SilentlyContinue
    Write-ClipLog ("$Collection / $Item not kept: {0:P0} of it is a black or still screen" -f $dull)
    return
  }
  if ($try -lt 3 -and $took -lt $MinSeconds -and (Test-StillPlaying)) {
    Write-ClipLog ("$Collection / $Item capture ended after {0:N0} s while the game runs{1} - trying again" -f $took, $(if ($err) { " ($err)" } else { '' }))
    Remove-Item $tmp -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 3
    continue
  }
  Remove-Item $tmp, $errFile -ErrorAction SilentlyContinue
  Write-ClipLog ("$Collection / $Item not kept ({0:N0} s, ffmpeg exit {1}{2})" -f $took, $p.ExitCode, $(if ($err) { ": $err" } else { '' }))
  return
}
Remove-Item $errFile -ErrorAction SilentlyContinue
$first = $null
foreach ($k in 'am_video', 'video') {
  $d = Join-Path $art $k; New-Item -ItemType Directory -Force $d | Out-Null
  $dst = Join-Path $d "$Item.mp4"
  # the second copy is the same file under a second name when both folders are on one drive (no extra space)
  if ($first -and ([IO.Path]::GetPathRoot((Resolve-Path $d).ProviderPath) -eq [IO.Path]::GetPathRoot($first))) {
    try { New-Item -ItemType HardLink -Path $dst -Target $first -Force -ErrorAction Stop | Out-Null; continue } catch { }
  }
  Copy-Item $tmp $dst -Force
  if (-not $first) { $first = (Resolve-Path $dst).ProviderPath }
}
Remove-Item $tmp -ErrorAction SilentlyContinue
Add-Content (Join-Path $ManifestDir 'clips-recorded.txt') ("{0}`t{1}`t{2}" -f (Get-Date).ToString('s'), $Collection, $Item) -Encoding UTF8
Write-ClipLog "$Collection / $Item recorded ($Seconds s)"
