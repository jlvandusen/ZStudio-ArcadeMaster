<#
.SYNOPSIS
  Gives every standalone emulator the BIOS / firmware it needs from the ONE central BIOS folder (<root>\bios, the same
  folder RetroArch uses) - so a first install (Invoke-FirstRun) or a new emulator (Update-Emulators -Update <id>) works
  without copying files by hand (James 2026-11-29: "How do we automate and centralize this like a first time install?").
    Flycast  <emu>\flycast\data      dc_boot.bin, dc_flash.bin, naomi*.zip, awbios.zip ... from bios\dc
    PCSX2    <emu>\pcsx2\bios        every PS2 BIOS (scph*.bin and its .MEC / .nvm) from bios
    DuckStation <emu>\duckstation\bios  every PS1 BIOS (scph*.bin of 512 KB, psxonpsp660.bin) from bios
    Mesen 2  <emu>\mesen2\Firmware   syscard3.pce (PC Engine CD), gexpress.pce as gecard.pce, gba_bios.bin,
                                     colecovision.rom as bios.col, disksys.rom (Famicom Disk System)
    xemu     <emu>\xemu\xemu.toml    bootrom / flashrom / eeprom / hdd paths (and screenshot_dir) in <root>: a path that is
                                     missing or points outside <root> (a RetroBat folder) is rewritten to the file in
                                     <root>\bios or <root>\saves\xbox, so a fresh cabinet needs nothing from RetroBat
    RPCS3    <emu>\rpcs3\dev_flash   the PS3 firmware (bios\PS3UPDAT.PUP), installed by RPCS3 itself (--installfw)
    and every file catalog\staging.json gives a "place" (docs/25-games-and-bios.md), into each emulator folder under
    <root>\emulators that has the named exe:
    yuzu / Eden / Citron  user\keys\prod.keys + title.keys, user\nand\system\Contents\registered (the firmware)
                          from bios\switch\ (Ryujinx: portable\system, when it runs portable)
    Cemu     portable\keys.txt (or beside Cemu.exe) from bios\wiiu\keys.txt
    Azahar / Citra  user\sysdata\aes_keys.txt from bios\3ds\aes_keys.txt
  RetroArch needs nothing placed: its system_directory is <root>\bios (New-DirectLaunchers), which covers the Saturn,
  melonDS (DS), Neo Geo CD, MSX, Sega CD, 3DO ... cores.
  A file is hard-linked when the emulator is on the same drive (no extra space), else copied. Nothing already there is
  replaced. Dry run by default; -Apply does it. -NoFirmware skips the RPCS3 firmware install (it opens RPCS3's window).
  Fill <root>\bios first with tools\New-GameStaging.ps1 -BiosFrom <kit>; check it with tools\Test-Bios.ps1.
.EXAMPLE
  tools\Set-EmulatorBios.ps1 -Root R:\ArcadeMaster -Apply
#>
param(
  [Parameter(Mandatory)][string]$Root,          # <ArcadeMaster>: has bios\, emulators\, saves\
  [switch]$Apply,
  [switch]$NoFirmware
)
$ErrorActionPreference = 'Stop'
$bios = Join-Path $Root 'bios'; $emu = Join-Path $Root 'emulators'; $saves = Join-Path $Root 'saves'
if (-not (Test-Path -LiteralPath $bios)) { Write-Host "no BIOS folder at $bios - nothing to do"; return }
$done = 0; $missing = @()

function Give([string]$src, [string]$dstDir, [string]$name) {
  if (-not $name) { $name = Split-Path $src -Leaf }
  $dst = Join-Path $dstDir $name
  if (Test-Path -LiteralPath $dst) { return }
  if (-not $Apply) { Write-Host "  would add $dst"; $script:done++; return }
  New-Item -ItemType Directory -Force $dstDir | Out-Null
  $same = ([IO.Path]::GetPathRoot((Resolve-Path -LiteralPath $src).Path)) -eq ([IO.Path]::GetPathRoot((Resolve-Path -LiteralPath $dstDir).Path))
  $how = 'copied'
  if ($same) { try { New-Item -ItemType HardLink -Path $dst -Target (Resolve-Path -LiteralPath $src).Path -ErrorAction Stop | Out-Null; $how = 'linked' } catch { Copy-Item -LiteralPath $src $dst } }
  else { Copy-Item -LiteralPath $src $dst }
  Write-Host "  $how $dst"; $script:done++
}

# a path inside <root> (by its name: <root>\bios may itself be a link to another drive, which is fine)
function Test-InRoot([string]$p) {
  $r = $Root.TrimEnd('\') + '\'
  $p.StartsWith($r, [StringComparison]::OrdinalIgnoreCase)
}

# ---- Flycast: Dreamcast / NAOMI / NAOMI 2 / Atomiswave BIOS in its data folder (portable Flycast reads data\ beside the exe)
if (Test-Path -LiteralPath (Join-Path $emu 'flycast\flycast.exe')) {
  Write-Host 'Flycast'
  $dc = Join-Path $bios 'dc'; if (-not (Test-Path -LiteralPath $dc)) { $dc = $bios }
  $files = @(Get-ChildItem -LiteralPath $dc -File | Where-Object { $_.Name -match '^(dc_boot|dc_flash|naomi.*|naomi2.*|awbios|airlbios|f355.*|hod2bios)\.(bin|zip)$' })
  if (-not $files) { $missing += 'Flycast: no dc_boot.bin / naomi.zip / awbios.zip in bios\dc' }
  foreach ($f in $files) { Give $f.FullName (Join-Path $emu 'flycast\data') }
}

# ---- PCSX2: the PS2 BIOS in its own bios folder (portable PCSX2 looks there first)
if (Test-Path -LiteralPath (Join-Path $emu 'pcsx2\pcsx2-qt.exe')) {
  Write-Host 'PCSX2'
  # a PS2 BIOS is 4 MB (the 512 KB scph*.bin beside it are PS1 BIOS); its .MEC / .NVM go with it
  # in bios\ or bios\pcsx2\bios (where the libretro list keeps them, named ps2-0230a-20080220.bin ...)
  $ps2dirs = @($bios, (Join-Path $bios 'pcsx2\bios')) | Where-Object { Test-Path -LiteralPath $_ }
  $ps2 = @(Get-ChildItem -LiteralPath $ps2dirs -File | Where-Object { $_.Name -match '^(scph[0-9a-z]+|ps2-.+)\.bin$' -and $_.Length -ge 4MB })
  $names = @($ps2 | ForEach-Object { $_.BaseName.ToLower() })
  $files = @($ps2) + @(Get-ChildItem -LiteralPath $ps2dirs -File | Where-Object { $_.Extension -match '^\.(mec|nvm)$' -and $names -contains $_.BaseName.ToLower() })
  if (-not $ps2) { $missing += 'PCSX2: no PS2 BIOS (scph*.bin, 4 MB) in bios' }
  foreach ($f in $files) { Give $f.FullName (Join-Path $emu 'pcsx2\bios') }
}

# ---- DuckStation: the PS1 BIOS in its portable bios folder (portable.txt beside the exe: <emu>\duckstation\bios)
if (Test-Path -LiteralPath (Join-Path $emu 'duckstation\duckstation-qt-x64-ReleaseLTCG.exe')) {
  Write-Host 'DuckStation'
  # a PS1 BIOS is 512 KB (the 4 MB scph*.bin are PS2 BIOS, PCSX2's)
  $ps1 = @(Get-ChildItem -LiteralPath $bios -File | Where-Object { $_.Name -match '^(scph[0-9a-z]+|psxonpsp660)\.bin$' -and $_.Length -eq 512KB })
  if (-not $ps1) { $missing += 'DuckStation: no PS1 BIOS (scph*.bin, 512 KB) in bios' }
  foreach ($f in $ps1) { Give $f.FullName (Join-Path $emu 'duckstation\bios') }
}

# ---- Mesen 2: its Firmware folder (portable: settings.json beside Mesen.exe, written by Set-EmulatorPanelKeys.py),
# under the names Mesen 2.1.1 looks for (UI/Interop/FirmwareTypeExtensions.cs)
if (Test-Path -LiteralPath (Join-Path $emu 'mesen2\Mesen.exe')) {
  Write-Host 'Mesen 2'
  $fw = Join-Path $emu 'mesen2\Firmware'
  $want = [ordered]@{ 'syscard3.pce' = 'syscard3.pce'; 'gexpress.pce' = 'gecard.pce'; 'gba_bios.bin' = 'gba_bios.bin'
                      'colecovision.rom' = 'bios.col'; 'disksys.rom' = 'disksys.rom' }
  foreach ($k in $want.Keys) {
    $f = Join-Path $bios $k
    if (Test-Path -LiteralPath $f) { Give $f $fw $want[$k] } elseif ($k -eq 'syscard3.pce') { $missing += 'Mesen 2: no syscard3.pce in bios (PC Engine CD)' }
  }
}

# ---- xemu: its paths in xemu.toml, only where the file it names is not there
$toml = Join-Path $emu 'xemu\xemu.toml'
if (Test-Path -LiteralPath (Join-Path $emu 'xemu\xemu.exe')) {
  Write-Host 'xemu'
  $want = [ordered]@{
    bootrom_path  = @(Get-ChildItem -LiteralPath $bios -File | Where-Object { $_.Name -match '^mcpx.*\.bin$' } | Select-Object -First 1)
    flashrom_path = @(Get-ChildItem -LiteralPath $bios -File | Where-Object { $_.Name -match '^(Complex_4627|complex|cromwell|evox|xbox).*\.bin$' } | Sort-Object { $_.Name -notmatch 'Complex_4627' } | Select-Object -First 1)
    hdd_path      = @(Get-ChildItem -LiteralPath (Join-Path $saves 'xbox'), $bios -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '\.qcow2$' } | Select-Object -First 1)
    eeprom_path   = @(Get-ChildItem -LiteralPath (Join-Path $saves 'xbox') -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq 'eeprom.bin' } | Select-Object -First 1)
  }
  $t = if (Test-Path -LiteralPath $toml) { Get-Content -LiteralPath $toml -Raw } else { "[sys.files]`n" }
  $changed = $false
  # screenshots: into <root> too when the toml names a folder outside it
  $sm = [regex]::Match($t, "(?m)^screenshot_dir\s*=\s*'([^']*)'")
  if ($sm.Success -and $sm.Groups[1].Value -and -not (Test-InRoot $sm.Groups[1].Value)) {
    $sd = Join-Path $Root 'screenshots\xemu'
    $t = $t.Substring(0, $sm.Index) + "screenshot_dir = '$sd'" + $t.Substring($sm.Index + $sm.Length)
    Write-Host "  screenshot_dir = '$sd'"; $changed = $true; $done++
    if ($Apply) { New-Item -ItemType Directory -Force $sd | Out-Null }
  }
  foreach ($k in $want.Keys) {
    $f = $want[$k] | Select-Object -First 1
    if (-not $f) { if ($k -ne 'eeprom_path') { $missing += "xemu: no file for $k" }; continue }
    $m = [regex]::Match($t, "(?m)^$k\s*=\s*'([^']*)'")
    # kept: a path that is there and inside <root>. Rewritten: missing, or outside <root> (R:\CP78\RetroBat\bios ...):
    # a fresh cabinet must not depend on another frontend's folders
    $cur = if ($m.Success) { $m.Groups[1].Value } else { '' }
    if ($cur -and (Test-Path -LiteralPath $cur) -and (Test-InRoot $cur)) { continue }
    if ($cur -eq $f.FullName) { continue }
    $line = "$k = '$($f.FullName)'"
    if ($m.Success) { $t = $t.Substring(0, $m.Index) + $line + $t.Substring($m.Index + $m.Length) }
    elseif ($t -match '(?m)^\[sys\.files\]\s*$') { $t = $t -replace '(?m)^\[sys\.files\]\s*$', "[sys.files]`n$line" }
    else { $t += "`n[sys.files]`n$line`n" }
    Write-Host "  $line"; $changed = $true; $done++
  }
  if ($changed -and $Apply) {
    if ((Test-Path -LiteralPath $toml) -and -not (Test-Path -LiteralPath "$toml.am-bak")) { Copy-Item -LiteralPath $toml "$toml.am-bak" }
    [IO.File]::WriteAllText($toml, $t, (New-Object Text.UTF8Encoding($false)))
  }
}

# ---- RPCS3: the PS3 firmware, installed by RPCS3 itself (it unpacks PS3UPDAT.PUP into dev_flash)
$rp = Join-Path $emu 'rpcs3\rpcs3.exe'
if (Test-Path -LiteralPath $rp) {
  Write-Host 'RPCS3'
  $pup = Join-Path $bios 'PS3UPDAT.PUP'
  if (Test-Path -LiteralPath (Join-Path $emu 'rpcs3\dev_flash\vsh\module\vsh.self')) { Write-Host '  firmware already installed' }
  elseif (-not (Test-Path -LiteralPath $pup)) { $missing += 'RPCS3: no PS3UPDAT.PUP in bios' }
  elseif ($NoFirmware) { Write-Host "  firmware not installed (-NoFirmware): $pup" }
  elseif (-not $Apply) { Write-Host "  would install the firmware from $pup"; $done++ }
  else {
    # RPCS3's first start shows a Welcome box that waits for a click (2026-11-29: the install sat behind it for 10
    # minutes): it is marked seen first. The window is closed by us once the firmware's files are in, so a "done" box
    # cannot keep it open either.
    # (RPCS3 source, rpcs3qt/gui_settings.h: ib_show_welcome = gui_save(main_window, "infoBoxEnabledWelcome"))
    $gs = Join-Path $emu 'rpcs3\GuiConfigs\CurrentSettings.ini'
    New-Item -ItemType Directory -Force (Split-Path $gs) | Out-Null
    $ini = if (Test-Path -LiteralPath $gs) { Get-Content -LiteralPath $gs -Raw } else { '' }
    if ($ini -notmatch '(?ms)^\[main_window\][^\[]*infoBoxEnabledWelcome=false') {
      if ($ini -match '(?ms)^\[main_window\][^\[]*infoBoxEnabledWelcome=') { $ini = [regex]::Replace($ini, '(?ms)(^\[main_window\][^\[]*?infoBoxEnabledWelcome=)\w+', '${1}false') }
      elseif ($ini -match '(?m)^\[main_window\]\s*$') { $ini = $ini -replace '(?m)^\[main_window\]\s*$', "[main_window]`r`ninfoBoxEnabledWelcome=false" }
      else { $ini += "`r`n[main_window]`r`ninfoBoxEnabledWelcome=false`r`n" }
      [IO.File]::WriteAllText($gs, $ini)
    }
    Write-Host "  installing the firmware from $pup (RPCS3's window shows while it unpacks)"
    $p = Start-Process -FilePath $rp -ArgumentList @('--installfw', "`"$pup`"") -WorkingDirectory (Split-Path $rp) -PassThru
    # --installfw still asks: "Install firmware: <file>?" and, for a PUP older than the newest, "Old firmware detected ...
    # Continue installation?" (2026-11-29, 4.90 vs 4.93), then says "Success!". The answers are clicked here (UI
    # Automation: Yes / Continue; the Welcome box's desktop and Start Menu shortcut boxes are unticked first).
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $uia = [Windows.Automation.AutomationElement]; $byPid = New-Object Windows.Automation.PropertyCondition($uia::ProcessIdProperty, $p.Id)
    $isWin = New-Object Windows.Automation.PropertyCondition($uia::ControlTypeProperty, [Windows.Automation.ControlType]::Window)
    function Find-Named($w, [string]$n) { $w.FindFirst([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.PropertyCondition($uia::NameProperty, $n))) }
    $vsh = Join-Path $emu 'rpcs3\dev_flash\vsh\module\vsh.self'; $sw = [Diagnostics.Stopwatch]::StartNew(); $ok = $false
    while (-not $p.HasExited -and $sw.Elapsed.TotalMinutes -lt 10) {
      Start-Sleep 2
      # the boxes are top-level windows on some RPCS3 builds and children of the main window on others (RACE1,
      # 0.0.44-20685, 2026-12-05: main_window > "RPCS3 Firmware Installer"), so every window inside RPCS3's own windows
      # is looked at too
      $tops = @($uia::RootElement.FindAll([Windows.Automation.TreeScope]::Children, $byPid))
      $wins = @($tops) + @($tops | ForEach-Object { @($_.FindAll([Windows.Automation.TreeScope]::Descendants, $isWin)) })
      foreach ($w in $wins) {
        try {
          $title = $w.Current.Name
          if ($title -eq 'Success!') { $ok = $true; continue }
          if ($title -eq 'Welcome to RPCS3') {
            foreach ($n in 'Create desktop shortcut', 'Create Start Menu shortcut') { $cb = Find-Named $w $n; if ($cb) { $tp = $cb.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern); if ($tp.Current.ToggleState -eq 'On') { $tp.Toggle() } } }
            $b = Find-Named $w 'Continue'; if ($b) { $b.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke() }
          } elseif ($title -match 'Firmware Installer') {
            $b = Find-Named $w 'Yes'; if ($b) { $b.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke() }
          }
        } catch { }
      }
      if ($ok -and (Test-Path -LiteralPath $vsh)) { break }
    }
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $vsh) { Write-Host '  firmware installed'; $done++ } else { $missing += 'RPCS3: firmware install did not finish - RPCS3: File > Install Firmware' }
  }
}

# ---- every file catalog\staging.json gives a "place": Switch keys + firmware, Wii U keys, 3DS keys ...
. (Join-Path $PSScriptRoot 'lib\AmStaging.ps1')
$st = Get-AmStaging
$emuDirs = @(Get-ChildItem -LiteralPath $emu -Directory -ErrorAction SilentlyContinue)
foreach ($gid in (Get-AmBiosGroupIds $st)) {
  $g = Get-AmBiosGroup $st $gid
  foreach ($f in @($g.files | Where-Object { $_.place })) {
    $src = ConvertTo-AmOsPath $Root $f.path
    foreach ($pl in $f.place) {
      foreach ($d in $emuDirs) {
        if (-not @($pl.exe | Where-Object { Test-Path -LiteralPath (Join-Path $d.FullName $_) }).Count) { continue }
        if ($pl.ifDir -and -not (Test-Path -LiteralPath (Join-Path $d.FullName $pl.ifDir))) { continue }
        if ($pl.ifNotDir -and (Test-Path -LiteralPath (Join-Path $d.FullName $pl.ifNotDir))) { continue }
        $dst = if ($pl.dir) { Join-Path $d.FullName $pl.dir } else { $d.FullName }
        if (-not (Test-Path -LiteralPath $src)) {
          if ($g.need -eq 'required') {
            $have = if ($f.kind -eq 'folder') { @(Get-ChildItem -LiteralPath $dst -Force -ErrorAction SilentlyContinue).Count } else { Test-Path -LiteralPath (Join-Path $dst (Split-Path $src -Leaf)) }
            if (-not $have) { $missing += "$($d.Name): no $($f.path -replace '/', '\') in <root> ($($g.title))" }
          }
          continue
        }
        Write-Host "$($d.Name): $($g.title)"
        if ($f.kind -eq 'folder') {
          foreach ($x in @(Get-ChildItem -LiteralPath $src -Recurse -File -Force)) {
            $rel = $x.FullName.Substring($src.Length + 1)
            Give $x.FullName (Split-Path (Join-Path $dst $rel)) $x.Name
          }
        } else { Give $src $dst }
      }
    }
  }
}

Write-Host ("emulator BIOS: {0} {1}" -f $done, $(if ($Apply) { 'added' } else { 'to add (dry run - -Apply does it)' }))
foreach ($m in $missing) { Write-Host "  MISSING $m" }
