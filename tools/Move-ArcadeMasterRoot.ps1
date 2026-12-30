<#
.SYNOPSIS
  Finishes moving a cabinet's ArcadeMaster folder to another drive, once its files have been copied there
  (2P stand-up 2026-12-26: its frontend SSD was failing, James: "plan the move to H:").

  The copy itself is robocopy <old> <new> /E /XJ /SL (folder links are left out, this tool makes them again). Then:
    1. links     every folder link under the old folder is made again at the same place under the new one. A link that
                 pointed inside the old folder now points at the same place inside the new one; any other keeps its target.
    2. paths     every settings file under the new folder (conf, cfg, ini, xml, json, bat, cmd, txt, opt, md, lnk text)
                 that names the old folder is changed to name the new one. Only the drive letter in front of the folder
                 name changes, so forward slashes, doubled JSON backslashes and the file's encoding stay as they were.
                 Settings files behind the links (emulators on other drives) are changed too - except on drives that are
                 protected (the old frontends, tools\lib\AmProtect), which are only reported.
    3. tasks     scheduled tasks whose command names the old folder.
    4. startup   only with -Switch: the Windows startup shortcut. This is the moment the cabinet starts from the new
                 drive; -Switch with -From / -To swapped (and -StartupOnly) moves it back. The old folder is never
                 written to and never deleted.
    5. hidhide   with -Switch: the new folder's AmPads.exe and AmPanel.exe are allowed to see the pads HidHide hides.
    6. running   programs still running from the old folder (started at boot) are listed, to be restarted.
  Dry run unless -Apply. Writes <new>\_move\move-report.txt.
.EXAMPLE
  tools\Move-ArcadeMasterRoot.ps1 -From <old drive>:\ArcadeMaster -To <new drive>:\ArcadeMaster
  tools\Move-ArcadeMasterRoot.ps1 -From <old drive>:\ArcadeMaster -To <new drive>:\ArcadeMaster -Apply
  tools\Move-ArcadeMasterRoot.ps1 -From <old drive>:\ArcadeMaster -To <new drive>:\ArcadeMaster -Apply -Switch
  tools\Move-ArcadeMasterRoot.ps1 -From <new drive>:\ArcadeMaster -To <old drive>:\ArcadeMaster -Apply -Switch -StartupOnly   (back)
#>
param(
  [Parameter(Mandatory)][string]$From,
  [Parameter(Mandatory)][string]$To,
  [switch]$Apply,
  [switch]$Switch,
  [switch]$StartupOnly
)
$ErrorActionPreference = 'Stop'
$From = [IO.Path]::GetFullPath($From).TrimEnd('\'); $To = [IO.Path]::GetFullPath($To).TrimEnd('\')
$fromDrive = $From.Substring(0, 1).ToUpper(); $toDrive = $To.Substring(0, 1).ToUpper()
$tail = $From.Substring(2)
if ($To.Substring(2) -ne $tail) { throw "the folder must keep its name and place on the new drive ($tail): only the drive letter changes" }
if ($fromDrive -eq $toDrive) { throw 'From and To are on the same drive' }
if (-not (Test-Path -LiteralPath $To)) { throw "$To does not exist - copy the files first (robocopy $From $To /E /XJ /SL)" }
# the places no tool writes to (tools\lib\am_guard.py: the old live frontends), asked once. Without that answer the tool
# does not run: it would not know which settings files it must leave alone
. (Join-Path $PSScriptRoot 'lib\AmPython.ps1'); $py = Find-AmPython
if (-not $py) { throw 'Python is needed to read the protected places (tools\lib\am_guard.py)' }
$o = & $py -c "import sys; sys.path.insert(0, r'$PSScriptRoot\lib'); from am_guard import protected_roots; print('|'.join(protected_roots(r'$To\manifest')))" 2>$null
if ($LASTEXITCODE -ne 0) { throw 'could not read the protected places (tools\lib\am_guard.py)' }
$protRoots = @("$o".Trim() -split '\|' | Where-Object { $_ })
function Test-Protected([string]$p) {   # $p is a real path: the walk below never goes through a link
  foreach ($r in $protRoots) { if ($p.StartsWith($r.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) { return $true } }
  return $false
}

$report = New-Object System.Collections.Generic.List[string]
function Say([string]$s) { Write-Host $s; $report.Add($s) }
$mode = if ($Apply) { 'APPLY' } else { 'DRY RUN' }
Say "$mode  $From -> $To  ($(Get-Date -Format 'yyyy-MM-dd HH:mm'))"

# "D:\ArcadeMaster", "D:/ArcadeMaster", "D:\\ArcadeMaster" (JSON) -> the same with the new letter; the folder name must
# end there (D:\ArcadeMaster2 is not ours)
$name = ([regex]::Escape(($tail.TrimStart('\') -replace '\\', '/'))) -replace '/', '[\\/]+'
$rx = New-Object regex ("(?i)(?<![A-Za-z])$fromDrive" + ':(?=[\\/]+' + $name + '(?![A-Za-z0-9_\-]))')
function Get-Unpref([string]$t) { if (-not $t) { return $t }; $t -replace '^\\\\\?\\', '' -replace '^\\\?\?\\', '' }
function Move-Text([string]$s) { $rx.Replace($s, "${toDrive}:") }

$rp = [IO.FileAttributes]::ReparsePoint
function Test-Link([string]$p) { try { ([IO.File]::GetAttributes($p) -band $rp) -ne 0 } catch { $false } }

if (-not $StartupOnly) {
  # ---- 1. links
  $links = New-Object System.Collections.Generic.List[object]
  $stack = New-Object System.Collections.Generic.Stack[string]; $stack.Push($From); $unread = 0
  while ($stack.Count) {
    $d = $stack.Pop()
    try { $subs = [IO.Directory]::GetDirectories($d) } catch { $unread++; continue }
    foreach ($s in $subs) { if (Test-Link $s) { $links.Add($s) } else { $stack.Push($s) } }
  }
  $made = 0; $there = 0; $outside = New-Object System.Collections.Generic.HashSet[string]
  foreach ($l in $links) {
    $t = Get-Unpref (@((Get-Item -LiteralPath $l -Force).Target)[0])
    $new = $To + $l.Substring($From.Length)
    $nt = if ($t -and $t.StartsWith($From + '\', [StringComparison]::OrdinalIgnoreCase)) { $To + $t.Substring($From.Length) } else { $t }
    if ($nt -and -not $nt.StartsWith($To, [StringComparison]::OrdinalIgnoreCase)) { [void]$outside.Add($nt) }
    if (Test-Path -LiteralPath $new) {
      if (Test-Link $new) { $there++ } else { Say "  link not made, a real folder is there: $new" }
      continue
    }
    if (-not $nt) { Say "  link with no target left out: $l"; continue }
    if ($Apply) {
      New-Item -ItemType Directory -Force (Split-Path $new) | Out-Null
      New-Item -ItemType Junction -Path $new -Target $nt | Out-Null
    }
    $made++
  }
  Say ("links: {0} under the old folder, {1} {2}, {3} already there{4}" -f $links.Count, $made, $(if ($Apply) { 'made' } else { 'to make' }), $there, $(if ($unread) { ", $unread folders unreadable" } else { '' }))

  # ---- 2. paths in settings files: the new folder, then the folders the links lead to on other drives
  $ext = '.conf', '.cfg', '.ini', '.xml', '.json', '.bat', '.cmd', '.txt', '.opt', '.md', '.ps1', '.yml'
  $changed = 0; $skippedProt = 0; $files = 0
  function Edit-Tree([string]$root, [int]$depth) {
    $st = New-Object System.Collections.Generic.Stack[object]; $st.Push(@($root, 0))
    while ($st.Count) {
      $e = $st.Pop(); $d = $e[0]; $lv = $e[1]
      try { $fs = [IO.Directory]::GetFiles($d) } catch { continue }
      foreach ($f in $fs) {
        if ($ext -notcontains [IO.Path]::GetExtension($f).ToLower()) { continue }
        if ($f.StartsWith("$To\_move\", [StringComparison]::OrdinalIgnoreCase)) { continue }   # this tool's own logs
        $script:files++
        try { if ((New-Object IO.FileInfo $f).Length -gt 50MB) { continue }; $b = [IO.File]::ReadAllBytes($f) } catch { continue }
        $u16 = $b.Length -ge 2 -and $b[0] -eq 0xFF -and $b[1] -eq 0xFE
        $enc = if ($u16) { [Text.Encoding]::Unicode } else { [Text.Encoding]::GetEncoding(28591) }   # Latin-1: every byte kept as it is
        $s = $enc.GetString($b); if (-not $rx.IsMatch($s)) { continue }
        if (Test-Protected $f) { $script:skippedProt++; Say "  protected, not changed: $f"; continue }
        if ($Apply) { [IO.File]::WriteAllBytes($f, $enc.GetBytes((Move-Text $s))) }
        $script:changed++
        if ($script:changed -le 40) { Say "  $(if ($Apply) { 'changed' } else { 'would change' }): $f" }
      }
      if ($depth -ge 0 -and $lv -ge $depth) { continue }
      try { foreach ($s in [IO.Directory]::GetDirectories($d)) { if (-not (Test-Link $s)) { $st.Push(@($s, $lv + 1)) } } } catch { }
    }
  }
  Edit-Tree $To -1
  foreach ($o in $outside) { if (Test-Path -LiteralPath $o) { Edit-Tree $o 3 } }
  Say ("paths: {0} settings files read, {1} {2}{3}" -f $files, $changed, $(if ($Apply) { 'changed' } else { 'to change' }), $(if ($skippedProt) { ", $skippedProt protected left alone" } else { '' }))
}

# ---- 3. scheduled tasks
foreach ($t in @(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { @($_.Actions | ForEach-Object { "$($_.Execute) $($_.Arguments) $($_.WorkingDirectory)" }) -match [regex]::Escape($From) })) {
  if ($Apply) {
    try {
      $acts = @($t.Actions | ForEach-Object { $a = New-ScheduledTaskAction -Execute (Move-Text $_.Execute) -Argument (Move-Text "$($_.Arguments)"); if ($_.WorkingDirectory) { $a.WorkingDirectory = Move-Text $_.WorkingDirectory }; $a })
      Set-ScheduledTask -TaskName $t.TaskName -TaskPath $t.TaskPath -Action $acts | Out-Null; Say "task: $($t.TaskName) now runs from $To"
    } catch { Say "task: $($t.TaskName) not changed ($($_.Exception.Message)) - an admin may have to change it" }
  } else { Say "task: $($t.TaskName) would run from $To" }
}

# ---- 4. the startup shortcut: the switch itself
$ws = New-Object -ComObject WScript.Shell
foreach ($dir in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('Desktop'))) {
  foreach ($lnk in @(Get-ChildItem -LiteralPath $dir -Filter *.lnk -ErrorAction SilentlyContinue)) {
    $sc = $ws.CreateShortcut($lnk.FullName)
    if (-not $rx.IsMatch("$($sc.TargetPath)|$($sc.Arguments)|$($sc.WorkingDirectory)")) { continue }
    if ($Apply -and $Switch) {
      $sc.TargetPath = Move-Text $sc.TargetPath; $sc.Arguments = Move-Text $sc.Arguments; $sc.WorkingDirectory = Move-Text $sc.WorkingDirectory; $sc.Save()
      Say "startup: $($lnk.Name) now starts $($sc.TargetPath)"
    } else { Say "startup: $($lnk.Name) -> $($sc.TargetPath) (changes with -Apply -Switch)" }
  }
}

# ---- 5. HidHide: the copies of AmPads / AmPanel in the new folder must see the hidden pads too
# (2P 2026-12-30: the list named only the old folder's copies, so AmPads started from the new drive saw no pads).
# The old entries stay: the move back needs them.
$cli = Join-Path $env:ProgramFiles 'Nefarius Software Solutions\HidHide\x64\HidHideCLI.exe'
if (Test-Path -LiteralPath $cli) {
  $reg = (& $cli --app-list 2>&1 | Out-String)
  foreach ($n in 'AmPads.exe', 'AmPanel.exe') {
    $a = Join-Path $To $n
    if (-not (Test-Path -LiteralPath $a) -or $reg.IndexOf("`"$a`"", [StringComparison]::OrdinalIgnoreCase) -ge 0) { continue }
    if ($Apply -and $Switch) { & $cli --app-reg "$a" | Out-Null; Say "hidhide: $a may see hidden pads" }
    else { Say "hidhide: $a would be allowed to see hidden pads (with -Apply -Switch)" }
  }
}

# ---- 6. helpers still running from the old folder (started at boot): they keep using it until they are restarted
$self = '(?i)Move-ArcadeMasterRoot'   # this tool's own command line names the old folder too
$old = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $rx.IsMatch($_.CommandLine) -and $_.CommandLine -notmatch $self })
foreach ($p in $old) { Say "running: $($p.Name) (pid $($p.ProcessId)) still uses the old folder - restart it (AmPanel starts AmPads again by itself)" }

if (-not $StartupOnly) {
  New-Item -ItemType Directory -Force (Join-Path $To '_move') | Out-Null
  $report | Set-Content -LiteralPath (Join-Path $To '_move\move-report.txt') -Encoding UTF8
}
