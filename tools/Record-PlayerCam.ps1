<#
.SYNOPSIS
  Records the players while they play: the game's screen with the cabinet camera in a corner (picture in picture) and
  the camera's microphone, then cuts the loudest moments (cheering, shouting) into a short highlights clip
  (James 2026-12-26: "Would be cool to capture videos of people playing during a game on the connected camera" and
  "do a pip or the player excited racing or flight game experiences").

  Started hidden by tools\Record-GamePlay.ps1 at every game's start; it records when the cabinet has a camera, unless
  manifest\ui.json has playerCam = false.
  The game's end hook stops it (-Stop). Saved in <ManifestDir>\player-cam\:
    <date time> <game>.mp4              the whole game, screen + camera window + sound (up to -MaxMinutes)
    <date time> <game> highlights.mp4   the loudest moments, -Clips of them, about -ClipSeconds each
  The recording is written in small pieces as it goes, so a game that ends suddenly still leaves a playable file.
  It runs below normal priority. Oldest recordings make way when the folder passes -KeepGB or the drive has under -MinFreeGB free (highlights are kept longest); with too little room even then, nothing is recorded.
  Every step is written to <ManifestDir>\play\play.log as "cam: ...".

  Choices in manifest\ui.json: playerCam (true / false), playerCamDevice (camera name, default the first camera),
  playerCamCorner (topright, topleft, bottomright, bottomleft; default topright).
.EXAMPLE
  tools\Record-PlayerCam.ps1 -Item "Daytona USA" -Collection "Sega Model 2" -ManifestDir D:\ArcadeMaster\manifest
  tools\Record-PlayerCam.ps1 -Stop -ManifestDir D:\ArcadeMaster\manifest        # the end hook
  tools\Record-PlayerCam.ps1 -List                                              # the cameras and microphones found
#>
param(
  [string]$Item,
  [string]$Collection = '',
  [Parameter(Mandatory)][string]$ManifestDir,
  [int]$Wait = 8,                    # seconds after the start before recording (the launcher's own window comes first)
  [int]$MaxMinutes = 20,
  [int]$MinSeconds = 20,             # a shorter game is not kept
  [int]$Clips = 3,
  [int]$ClipSeconds = 10,
  [double]$KeepGB = 30,               # the folder's size limit
  [double]$MinFreeGB = 15,            # and the drive keeps this much free (old recordings make way; under it, no recording)
  [string]$FFmpeg,
  [switch]$Stop,
  [switch]$List
)
$ErrorActionPreference = 'Stop'
$playDir = Join-Path $ManifestDir 'play'; New-Item -ItemType Directory -Force $playDir | Out-Null
$state = Join-Path $playDir 'cam.json'
$logFile = Join-Path $playDir 'play.log'
function Write-CamLog([string]$s) { try { Add-Content $logFile ("[{0}] cam: {1}" -f (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'), $s) -Encoding UTF8 } catch { } }

if ($Stop) {
  # the game ended: the recording stops; the recorder sees ffmpeg gone, joins the pieces and cuts the highlights
  if (Test-Path $state) {
    try { $s = Get-Content $state -Raw | ConvertFrom-Json; if ($s.ffmpeg) { Stop-Process -Id ([int]$s.ffmpeg) -Force -ErrorAction SilentlyContinue } } catch { }
  }
  return
}

if (-not $FFmpeg) { . (Join-Path $PSScriptRoot 'lib\AmFFmpeg.ps1'); $FFmpeg = Find-AmFFmpeg -Root (Split-Path $ManifestDir) }
if (-not $FFmpeg) { Write-CamLog 'no ffmpeg - not recorded'; return }

# ---- the camera and its microphone (DirectShow names)
function Get-CamDevices {
  $o = & cmd /c "`"$FFmpeg`" -hide_banner -list_devices true -f dshow -i dummy 2>&1"
  $v = @(); $a = @()
  foreach ($l in $o) { if ($l -match '"([^"]+)" \((video|audio)\)') { if ($Matches[2] -eq 'video') { $v += $Matches[1] } else { $a += $Matches[1] } } }
  # screen-capture and virtual cameras are not a camera pointed at the players
  $v = @($v | Where-Object { $_ -notmatch '(?i)screen|virtual|obs|capture card|droidcam' })
  [pscustomobject]@{ video = $v; audio = $a }
}
$dev = Get-CamDevices
if ($List) { "cameras:     $($dev.video -join ' | ')"; "microphones: $($dev.audio -join ' | ')"; return }

$ui = $null; $uiFile = Join-Path $ManifestDir 'ui.json'
if (Test-Path -LiteralPath $uiFile) { try { $ui = Get-Content -LiteralPath $uiFile -Raw | ConvertFrom-Json } catch { } }
if ($ui -and $null -ne $ui.playerCam -and -not [bool]$ui.playerCam) { return }
$cam = if ($ui -and $ui.playerCamDevice) { $ui.playerCamDevice } else { $dev.video | Select-Object -First 1 }
if (-not $cam -or $dev.video -notcontains $cam) { Write-CamLog "no camera found ($($dev.video -join ', ')) - not recorded"; return }
# the camera's own microphone: same make in the name (Logi C270 HD WebCam -> Microphone (Logi C270 HD WebCam))
$mic = $dev.audio | Where-Object { $_ -like "*$cam*" } | Select-Object -First 1
if (-not $mic) { $mic = $dev.audio | Where-Object { $_ -match '(?i)cam' } | Select-Object -First 1 }
$corner = if ($ui -and $ui.playerCamCorner) { "$($ui.playerCamCorner)".ToLower() } else { 'topright' }
$pos = @{ topright = 'W-w-24:24'; topleft = '24:24'; bottomright = 'W-w-24:H-h-24'; bottomleft = '24:H-h-24' }[$corner]
if (-not $pos) { $pos = 'W-w-24:24' }

$key = "_$($Collection):$Item"
$cur = Join-Path $playDir 'current.json'
function Test-StillPlaying { try { (Get-Content $cur -Raw | ConvertFrom-Json).key -eq $key } catch { $false } }

Start-Sleep -Seconds $Wait
if (-not (Test-StillPlaying)) { Write-CamLog "$Collection / $Item ended within $Wait s - not recorded"; return }

$outDir = Join-Path $ManifestDir 'player-cam'; New-Item -ItemType Directory -Force $outDir | Out-Null
# ---- room on the disk (RACE1 2026-12-26: D: had 41 GB free, so a 30 GB folder alone would nearly fill it): the folder
# stays under -KeepGB AND the drive keeps -MinFreeGB free. The oldest whole recordings go first, highlights last.
function Invoke-CamRoom([string]$Except) {
  try {
    $drive = New-Object IO.DriveInfo ((Resolve-Path -LiteralPath $outDir).Path.Substring(0, 1))
    $all = @(Get-ChildItem -LiteralPath $outDir -Filter *.mp4 -File)
    $sum = ($all | Measure-Object Length -Sum).Sum; $free = $drive.AvailableFreeSpace
    foreach ($f in @($all | Sort-Object @{ e = { $_.Name -like '* highlights.mp4' } }, LastWriteTime)) {
      if ($sum -le $KeepGB * 1GB -and $free -ge $MinFreeGB * 1GB) { break }
      if ($f.FullName -eq $Except) { continue }
      $sum -= $f.Length; $free += $f.Length; Remove-Item -LiteralPath $f.FullName -Force; Write-CamLog "room: removed $($f.Name)"
    }
    return $drive.AvailableFreeSpace
  } catch { return [long]::MaxValue }
}
if ((Invoke-CamRoom) -lt $MinFreeGB * 1GB) { Write-CamLog ("$Collection / $Item not recorded: under {0} GB free on the drive, even with the old recordings removed" -f $MinFreeGB); return }
$safe = ($Item -replace '[\\/:*?"<>|]', '_').Trim()
$stamp = (Get-Date).ToString('yyyy-MM-dd HHmm')
$final = Join-Path $outDir "$stamp $safe.mp4"
if (-not (Get-Command Remove-AmTree -ErrorAction SilentlyContinue)) { . (Join-Path $PSScriptRoot 'lib\AmFs.ps1') }
$work = Join-Path $outDir (".work-{0}" -f [guid]::NewGuid().ToString('N')); New-Item -ItemType Directory -Force $work | Out-Null

if (-not (Get-Command Test-AmNvenc -ErrorAction SilentlyContinue)) { . (Join-Path $PSScriptRoot 'lib\AmFFmpeg.ps1') }
$enc = if (Test-AmNvenc $FFmpeg) { @('-c:v', 'h264_nvenc', '-preset', 'p4', '-b:v', '5M') } else { @('-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', '-threads', '4') }
$camIn = if ($mic) { "video=$cam`:audio=$mic" } else { "video=$cam" }
# the screen scaled to 1280x720; the camera mirrored (like a selfie), a third of the width, in a white frame
$fc = "[0:v]hwdownload,format=bgra,scale=1280:720[s];[1:v]hflip,scale=416:-2,pad=iw+8:ih+8:4:4:white[c];[s][c]overlay=$pos`:eof_action=pass,format=yuv420p[v]"
$started = Get-Date; $parts = @(); $n = 0
# Windows' screen capture (ddagrab) drops out when a game switches its screen mode; then a new piece starts while the
# game still runs, and the pieces are joined at the end
while ((Test-StillPlaying) -and ((Get-Date) - $started).TotalMinutes -lt $MaxMinutes) {
  $n++; $part = Join-Path $work ("part{0:D2}.mp4" -f $n); $errFile = Join-Path $work ("part{0:D2}.err" -f $n)
  $left = [int]($MaxMinutes * 60 - ((Get-Date) - $started).TotalSeconds); if ($left -lt 5) { break }
  $ffArgs = @('-hide_banner', '-loglevel', 'error', '-y',
    '-f', 'lavfi', '-i', 'ddagrab=output_idx=0:framerate=30',
    '-f', 'dshow', '-rtbufsize', '200M', '-video_size', '1280x720', '-framerate', '30', '-vcodec', 'mjpeg', '-i', $camIn,
    '-filter_complex', $fc, '-map', '[v]') + $(if ($mic) { @('-map', '1:a', '-c:a', 'aac', '-b:a', '128k') } else { @() }) +
    $enc + @('-r', '30', '-t', "$left", '-movflags', '+frag_keyframe+empty_moov+default_base_moof', '-frag_duration', '1000000', $part)
  $p = Start-Process -FilePath $FFmpeg -ArgumentList ($ffArgs | ForEach-Object { if ($_ -match '[\s:=]') { '"' + $_ + '"' } else { $_ } }) -WindowStyle Hidden -PassThru -RedirectStandardError $errFile
  $null = $p.Handle
  [IO.File]::WriteAllText($state, (@{ ffmpeg = $p.Id; item = $Item; collection = $Collection; out = $final } | ConvertTo-Json))
  try { $p.PriorityClass = 'BelowNormal' } catch { }
  if ($n -eq 1) { Write-CamLog ("$Collection / $Item recording: camera $cam, sound {0}, window {1}" -f $(if ($mic) { $mic } else { 'none' }), $corner) }
  $p.WaitForExit()
  Remove-Item $state -ErrorAction SilentlyContinue
  if ((Test-Path $part) -and (Get-Item $part).Length -gt 200KB) { $parts += $part }
  else {
    $err = if (Test-Path $errFile) { ([IO.File]::ReadAllText($errFile) -replace '\s+', ' ').Trim() } else { '' }
    Write-CamLog "$Collection / $Item piece $n failed$(if ($err) { ": $err" })"
    if ($n -ge 3 -and -not $parts) { break }
  }
  if (Test-StillPlaying) { Start-Sleep -Seconds 2 }
  if ($n -ge 12) { break }
}

$took = ((Get-Date) - $started).TotalSeconds
if (-not $parts -or $took -lt $MinSeconds) {
  Write-CamLog ("$Collection / $Item not kept ({0:N0} s recorded)" -f $took); Remove-AmTree $work; return
}
# ---- one file (pieces joined without encoding again; faststart so it plays at once anywhere)
$partsFile = Join-Path $work 'parts.txt'
[IO.File]::WriteAllLines($partsFile, [string[]]($parts | ForEach-Object { "file '" + ($_ -replace "'", "'\''") + "'" }))
& cmd /c "`"$FFmpeg`" -hide_banner -loglevel error -y -f concat -safe 0 -i `"$partsFile`" -c copy -movflags +faststart `"$final`" 2>&1" | Out-Null
if (-not (Test-Path -LiteralPath $final)) { Write-CamLog "$Collection / $Item pieces could not be joined"; Remove-AmTree $work; return }
Write-CamLog ("$Collection / $Item saved: {0} ({1:N0} s, {2:N0} MB)" -f (Split-Path $final -Leaf), $took, ((Get-Item -LiteralPath $final).Length / 1MB))

# ---- highlights: the loudest seconds of the players' sound, at least 20 s apart
if ($mic) {
  try {
    $o = & cmd /c "`"$FFmpeg`" -hide_banner -nostats -i `"$final`" -vn -af aresample=8000,asetnsamples=n=8000,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level -f null - 2>&1"
    $sec = @(); $t = 0.0
    foreach ($l in $o) {
      if ($l -match 'pts_time:([\d.]+)') { $t = [double]$Matches[1] }
      elseif ($l -match 'RMS_level=(-?[\d.]+|-inf)') { if ($Matches[1] -ne '-inf') { $sec += [pscustomobject]@{ t = $t; db = [double]$Matches[1] } } }
    }
    $total = [double]$took
    $quiet = if ($sec) { ($sec | Sort-Object db | Select-Object -Index ([int]($sec.Count / 2))).db } else { 0 }   # the room's usual level
    $picks = @()
    foreach ($s in ($sec | Sort-Object db -Descending)) {
      if ($picks.Count -ge $Clips) { break }
      if ($s.db -lt $quiet + 6) { break }                       # not clearly louder than the room: no more highlights
      if (@($picks | Where-Object { [math]::Abs($_.t - $s.t) -lt 20 }).Count) { continue }
      $picks += $s
    }
    if ($picks) {
      $hl = Join-Path $outDir "$stamp $safe highlights.mp4"; $i = 0; $cl = @()
      foreach ($pk in ($picks | Sort-Object t)) {
        $i++; $from = [math]::Max(0, $pk.t - [int]($ClipSeconds * 0.6)); $c = Join-Path $work "hl$i.mp4"
        & cmd /c "`"$FFmpeg`" -hide_banner -loglevel error -y -ss $from -i `"$final`" -t $ClipSeconds -vf fade=in:0:8 -c:v libx264 -preset veryfast -crf 22 -c:a aac -b:a 128k `"$c`" 2>&1" | Out-Null
        if (Test-Path $c) { $cl += $c }
      }
      if ($cl) {
        $hlList = Join-Path $work 'hl.txt'; [IO.File]::WriteAllLines($hlList, [string[]]($cl | ForEach-Object { "file '" + ($_ -replace "'", "'\''") + "'" }))
        & cmd /c "`"$FFmpeg`" -hide_banner -loglevel error -y -f concat -safe 0 -i `"$hlList`" -c copy -movflags +faststart `"$hl`" 2>&1" | Out-Null
        if (Test-Path -LiteralPath $hl) { Write-CamLog ("$Collection / $Item highlights: {0} moment(s) at {1}" -f $cl.Count, (($picks | Sort-Object t | ForEach-Object { '{0:N0} s' -f $_.t }) -join ', ')) }
      }
    }
    else { Write-CamLog "$Collection / $Item no highlights (nothing clearly louder than the room)" }
  } catch { Write-CamLog "$Collection / $Item highlights not made: $($_.Exception.Message)" }
}
Remove-AmTree $work

# ---- room on the disk after saving
$null = Invoke-CamRoom -Except $final
