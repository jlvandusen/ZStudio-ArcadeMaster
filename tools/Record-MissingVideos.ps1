<#
.SYNOPSIS
  Fills the menu videos that are still missing, by itself (James 2026-11-29: "you visit the game then load it recording
  the attract playing and then close it in 2mins ... that would be a way to auto update them all"). For each game of the
  game lists that has no video (medium_artwork\video or am_video):
    1. an arcade game (its item is a MAME set name) first gets ArcadeDB's gameplay video (tools\Get-ArcadeDbArt.py)
    2. otherwise the game is started exactly as the frontend starts it (the list's launcher, or the game's own one in
       collections\<list>\launchers\<item>.conf; the same %ITEM_...% values), left to load (-LoadSec), its attract mode
       recorded (-RecordSec, the main screen, like tools\Record-GameClip.ps1), then closed - all inside -MaxSec
    3. the clip is kept as video\<item>.mp4 and am_video\<item>.mp4 (one file, two names), and listed in
       <manifest>\clips-recorded.txt
  Closing: WM_CLOSE to the game's windows, then the process tree it started, then any program that started meanwhile
  from ArcadeMaster's own folders (an emulator that detached from its launcher). Nothing else is touched.
  Run it when nobody is playing: the games take the main screen while they record. -Max limits a run; the next run goes
  on with the games still missing. A run is logged in <manifest>\record-missing-videos.log.
.EXAMPLE
  tools\Record-MissingVideos.ps1 -RetroFE D:\ArcadeMaster\frontend\CORE-am -ManifestDir D:\ArcadeMaster\manifest -WhatIf
  tools\Record-MissingVideos.ps1 -RetroFE ... -ManifestDir ... -Lists 'More Arcade Boards','Naomi' -Max 10
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [Parameter(Mandatory)][string]$ManifestDir,
  [string[]]$Lists,                  # default: every game list (not menus, not the merged Racing / Arcade ... views, not Tools)
  [int]$Max = 10,
  [int]$LoadSec = 35,
  [int]$RecordSec = 45,
  [int]$MaxSec = 120,
  [switch]$NoArcadeDb,
  [switch]$WhatIf
)
$ErrorActionPreference = 'Stop'
$t = $PSScriptRoot
$cols = Join-Path $RetroFE 'collections'
$log = Join-Path $ManifestDir 'record-missing-videos.log'
function Say([string]$m) { Write-Host $m; try { Add-Content $log ("[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $m) -Encoding UTF8 } catch { } }
function Conf([string]$file) { $h = @{}; if (Test-Path -LiteralPath $file) { foreach ($l in Get-Content -LiteralPath $file) { if ($l -match '^\s*([^#=]+?)\s*=\s*(.*)$') { $h[$Matches[1].Trim()] = $Matches[2].Trim() } } }; $h }
. (Join-Path $t 'lib\AmPython.ps1'); $py = Find-AmPython
. (Join-Path $t 'lib\AmClipCheck.ps1')
Add-Type -AssemblyName System.Windows.Forms
if (-not ('AmFg' -as [type])) {
  Add-Type @'
using System; using System.Runtime.InteropServices;
public static class AmFg {
  [StructLayout(LayoutKind.Sequential)] struct R { public int L, T, Rt, B; }
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out R r);
  public class Info { public uint Pid; public int W, H; }
  // the window in front: its program and its size
  public static Info Front() { var i = new Info(); IntPtr h = GetForegroundWindow(); if (h == IntPtr.Zero) return i; uint p; GetWindowThreadProcessId(h, out p); i.Pid = p; R r; if (GetWindowRect(h, out r)) { i.W = r.Rt - r.L; i.H = r.B - r.T; } return i; }

  delegate bool CB(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(CB cb, IntPtr l);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] static extern void keybd_event(byte k, byte s, uint f, UIntPtr e);
  // a visible window of at least minArea pixels whose program is not in 'old' (started before the game): the game's
  // own window when it opened behind its launcher (TeknoParrot's small "game running" window stays in front)
  public static IntPtr BigNew(System.Collections.Generic.HashSet<int> old, long minArea, out uint pid)
  {
      IntPtr found = IntPtr.Zero; uint fp = 0;
      EnumWindows(delegate(IntPtr h, IntPtr l) {
          if (!IsWindowVisible(h)) return true;
          uint p; GetWindowThreadProcessId(h, out p); if (old.Contains((int)p)) return true;
          R r; if (!GetWindowRect(h, out r)) return true;
          if ((long)(r.Rt - r.L) * (r.B - r.T) >= minArea) { found = h; fp = p; return false; }
          return true;
      }, IntPtr.Zero);
      pid = fp; return found;
  }
  // brings it to the front (an Alt tap lets a background program take the foreground)
  public static void Front(IntPtr h) { keybd_event(0x12, 0, 0, UIntPtr.Zero); ShowWindow(h, 9); SetForegroundWindow(h); keybd_event(0x12, 0, 2, UIntPtr.Zero); }
}
'@
}
. (Join-Path $t 'lib\AmFFmpeg.ps1'); $ffmpeg = Find-AmFFmpeg -Root (Split-Path $ManifestDir)
if (-not $ffmpeg -and -not $WhatIf) { Say 'ERROR no ffmpeg - nothing can be recorded'; exit 1 }
$amRoot = Split-Path $ManifestDir

# ---------------------------------------------------------------- which games
if (-not $Lists) {
  $Lists = @(Get-ChildItem $cols -Directory | Where-Object {
    $n = $_.Name
    (Test-Path (Join-Path $_.FullName 'settings.conf')) -and -not (Test-Path (Join-Path $_.FullName 'menu.txt')) -and
    -not (Get-ChildItem $_.FullName -Filter '*.sub' -File -ErrorAction SilentlyContinue | Select-Object -First 1) -and
    $n -notmatch '^(Main|Tools|SETTINGS.*|Recently Played|zzzShutdown)$' -and $n -notmatch '\.am-bak'
  } | ForEach-Object Name)
}
$todo = [System.Collections.Generic.List[object]]::new()
foreach ($l in $Lists) {
  $dir = Join-Path $cols $l; $c = Conf (Join-Path $dir 'settings.conf')
  $lp = $c['list.path']; $listDir = if (-not $lp) { Join-Path $dir 'roms' } elseif ([IO.Path]::IsPathRooted($lp)) { $lp } else { Join-Path $RetroFE $lp }
  $exts = @(("$($c['list.extensions'])" -split ',') | ForEach-Object { $_.Trim().TrimStart('.').ToLower() } | Where-Object { $_ })
  $inc = Join-Path $dir 'include.txt'; $exc = Join-Path $dir 'exclude.txt'
  $excl = if (Test-Path $exc) { @(Get-Content $exc | ForEach-Object { $_.Trim() }) } else { @() }
  $files = @{}
  foreach ($f in Get-ChildItem -LiteralPath $listDir -File -ErrorAction SilentlyContinue) { if (-not $exts.Count -or $exts -contains $f.Extension.TrimStart('.').ToLower()) { if (-not $files.ContainsKey($f.BaseName)) { $files[$f.BaseName] = $f.FullName } } }
  $items = if (Test-Path $inc) { @(Get-Content $inc | ForEach-Object { $_.Trim() } | Where-Object { $_ }) } else { @($files.Keys | Sort-Object) }
  foreach ($it in $items) {
    if ($excl -contains $it) { continue }
    $has = $false
    foreach ($k in 'video', 'am_video') { if (Get-ChildItem -LiteralPath (Join-Path $dir "medium_artwork\$k") -Filter "$it.*" -File -ErrorAction SilentlyContinue | Select-Object -First 1) { $has = $true; break } }
    if ($has) { continue }
    $own = Join-Path $dir "launchers\$it.conf"
    $ln = if (Test-Path -LiteralPath $own) { (Get-Content -LiteralPath $own | Where-Object { $_.Trim() } | Select-Object -First 1).Trim() } else { ("$($c['launcher'])").Replace('%ITEM_COLLECTION_NAME%', $l) }
    $path = if ($files.ContainsKey($it)) { $files[$it] } else { Join-Path $listDir $it }
    $todo.Add([pscustomobject]@{ List = $l; Item = $it; Launcher = $ln; Path = $path; Dir = $dir })
  }
}
Say ("=== {0} game(s) without a video in {1} list(s); this run: up to {2}{3}" -f $todo.Count, $Lists.Count, $Max, $(if ($WhatIf) { ' - what it would do, nothing runs' } else { '' }))

# ---------------------------------------------------------------- one game
function Expand([string]$s, $g) {
  $s.Replace('%ITEM_FILEPATH%', $g.Path).Replace('%ITEM_NAME%', $g.Item).Replace('%ITEM_FILENAME%', [IO.Path]::GetFileName($g.Path)).
    Replace('%ITEM_DIRECTORY%', [IO.Path]::GetDirectoryName($g.Path)).Replace('%ITEM_COLLECTION_NAME%', $g.List).Replace('%RETROFE_PATH%', $RetroFE).
    Replace('%COLLECTION_PATH%', $g.Dir).Replace('%CMD%', $env:COMSPEC)
}
$done = 0; $recorded = 0; $fromDb = 0
foreach ($g in $todo) {
  if ($done -ge $Max) { break }
  $done++
  # 1. ArcadeDB
  if (-not $NoArcadeDb -and $py -and $g.Item -cmatch '^[a-z0-9_]{2,20}$') {
    if ($WhatIf) { Say ("{0} / {1}: ArcadeDB first, then record if it has none" -f $g.List, $g.Item) }
    else {
      $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
      & $py (Join-Path $t 'Get-ArcadeDbArt.py') --retrofe $RetroFE --manifest $ManifestDir --list $g.List --item $g.Item --kinds video 2>&1 | Out-Null
      $ErrorActionPreference = $eap
      $v = Get-ChildItem -LiteralPath (Join-Path $g.Dir 'medium_artwork\video') -Filter "$($g.Item).*" -File -ErrorAction SilentlyContinue | Select-Object -First 1
      if ($v) { $fromDb++; Say ("{0} / {1}: video from ArcadeDB" -f $g.List, $g.Item); continue }
    }
  }
  # 2. the game's launcher
  $lc = Conf (Join-Path $RetroFE "launchers.windows\$($g.Launcher).conf")
  if (-not $lc['executable']) { Say ("{0} / {1}: no launcher '{2}' - skipped" -f $g.List, $g.Item, $g.Launcher); continue }
  $exe = Expand $lc['executable'] $g; if (-not [IO.Path]::IsPathRooted($exe)) { $exe = Join-Path $RetroFE $exe }
  $args = Expand "$($lc['arguments'])" $g
  $cwd = if ($lc['currentDirectory']) { Expand $lc['currentDirectory'] $g } else { Split-Path $exe }
  if (-not [IO.Path]::IsPathRooted($cwd)) { $cwd = Join-Path $RetroFE $cwd }
  # TeknoParrot keeps its own "Game Running" window in front, and some games draw in a small window behind it: recorded
  # unattended, the clip showed TeknoParrot's window over the menu (After Burner Climax, 2026-11-29). Its games get their
  # video when they are played (tools\Record-GameClip.ps1 records those fine).
  if ($exe -match '(?i)teknoparrot') { Say ("{0} / {1}: TeknoParrot game - recorded when it is played, not here" -f $g.List, $g.Item); continue }
  if ($WhatIf) { Say ("{0} / {1}: would start {2} {3}" -f $g.List, $g.Item, $exe, $args); continue }
  if (-not (Test-Path -LiteralPath $exe)) { Say ("{0} / {1}: {2} not found - skipped" -f $g.List, $g.Item, $exe); continue }
  $before = @{}; foreach ($p in Get-Process -ErrorAction SilentlyContinue) { $before[$p.Id] = $true }
  $start = Get-Date
  Say ("{0} / {1}: starting" -f $g.List, $g.Item)
  try { $proc = Start-Process -FilePath $exe -ArgumentList $args -WorkingDirectory $cwd -PassThru } catch { Say ("    could not start: {0}" -f $_.Exception.Message); continue }
  # 3. record the main screen - only when the game is really up: the window in front belongs to a program this game
  # started and covers most of the screen. Not the frontend, not an error box (Daphne's "Bad command line" box was
  # recorded over the menu as a "video", 2026-11-29), not TeknoParrot's small "game running" window. Checked every 3 s
  # until it is up: -LoadSec at most, 90 s for TeknoParrot and .bat games, which load slower (they were given up on at 35 s)
  $tmp = Join-Path $env:TEMP ("am-attract-{0}.mp4" -f [guid]::NewGuid().ToString('N'))
  $sc = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  # big enough for a game: a windowed game is 640x480 (After Burner Climax in TeknoParrot's BudgieLoader); an error box
  # is far smaller (Daphne's, TeknoParrot's 426x159)
  $minArea = [Math]::Min([long]($sc.Width * $sc.Height * 0.5), 600 * 400)
  $limit = if ($exe -match '(?i)teknoparrot' -or "$args" -match '(?i)\.bat"?$|teknoparrot') { [Math]::Max($LoadSec, 90) } else { $LoadSec }
  $waited = 0; $up = $false
  Start-Sleep -Seconds ([Math]::Min(10, $limit))
  $waited = [Math]::Min(10, $limit)
  $old = New-Object 'System.Collections.Generic.HashSet[int]'; foreach ($k in $before.Keys) { [void]$old.Add([int]$k) }
  while ($true) {
    $fg = [AmFg]::Front()
    $up = $fg.Pid -and -not $before.ContainsKey([int]$fg.Pid) -and ($fg.W * $fg.H) -ge $minArea
    # the console a .bat game runs in (Windows Terminal is the default console on Windows 11) is not the game (Wreckfest on RACE2, 2026-12-26: recorded as the game, then closed)
    if ($up) { try { if ((Get-Process -Id ([int]$fg.Pid)).ProcessName -match '^(WindowsTerminal|OpenConsole|cmd|conhost)$') { $up = $false } } catch { } }
    if (-not $up) {
      # the game's window may have opened behind its launcher: find it and bring it to the front
      $bp = [uint32]0; $bh = [AmFg]::BigNew($old, [long]$minArea, [ref]$bp)
      if ($bh -ne [IntPtr]::Zero) { [AmFg]::Front($bh); Start-Sleep -Milliseconds 500; $fg = [AmFg]::Front(); $up = $fg.Pid -and -not $before.ContainsKey([int]$fg.Pid) -and ($fg.W * $fg.H) -ge $minArea }
    }
    if ($up -or $waited -ge $limit) { break }
    Start-Sleep -Seconds 3; $waited += 3
  }
  # up: give the attract mode a few seconds past the first picture (a loading or warning screen comes first)
  if ($up) { Start-Sleep -Seconds ([Math]::Min(8, [Math]::Max(0, $limit - $waited))) }
  $ff = $null
  if ($up) {
    $rec = [Math]::Max(10, [Math]::Min($RecordSec, $MaxSec - $LoadSec - 10))
    if (-not (Get-Command Test-AmNvenc -ErrorAction SilentlyContinue)) { . (Join-Path $PSScriptRoot 'lib\AmFFmpeg.ps1') }
    $enc = if (Test-AmNvenc $ffmpeg) { '-c:v h264_nvenc -preset p4 -b:v 3M' } else { '-c:v libx264 -preset veryfast -crf 23' }
    $ff = Start-Process -FilePath $ffmpeg -ArgumentList ("-hide_banner -loglevel error -y -f lavfi -i ddagrab=output_idx=0:framerate=30 -t {0} -vf hwdownload,format=bgra,scale=1280:720,format=yuv420p {1} -movflags +faststart `"{2}`"" -f $rec, $enc, $tmp) -WindowStyle Hidden -PassThru
    $null = $ff.Handle
    if (-not $ff.WaitForExit(($rec + 20) * 1000)) { try { $ff.Kill() } catch { } }
  } else {
    $who = if ($fg.Pid) { try { (Get-Process -Id ([int]$fg.Pid)).ProcessName } catch { '?' } } else { 'nothing' }
    Say ("    the game did not come up full screen after {0} s (in front: {1}, {2}x{3}) - not recorded" -f $waited, $who, $fg.W, $fg.H)
  }
  # 4. close what it started
  try { $proc.CloseMainWindow() | Out-Null } catch { }
  Start-Sleep -Seconds 3
  try { if (-not $proc.HasExited) { & taskkill.exe /PID $proc.Id /T /F 2>$null | Out-Null } } catch { }
  # never Windows' own folder: a cmd.exe launcher's folder is System32, and a new Windows program there is not the game's
  $win = $env:WINDIR.TrimEnd('\').ToLower() + '\'
  $roots = @($amRoot, $RetroFE, (Split-Path $exe)) | Where-Object { $_ } | ForEach-Object { $_.TrimEnd('\').ToLower() + '\' } | Where-Object { -not $_.StartsWith($win) }
  # then what this game started and left behind (an emulator a .bat started and let go of - Daphne lives on
  # F:\Emulators): a program from ArcadeMaster's folders, or one that started during the game AND has a window of its
  # own. Never a windowless tool (it closed the grep / timeout of a session working beside it, 2026-11-29), never
  # Windows' own programs, Git, Python or ArcadeMaster's helpers.
  foreach ($p in Get-Process -ErrorAction SilentlyContinue) {
    if ($before.ContainsKey($p.Id) -or $p.Id -eq $PID -or ($ff -and $p.Id -eq $ff.Id)) { continue }
    $pp = $null; try { $pp = $p.Path } catch { }
    if (-not $pp -or $p.ProcessName -match '^(retrofe|AmPanel|ArcadeMaster|LEDBlinky|powershell|pwsh|python|pythonw|conhost|ffmpeg|explorer|Code|claude|node|git|bash|sh|WindowsTerminal|OpenConsole)$') { continue }
    $pl = $pp.ToLower()
    if ($pl.StartsWith($win) -or $pl -match '\\git\\|\\python\d*\\|\\nodejs\\|\\microsoft vs code\\') { continue }
    $st = $null; try { $st = $p.StartTime } catch { }
    $ours = @($roots | Where-Object { $pl.StartsWith($_) }).Count -gt 0
    $during = $st -and $st -ge $start -and $p.MainWindowHandle -ne [IntPtr]::Zero
    if ($ours -or $during) { try { Stop-Process -Id $p.Id -Force; Say ("    closed {0}" -f $p.ProcessName) } catch { } }
  }
  $took = ((Get-Date) - $start).TotalSeconds
  # most of it a black or still screen (a start-up check, a hung game): not a menu video
  $dull = if ((Test-Path $tmp) -and (Get-Item $tmp).Length -ge 100KB) { Get-ClipDull $ffmpeg $tmp } else { 0 }
  if ($dull -ge 0.6) { Say ("    not kept: {0:P0} of it is a black or still screen" -f $dull); Remove-Item $tmp -ErrorAction SilentlyContinue }
  if ((Test-Path $tmp) -and (Get-Item $tmp).Length -ge 100KB) {
    $vd = Join-Path $g.Dir 'medium_artwork\video'; $ad = Join-Path $g.Dir 'medium_artwork\am_video'
    New-Item -ItemType Directory -Force $vd, $ad | Out-Null
    $dst = Join-Path $vd "$($g.Item).mp4"; Copy-Item $tmp $dst -Force
    $dst2 = Join-Path $ad "$($g.Item).mp4"
    try { New-Item -ItemType HardLink -Path $dst2 -Target $dst -Force -ErrorAction Stop | Out-Null } catch { Copy-Item $dst $dst2 -Force }
    Add-Content (Join-Path $ManifestDir 'clips-recorded.txt') ("{0}`t{1}`t{2}`tattract" -f (Get-Date).ToString('s'), $g.List, $g.Item) -Encoding UTF8
    $recorded++; Say ("    recorded {0} s of its attract mode ({1:N0} s in all)" -f $rec, $took)
  } else { Say ("    nothing usable recorded (the game may not have shown a picture) - {0:N0} s" -f $took) }
  Remove-Item $tmp -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 2
}
Say ("=== done: {0} from ArcadeDB, {1} recorded; {2} still without a video" -f $fromDb, $recorded, [Math]::Max(0, $todo.Count - $fromDb - $recorded))
