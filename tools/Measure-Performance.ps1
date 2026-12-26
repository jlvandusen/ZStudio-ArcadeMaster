<#
.SYNOPSIS
  Measures the release targets of docs\RELEASE-CHECKLIST.md section 2 on THIS cabinet, on its whole library, the way a
  player meets them: boot to menu, open a list (cold and warm), scroll, letter jump, filter, favourites, search, and
  back from a game. It drives the real frontend with simulated key presses and reads RetroFE's own Performance Log
  (Tools > Performance Log On-Off = settings.conf perfLog; this script sets perfLog = 1 for one-second windows while it
  runs and puts the old value back). Every number is written with the disk's idle time over the same seconds, because
  a busy disk (a scan, an update, a copy) changes them more than any code does.

  What is measured, and where it comes from:
    boot prep      the launcher's 'boot prep N s' line (everything before RetroFE starts)
    boot to menu   RetroFE's process start -> the main menu's first render pass in log.txt
    open list      RetroFE's '[Perf] open <list>: N ms' line; the first open after the start is cold, later ones warm
    scroll         the Down key held, then tapped 12 times a second: frame p99 / max of each 1 s window, hitches
    letter jump    Z / X (letterDown / letterUp), each 1.5 s apart: the slowest frame while it happens
    filter         Right / Left (next / previous filter); favourites: V (favPlaylist)
    search         AmPanel's search (src\panel\Search.cs SearchIndex.Find) on this cabinet's search-index.json,
                   timed per keystroke while typing whole titles (the window draws the results right after)
    back from game a MAME game started from the list and left with Esc: emulator gone -> RetroFE's 'Execution
                   completed' (it draws the menu again from the next frame), and the same game still selected
  Lists are opened through the cabinet link's command port ('show <list>', patch 0028, the same command the search uses),
  so the test does not depend on where a list sits in the menus. Each measured open starts from another page (-AwayList,
  Tools): 'show' does nothing when the frontend is already in that list. A list something else opened first (the
  cabinet's start page, attract mode, the cabinet link) is reported as its cold open, with the time it happened.

  It stops a running frontend (exit.request + close) and starts it again through tools\Start-ArcadeMaster.ps1, as the
  shortcut does (without ArcadeMaster.exe's own update check). At the end the frontend is closed again if it was not
  running before (-LeaveRunning keeps it). Results: <ManifestDir>\perf\perf-<time>.json and .md, and the screen.
.EXAMPLE
  tools\Measure-Performance.ps1 -Root R:\ArcadeMaster\frontend\LEGENDS-am
  tools\Measure-Performance.ps1 -Root D:\ArcadeMaster\frontend\DRIVE -List Racing -GameList Arcades -Game outrun
  tools\Measure-Performance.ps1 -Root <root> -NoBoot -NoGame        # the frontend is already up: menus and search only
#>
param(
  [Parameter(Mandatory)][string]$Root,
  [string]$ManifestDir = (Join-Path (Split-Path (Split-Path $Root)) 'manifest'),
  [string[]]$List = @('Arcade'),       # the lists opened (the first one is also scrolled, jumped and filtered); the biggest first
  [int]$Opens = 3,                     # opens of each list: the first after a start is cold, the rest warm
  [string]$AwayList = 'Tools',         # a small list opened before each measured open: "show <list>" does nothing when
                                       # the frontend is already in that list (patch 0028), and Back from a start page
                                       # stays there, so every measured open must start from another page
  [string]$GameList = 'Arcades',       # back from a game: this list, this game (a MAME set that starts in seconds)
  [string]$Game = 'pacman',
  [int]$GameSec = 8,
  [string[]]$SearchWords = @('street fighter', 'pac man', 'mortal kombat', 'sonic', 'zelda', 'outrun'),
  [switch]$NoBoot,                     # measure the frontend that is running now (no restart: no boot or cold numbers)
  [switch]$NoGame,
  [switch]$LeaveRunning,
  [int]$DeferredWaitSec = 600,        # after the menu is up, wait for the boot's after-the-menu work (it uses the disk)
  [string]$Launcher,                   # the boot script to time (a copy under test); default tools\Start-ArcadeMaster.ps1
  [string]$Out
)
$ErrorActionPreference = 'Stop'
# set here, not as the parameter's default: Windows PowerShell 5.1 leaves $PSScriptRoot empty there
if (-not $Launcher) { $Launcher = Join-Path $PSScriptRoot 'Start-ArcadeMaster.ps1' }
$sc = Join-Path $Root 'settings.conf'; $rlog = Join-Path $Root 'log.txt'; $llog = Join-Path $Root 'arcademaster-launcher.log'
if (-not (Test-Path -LiteralPath $sc)) { throw "no settings.conf in $Root" }
if (-not $Out) { $Out = Join-Path $ManifestDir 'perf' }
New-Item -ItemType Directory -Force $Out | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$res = [ordered]@{ machine = $env:COMPUTERNAME; started = (Get-Date).ToString('s'); root = $Root }
function Say([string]$m) { Write-Host ("[{0:HH:mm:ss}] {1}" -f (Get-Date), $m) }

Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Text; using System.Collections.Generic;
public static class AmPerfInput {
  [StructLayout(LayoutKind.Sequential)] struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
  [StructLayout(LayoutKind.Sequential)] struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr dwExtraInfo; }
  [StructLayout(LayoutKind.Explicit)] struct UNION { [FieldOffset(0)] public KEYBDINPUT ki; [FieldOffset(0)] public MOUSEINPUT mi; }
  [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public UNION u; }
  [DllImport("user32.dll", SetLastError = true)] static extern uint SendInput(uint n, INPUT[] i, int size);
  [DllImport("user32.dll")] static extern uint MapVirtualKey(uint code, uint type);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
  static readonly HashSet<int> Ext = new HashSet<int> { 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0xA3, 0xA5 };
  public static void Key(int vk, bool up) {
    var i = new INPUT[1]; i[0].type = 1;
    i[0].u.ki.wVk = (ushort)vk; i[0].u.ki.wScan = (ushort)MapVirtualKey((uint)vk, 0);
    i[0].u.ki.dwFlags = (up ? 2u : 0u) | (Ext.Contains(vk) ? 1u : 0u);
    SendInput(1, i, Marshal.SizeOf(typeof(INPUT)));
  }
  // the frontend's main window: the visible window of that process whose title ends in "0" ("RetroFE 0"), else the first
  public static IntPtr MainWindow(int pid) {
    IntPtr best = IntPtr.Zero, any = IntPtr.Zero;
    EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p); if (p == pid && IsWindowVisible(h)) { var s = new StringBuilder(256); GetWindowText(h, s, 256); if (any == IntPtr.Zero) any = h; if (s.ToString().EndsWith("0")) best = h; } return true; }, IntPtr.Zero);
    return best != IntPtr.Zero ? best : any;
  }
  public static bool Focus(IntPtr h) {
    if (h == IntPtr.Zero) return false;
    Key(0x87, false); Key(0x87, true);   // F24: any input event lets this process set the foreground window
    ShowWindow(h, 5); SetForegroundWindow(h);
    return GetForegroundWindow() == h;
  }
}
'@
$VK = @{ Up = 0x26; Down = 0x28; Left = 0x25; Right = 0x27; Return = 0x0D; Back = 0x08; Esc = 0x1B; Z = 0x5A; X = 0x58; V = 0x56; F3 = 0x72; Space = 0x20; LShift = 0xA0; PageUp = 0x21 }
function Get-Rfe { Get-Process retrofe -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($Root, [StringComparison]::OrdinalIgnoreCase) } | Select-Object -First 1 }
function Focus-Rfe { $p = Get-Rfe; if (-not $p) { throw 'the frontend is not running' }; [void][AmPerfInput]::Focus([AmPerfInput]::MainWindow($p.Id)) }
function Tap([string]$k, [int]$holdMs = 60) { [AmPerfInput]::Key($VK[$k], $false); Start-Sleep -Milliseconds $holdMs; [AmPerfInput]::Key($VK[$k], $true) }
function Send-Link([string]$cmd) { $u = New-Object Net.Sockets.UdpClient; try { $b = [Text.Encoding]::UTF8.GetBytes($cmd); [void]$u.Send($b, $b.Length, '127.0.0.1', 47802) } finally { $u.Close() } }
# a menu action: through the link port ("press <controls.conf action>", fork e396759+, needs linkEvents = yes) when the
# frontend has it - no keyboard focus needed - else the key. RetroFE drops a command while the menu is still moving, so
# it is sent again until log.txt shows "[Link] press <action>". The lines read meanwhile are kept for the frame numbers.
$KeyOf = @{ letterDown = 'Z'; letterUp = 'X'; nextPlaylist = 'Right'; prevPlaylist = 'Left'; favPlaylist = 'V'; select = 'Return'; back = 'Back'; up = 'Up'; down = 'Down'; nextCyclePlaylist = 'LShift'; prevCyclePlaylist = 'Space' }
$script:pressOk = $null; $script:kept = New-Object Collections.Generic.List[string]
function Invoke-Action([string]$action) {
  if ($script:pressOk -ne $false) {
    for ($i = 0; $i -lt 8; $i++) {
      Send-Link "press`t$action"
      $until = (Get-Date).AddMilliseconds(700)   # the log line can lag: a quicker resend pressed twice
      while ((Get-Date) -lt $until) {
        foreach ($l in Read-NewLog) { $script:kept.Add($l); if ($l -match "\[Link\] press $([regex]::Escape($action))") { $script:pressOk = $true; return } }
        Start-Sleep -Milliseconds 25
      }
    }
    if ($null -eq $script:pressOk) { $script:pressOk = $false; Say 'this build has no link "press" command: keys are sent instead' }
  }
  Focus-Rfe; Tap $KeyOf[$action]
}
function Read-Kept { $a = @($script:kept) + @(Read-NewLog); $script:kept.Clear(); $a }

# --- the disk the frontend lives on: % idle over a stretch of time (two samples of the same counter)
$diskInst = $null
try {
  $letter = ([IO.Path]::GetPathRoot($Root)).TrimEnd('\').ToLower()
  $diskInst = (New-Object Diagnostics.PerformanceCounterCategory 'PhysicalDisk').GetInstanceNames() | Where-Object { $_ -ne '_Total' -and (" $($_.ToLower()) ").Contains(" $letter ") } | Select-Object -First 1
} catch { }
$disk = if ($diskInst) { New-Object Diagnostics.PerformanceCounter('PhysicalDisk', '% Idle Time', $diskInst) } else { $null }
function Start-Disk { if ($disk) { [void]$disk.NextValue() } }
function Stop-Disk { if ($disk) { [Math]::Round([Math]::Min(100, $disk.NextValue()), 0) } else { $null } }
$res.disk = "$diskInst"

# --- RetroFE's log, read from where we last were (it is rewritten at every start)
$script:logPos = 0L; $script:allHitches = New-Object Collections.Generic.List[string]; $script:openLog = New-Object Collections.Generic.List[object]
function Read-NewLog {
  if (-not (Test-Path -LiteralPath $rlog)) { return @() }
  $fs = New-Object IO.FileStream($rlog, 'Open', 'Read', 'ReadWrite, Delete')
  try {
    if ($fs.Length -lt $script:logPos) { $script:logPos = 0 }
    [void]$fs.Seek($script:logPos, 'Begin'); $sr = New-Object IO.StreamReader($fs); $txt = $sr.ReadToEnd(); $script:logPos = $fs.Length
    $new = @($txt -split "`r?`n" | Where-Object { $_ })
    # every hitch (a frame over 33 ms: logic / draw / present, state, item) of the run, for the report
    foreach ($l in $new) { if ($l -match '\[Perf\] hitch ') { $script:allHitches.Add(($l -replace '^\[\d{4}-\d\d-\d\d (\S+)\] \[INFO\] \[Perf\] ', '$1 ')) } }
    # every list open of the run, whoever asked for it (the boot's start page, attract mode, the cabinet link, the test)
    foreach ($l in $new) { if ($l -match '\[Perf\] open (.+?): ([\d.]+) ms') { $script:openLog.Add([pscustomobject]@{ list = $Matches[1]; ms = [double]$Matches[2]; at = (Get-LogTime $l); line = $l }) } }
    $new
  } finally { $fs.Close() }
}
function Get-LogTime([string]$l) { if ($l -match '^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+)\]') { [datetime]::ParseExact($Matches[1], 'yyyy-MM-dd HH:mm:ss.fff', $null) } }
function Wait-Log([string]$pattern, [int]$sec = 30) {
  $until = (Get-Date).AddSeconds($sec)
  while ((Get-Date) -lt $until) { foreach ($l in Read-NewLog) { if ($l -match $pattern) { return $l } }; Start-Sleep -Milliseconds 100 }
  return $null
}
# the frame windows ('[Perf] N frames ... p99 X max Y | hitches(>33.3ms) H') and hitch lines a stretch of input produced
function Get-Frames([string[]]$lines) {
  $w = @(foreach ($l in $lines) { if ($l -match '\[Perf\] (\d+) frames in [\d.]+s \| frame ms p50 ([\d.]+)\s+p95 ([\d.]+)\s+p99 ([\d.]+)\s+max ([\d.]+) \| hitches\(>[\d.]+ms\) (\d+)') { [pscustomobject]@{ frames = [int]$Matches[1]; p50 = [double]$Matches[2]; p99 = [double]$Matches[4]; max = [double]$Matches[5]; hitches = [int]$Matches[6] } } })
  $h = @(foreach ($l in $lines) { if ($l -match '\[Perf\] hitch ([\d.]+) ms: (.*)$') { "$($Matches[1]) ms ($($Matches[2].Trim()))" } })
  [ordered]@{
    windows = $w.Count
    p99 = if ($w) { ($w | Measure-Object p99 -Maximum).Maximum } else { $null }
    max = if ($w) { ($w | Measure-Object max -Maximum).Maximum } else { $null }
    over25 = @($w | Where-Object { $_.max -gt 25 }).Count
    hitches = ($w | Measure-Object hitches -Sum).Sum
    worst = @($h | Sort-Object { [double]($_ -split ' ')[0] } -Descending | Select-Object -First 3)
  }
}

# --- settings for the run: frame windows of 1 s, INFO log lines (perfLog writes nothing without them)
$orig = [IO.File]::ReadAllText($sc)
function Set-Conf([string]$txt, [string]$k, [string]$v) { if ($txt -match "(?m)^\s*$k\s*=") { [regex]::Replace($txt, "(?m)^(\s*$k\s*=\s*).*?(\r?)$", "`${1}$v`${2}") } else { $txt.TrimEnd() + "`r`n$k = $v`r`n" } }
$logLine = [regex]::Match($orig, '(?m)^\s*log\s*=\s*(.*?)\s*$').Groups[1].Value
$t = Set-Conf $orig 'perfLog' '1'
if ($logLine -notmatch 'INFO') { $t = Set-Conf $t 'log' 'ERROR,WARNING,INFO' }
$wasRunning = [bool](Get-Rfe)
function Stop-Frontend {
  $p = Get-Rfe; if (-not $p) { return }
  Set-Content -LiteralPath (Join-Path $Root 'exit.request') 'Measure-Performance' -Encoding ascii   # the launcher ends instead of restarting
  [void]$p.CloseMainWindow(); if (-not $p.WaitForExit(15000)) { Stop-Process -Id $p.Id -Force; [void]$p.WaitForExit(5000) }
  Start-Sleep -Seconds 2
}
# while this runs, the cabinet link marks this cabinet's game starts as a test: linked cabinets do not join them
# (2026-12-26: the back-from-a-game step on RACE2 left RACE1 sitting in a joined Out Run)
$linkFlag = Join-Path $Root 'link-test.flag'
Set-Content -LiteralPath $linkFlag 'Measure-Performance' -Encoding ascii
try {
  if ($NoBoot) {
    if (-not $wasRunning) { throw '-NoBoot: the frontend is not running' }
    Say 'measuring the running frontend (no restart); perfLog = 1 only takes effect if it was set before it started'
  } else {
    if ($wasRunning) { Say 'closing the running frontend'; Stop-Frontend }
    [IO.File]::WriteAllText($sc, $t, (New-Object Text.UTF8Encoding $false))
    # ---------------- 1. boot
    Say 'starting the frontend (tools\Start-ArcadeMaster.ps1)'
    $llogLen = if (Test-Path -LiteralPath $llog) { (Get-Item -LiteralPath $llog).Length } else { 0 }
    Start-Disk; $t0 = Get-Date
    $lp = Start-Process powershell -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', "`"$Launcher`"", '-Root', "`"$Root`"", '-ManifestDir', "`"$ManifestDir`"") -WindowStyle Hidden -PassThru
    $p = $null; $until = (Get-Date).AddMinutes(10)
    while (-not $p -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 200; $p = Get-Rfe; if ($lp.HasExited) { throw 'the launcher ended before RetroFE started (see arcademaster-launcher.log)' } }
    if (-not $p) { throw 'RetroFE did not start within 10 minutes' }
    $rStart = $p.StartTime; $prepIdle = Stop-Disk; Start-Disk
    $script:logPos = 0L; $script:allHitches = New-Object Collections.Generic.List[string]; $script:openLog.Clear()
    $ready = $null; $seenMain = $false; $until = (Get-Date).AddSeconds(120)
    while (-not $ready -and (Get-Date) -lt $until) {
      foreach ($l in Read-NewLog) {
        if (-not $seenMain) { if ($l -match '\[Perf\] collection Main:') { $seenMain = $true }; continue }
        if ($l -match 'first render pass') { $tt = Get-LogTime $l; if ($tt -ge $rStart.AddSeconds(-1)) { $ready = $tt; break } }
      }
      if (-not $ready) { Start-Sleep -Milliseconds 100 }
    }
    $menuIdle = Stop-Disk
    $prepLine = $null
    try { $fs = New-Object IO.FileStream($llog, 'Open', 'Read', 'ReadWrite'); [void]$fs.Seek($llogLen, 'Begin'); $prepLine = ((New-Object IO.StreamReader($fs)).ReadToEnd() -split "`r?`n" | Where-Object { $_ -match 'boot prep ' } | Select-Object -Last 1); $fs.Close() } catch { }
    $res.boot = [ordered]@{
      prepSec = if ($prepLine -match 'boot prep ([\d.]+)s') { [double]$Matches[1] } else { [Math]::Round(($rStart - $t0).TotalSeconds, 1) }
      launcherToRetroFESec = [Math]::Round(($rStart - $t0).TotalSeconds, 1)
      prepDiskIdle = $prepIdle
      toMenuSec = if ($ready) { [Math]::Round(($ready - $rStart).TotalSeconds, 2) } else { $null }
      toMenuDiskIdle = $menuIdle
      prepSteps = if ($prepLine -match 'boot prep [\d.]+s: (.*)$') { $Matches[1] } else { '' }
      hyperlistImport = [bool](Select-String -LiteralPath $rlog -Pattern 'HyperList import complete' -Quiet)
    }
    Say ("boot: prep {0} s (disk idle {1}%), RetroFE start -> menu {2} s (disk idle {3}%)" -f $res.boot.prepSec, $prepIdle, $res.boot.toMenuSec, $menuIdle)
    # the boot's after-the-menu work (Start-ArcadeMaster -Deferred) reads and writes the disk: measure after it
    if ($DeferredWaitSec -gt 0) {
      Say "waiting for the boot's after-the-menu work (up to $DeferredWaitSec s)"
      $until = (Get-Date).AddSeconds($DeferredWaitSec); $dl = $null
      $nudge = Get-Date
      while (-not $dl -and (Get-Date) -lt $until) {
        Start-Sleep -Seconds 3
        # attract mode starts after 60 s without input and opens the big lists by itself (then the cold open is gone):
        # a harmless action every 20 s keeps the menu where it is
        if (((Get-Date) - $nudge).TotalSeconds -ge 20) { try { Focus-Rfe; Tap 'PageUp' } catch { }; $nudge = Get-Date }   # a real key (PageUp = hideGameInfo): a link command does not count as input for attract mode
        try { $fs = New-Object IO.FileStream($llog, 'Open', 'Read', 'ReadWrite'); [void]$fs.Seek($llogLen, 'Begin'); $dl = ((New-Object IO.StreamReader($fs)).ReadToEnd() -split "`r?`n" | Where-Object { $_ -match '\] deferred [\d.]+s:' } | Select-Object -Last 1); $fs.Close() } catch { }
      }
      $res.boot.deferred = "$dl" -replace '^\[[^\]]+\]\s*', ''
      Say "after the menu: $(if ($dl) { $res.boot.deferred } else { 'not finished (or this launcher has no deferred step)' })"
    }
    Start-Sleep -Seconds 5
  }
  [void](Read-NewLog)   # skip what came before (the boot's hitches are its splash, not the menus)
  $script:allHitches.Clear()
  Focus-Rfe

  # ---------------- 2. open lists (cold = the first open after the start)
  # "show <list>", sent again every 4 s (RetroFE drops a command while the menu moves) until its '[Perf] open' line
  # comes; a resend after the open has started is harmless (already there = nothing happens)
  function Open-List([string]$name, [int]$sec) {
    $pat = "\[Perf\] open " + [regex]::Escape($name) + ': [\d.]+ ms'
    $until = (Get-Date).AddSeconds($sec); $next = Get-Date
    while ((Get-Date) -lt $until) {
      if ((Get-Date) -ge $next) { Send-Link "show`t$name"; $next = (Get-Date).AddSeconds(4) }
      foreach ($l in Read-NewLog) { if ($l -match $pat) { return $l } }
      Start-Sleep -Milliseconds 100
    }
    return $null
  }
  $res.lists = @()
  foreach ($ls in $List) {
    # a list opened before the test (the cabinet's start page, attract mode, the link) took the cold open: report that one
    $early = @($script:openLog | Where-Object { $_.list -eq $ls }) | Select-Object -First 1
    if ($early -and -not $NoBoot) {
      $res.lists += [ordered]@{ list = $ls; open = 0; kind = 'cold (before the test)'; ms = $early.ms; parts = $(if ($early.line -match ' ms = (.*)$') { $Matches[1] } else { '' }); diskIdle = $null; at = $early.at.ToString('HH:mm:ss') }
      Say ("open {0} cold, before the test at {1:HH:mm:ss}: {2} ms" -f $ls, $early.at, $early.ms)
    }
    for ($i = 1; $i -le $Opens; $i++) {
      Focus-Rfe
      if (-not (Open-List $AwayList 20)) { Say "  (no open line for '$AwayList' - already there, or it did not open)" }
      Start-Sleep -Seconds 2; [void](Read-NewLog)
      $cold = -not $NoBoot -and -not @($script:openLog | Where-Object { $_.list -eq $ls })
      Start-Disk
      $l = Open-List $ls 60
      $idle = Stop-Disk
      $ms = if ($l -and $l -match ': ([\d.]+) ms') { [double]$Matches[1] } else { $null }
      $res.lists += [ordered]@{ list = $ls; open = $i; kind = $(if ($cold) { 'cold' } else { 'warm' }); ms = $ms; parts = $(if ($l -match ' ms = (.*)$') { $Matches[1] } else { 'no [Perf] open line (perfLog off, or the list did not open)' }); diskIdle = $idle }
      Say ("open {0} #{1} ({2}): {3} ms (disk idle {4}%)" -f $ls, $i, $(if ($cold) { 'cold' } else { 'warm' }), $ms, $idle)
      Start-Sleep -Seconds 3
    }
  }

  # ---------------- 3. in the first list: scroll, letter jump, filter, favourites
  Focus-Rfe; Send-Link "show`t$($List[0])"; Start-Sleep -Seconds 4
  [void](Read-NewLog); Start-Disk
  [AmPerfInput]::Key($VK.Down, $false); Start-Sleep -Seconds 6; [AmPerfInput]::Key($VK.Down, $true)   # held
  Start-Sleep -Milliseconds 1200
  for ($i = 0; $i -lt 60; $i++) { Tap 'Down' 30; Start-Sleep -Milliseconds 50 }                      # fast taps, 12 a second
  for ($i = 0; $i -lt 30; $i++) { Tap 'Up' 30; Start-Sleep -Milliseconds 50 }
  Start-Sleep -Milliseconds 1500
  $res.scroll = Get-Frames (Read-NewLog); $res.scroll.diskIdle = Stop-Disk
  Say ("scroll: p99 {0} ms, max {1} ms, windows with a frame over 25 ms: {2} (disk idle {3}%)" -f $res.scroll.p99, $res.scroll.max, $res.scroll.over25, $res.scroll.diskIdle)
  foreach ($act in @(@{ name = 'letterJump'; keys = @('letterDown', 'letterDown', 'letterDown', 'letterDown', 'letterDown', 'letterDown', 'letterUp', 'letterUp', 'letterUp', 'letterUp') }, @{ name = 'filter'; keys = @('nextPlaylist', 'nextPlaylist', 'nextPlaylist', 'prevPlaylist', 'prevPlaylist', 'prevPlaylist') }, @{ name = 'favourites'; keys = @('favPlaylist', 'favPlaylist', 'favPlaylist', 'favPlaylist') }, @{ name = 'listSwitch'; keys = @('nextCyclePlaylist', 'nextCyclePlaylist', 'nextCyclePlaylist', 'prevCyclePlaylist', 'prevCyclePlaylist', 'prevCyclePlaylist') })) {
    Focus-Rfe; Start-Sleep -Seconds 2; [void](Read-NewLog); $script:kept.Clear(); Start-Disk
    foreach ($k in $act.keys) { Invoke-Action $k; Start-Sleep -Milliseconds 1500 }
    Start-Sleep -Milliseconds 1200
    $f = Get-Frames (Read-Kept); $f.diskIdle = Stop-Disk; $f.presses = $act.keys.Count; $f.via = $(if ($script:pressOk) { 'link press' } else { 'keys' }); $res[$act.name] = $f
    Say ("{0}: slowest frame {1} ms over {2} presses, p99 {3} ms (disk idle {4}%)" -f $act.name, $f.max, $f.presses, $f.p99, $f.diskIdle)
  }

  # ---------------- 4. search: AmPanel's own search code on this cabinet's index
  $idx = Join-Path $ManifestDir 'search-index.json'
  $srcFile = Join-Path (Split-Path $PSScriptRoot) 'src\panel\Search.cs'
  if ((Test-Path -LiteralPath $idx) -and (Test-Path -LiteralPath $srcFile)) {
    $cs = [IO.File]::ReadAllText($srcFile)
    $a = $cs.IndexOf("`nclass SearchIndex"); $b = $cs.IndexOf("`nclass ", $a + 10)
    $code = "using System; using System.Collections.Generic; using System.IO; using System.Text;`n" + $cs.Substring($a, $b - $a).Replace('class SearchIndex', 'public class AmPerfSearchIndex').Replace('public SearchIndex(', 'public AmPerfSearchIndex(')
    Add-Type -TypeDefinition $code -ReferencedAssemblies System.Web.Extensions
    Start-Disk; $sw = [Diagnostics.Stopwatch]::StartNew()
    $si = New-Object AmPerfSearchIndex $idx; $si.LoadOpenable($Root); $loadMs = $sw.Elapsed.TotalMilliseconds
    $times = New-Object Collections.Generic.List[double]
    foreach ($w in $SearchWords) { for ($n = 1; $n -le $w.Length; $n++) { $q = $w.Substring(0, $n); $sw.Restart(); [void]$si.Find($q, $List[0], 8); $times.Add($sw.Elapsed.TotalMilliseconds) } }
    $s = @($times | Sort-Object)
    $res.search = [ordered]@{ games = $si.Games.Count; keystrokes = $s.Count; medianMs = [Math]::Round($s[[int]($s.Count / 2)], 1); maxMs = [Math]::Round($s[-1], 1); indexLoadMs = [Math]::Round($loadMs); diskIdle = (Stop-Disk) }
    Say ("search: {0} keystrokes over {1} games - median {2} ms, slowest {3} ms per keystroke" -f $s.Count, $si.Games.Count, $res.search.medianMs, $res.search.maxMs)
  } else { Say 'search: no search-index.json or src\panel\Search.cs - skipped' }

  # ---------------- 5. back from a game
  if (-not $NoGame) {
    Focus-Rfe; Send-Link "show`t$GameList"; [void](Wait-Log ("\[Perf\] open " + [regex]::Escape($GameList)) 30); Start-Sleep -Seconds 2
    # RetroFE takes a goto only while the menu stands still: sent a few times, as the search does
    for ($i = 0; $i -lt 4; $i++) { Send-Link "goto`t$Game"; Start-Sleep -Milliseconds 400 }
    Start-Sleep -Seconds 2
    $before = @(Get-Process | Select-Object -ExpandProperty Id)
    Focus-Rfe; [void](Read-NewLog); Invoke-Action 'select'
    $emu = $null; $until = (Get-Date).AddSeconds(40)
    while (-not $emu -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 250; $emu = Get-Process | Where-Object { $_.Id -notin $before -and $_.ProcessName -match '^mame' } | Select-Object -First 1 }
    if (-not $emu) { Say "back from game: $Game did not start (no mame process in 40 s) - skipped"; $res.backFromGame = [ordered]@{ error = 'game did not start' } }
    else {
      [void]$emu.Handle
      Start-Sleep -Seconds $GameSec
      try { $emu.Refresh(); [void][AmPerfInput]::Focus($emu.MainWindowHandle) } catch { }
      [void](Read-NewLog); Start-Disk
      Tap 'Esc' 120   # MAME ends itself on Esc (AmPanel exit-rules: close self)
      $until = (Get-Date).AddSeconds(10); while (-not $emu.HasExited -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 20 }
      if (-not $emu.HasExited) { Say 'MAME did not end on Esc - closing its window'; [void]$emu.CloseMainWindow(); $until = (Get-Date).AddSeconds(10); while (-not $emu.HasExited -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 20 }; if (-not $emu.HasExited) { Stop-Process -Id $emu.Id -Force; [void]$emu.WaitForExit(5000) } }
      $gone = Get-Date   # seen within 20 ms of the emulator ending (its ExitTime is not always readable)
      $l = Wait-Log 'Execution completed' 30
      $back = if ($l) { Get-LogTime $l } else { $null }
      Start-Sleep -Seconds 3
      $after = Get-Frames (Read-NewLog)
      $res.backFromGame = [ordered]@{ game = $Game; list = $GameList; emulatorGoneToMenuMs = $(if ($back) { [Math]::Round(($back - $gone).TotalMilliseconds) } else { $null }); firstSecondsMaxFrameMs = $after.max; diskIdle = (Stop-Disk) }
      Say ("back from game: emulator gone -> menu {0} ms (disk idle {1}%)" -f $res.backFromGame.emulatorGoneToMenuMs, $res.backFromGame.diskIdle)
    }
  }
} finally {
  # settings back (perfLog, log) - they take effect at the next start
  try { $now = [IO.File]::ReadAllText($sc); $pl = [regex]::Match($orig, '(?m)^\s*perfLog\s*=\s*(.*?)\s*$'); $n2 = if ($pl.Success) { Set-Conf $now 'perfLog' $pl.Groups[1].Value } else { [regex]::Replace($now, '(?m)^\s*perfLog\s*=.*\r?\n?', '') }; if ($logLine -notmatch 'INFO') { $n2 = if ($logLine) { Set-Conf $n2 'log' $logLine } else { [regex]::Replace($n2, '(?m)^\s*log\s*=.*\r?\n?', '') } }; [IO.File]::WriteAllText($sc, $n2, (New-Object Text.UTF8Encoding $false)) } catch { Write-Warning "settings.conf not put back: $($_.Exception.Message)" }
  if (-not $NoBoot -and -not $wasRunning -and -not $LeaveRunning) { Say 'closing the frontend (it was not running before)'; Stop-Frontend }
  Remove-Item -LiteralPath $linkFlag -Force -ErrorAction SilentlyContinue
}

# ---------------- report
$res.hitches = @($script:allHitches); $res.finished = (Get-Date).ToString('s')
$json = Join-Path $Out "perf-$stamp.json"; [IO.File]::WriteAllText($json, ($res | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding $false))
$md = New-Object Collections.Generic.List[string]
$md.Add("# Performance, $env:COMPUTERNAME, $(Get-Date -Format 'yyyy-MM-dd HH:mm')"); $md.Add('')
$md.Add('| Measure | Target | Measured | Disk idle |'); $md.Add('|---|---|---|---|')
if ($res.boot) { $md.Add("| Boot prep (before RetroFE) | - | $($res.boot.prepSec) s | $($res.boot.prepDiskIdle)% |"); $md.Add("| Boot to menu ready | < 3 s | $($res.boot.toMenuSec) s$(if ($res.boot.hyperlistImport) { ' (hyperlists re-imported)' }) | $($res.boot.toMenuDiskIdle)% |") }
foreach ($o in $res.lists) { $md.Add("| Open $($o.list) ($($o.kind)$(if ($o.at) { ', ' + $o.at })) | < 50 ms | $(if ($null -ne $o.ms) { "$($o.ms) ms" } else { 'no open line' }) | $(if ($null -ne $o.diskIdle) { "$($o.diskIdle)%" } else { '-' }) |") }
if ($res.scroll) { $md.Add("| Scroll (held + fast taps) | 60 fps, no frame > 25 ms | p99 $($res.scroll.p99) ms, max $($res.scroll.max) ms, $($res.scroll.over25) window(s) > 25 ms | $($res.scroll.diskIdle)% |") }
foreach ($k in 'letterJump', 'filter', 'favourites', 'listSwitch') { if ($res[$k]) { $md.Add("| $k | < 50 ms | slowest frame $($res[$k].max) ms ($($res[$k].presses) presses) | $($res[$k].diskIdle)% |") } }
if ($res.search) { $md.Add("| Search per keystroke | < 100 ms | median $($res.search.medianMs) ms, max $($res.search.maxMs) ms ($($res.search.games) games) | $($res.search.diskIdle)% |") }
if ($res.backFromGame -and $res.backFromGame.emulatorGoneToMenuMs) { $md.Add("| Back from a game | < 1 s | $($res.backFromGame.emulatorGoneToMenuMs) ms ($Game) | $($res.backFromGame.diskIdle)% |") }
$md.Add(''); $md.Add("Hitches (frames over 33 ms) during the run: $($script:allHitches.Count)")
foreach ($h in $script:allHitches) { $md.Add("- $h") }
$mdf = Join-Path $Out "perf-$stamp.md"; [IO.File]::WriteAllLines($mdf, $md)
$md | ForEach-Object { Write-Host $_ }
Write-Host "results: $json"
