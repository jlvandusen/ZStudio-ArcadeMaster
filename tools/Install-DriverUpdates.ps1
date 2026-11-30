<#
.SYNOPSIS
  One-time setup (run elevated): the scheduled task "ArcadeMaster Driver Updates". It keeps the Nefarius pad drivers
  (github.com/nefarius) at their latest release, silently, with no admin prompt after this one:
    ViGEmBus  - the virtual Xbox pads (always kept installed)
    DsHidMini - PS3 pads (always kept installed; 3.28+ needs the .NET 10 Desktop Runtime, installed with it)
    HidHide   - hides a plain USB pad from games so they see only AmPads' Xbox pad (always kept installed); the task
                also keeps AmPads, AmPanel and PowerShell on HidHide's allowed list and cloaking on. Which pads are
                hidden is AmPanel's job (src\panel\PadKeeper.cs: the pads in pad-profiles.json, on whatever port)
  The task runs as SYSTEM at every start-up and every Sunday 04:30, and any signed-in user may start it
  (schtasks /run /tn "ArcadeMaster Driver Updates"). Each download must be signed by Nefarius Software Solutions
  (Microsoft Corporation for .NET) or it is not installed. Nothing is installed while a game is running.
  Why: James 2026-11-30: "we should always keep our stuff up to speed with his github of goodies from nefarius" and
  "check to see if there is always a silent install mode - I bet we could have bypassed the prompt". The installers
  are silent (/qn), but a driver install always needs admin rights; a SYSTEM task is the one way past the prompt.
  The update code is stored inside the task itself, not read from the clone, so nobody can change what SYSTEM runs
  by editing a file in the user's folders.
  Part of the installer's one admin prompt (Install-SystemTasks.ps1 item "drivers"), so a new cabinet - and an old one
  at its next "Set up this PC" - gets the drivers without anyone asking (James 2026-11-30: "when installing the
  frontend suite shouldn't it have installed it"). Registering starts the task once at once; -RunNow also waits for it.
.EXAMPLE
  Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File "<your clone>\tools\Install-DriverUpdates.ps1" -ManifestDir "<manifest>" -RunNow'
  Give -File a full path: an elevated PowerShell ignores -WorkingDirectory and starts in C:\Windows\System32.
#>
param([Parameter(Mandatory)][string]$ManifestDir, [switch]$RunNow, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'ArcadeMaster Driver Updates'
$svc = New-Object -ComObject Schedule.Service; $svc.Connect()
$folder = $svc.GetFolder('\')
if ($Remove) { try { $folder.DeleteTask($name, 0); Write-Host "task '$name' removed" } catch { Write-Host "no task '$name'" }; return }
$log = Join-Path $ManifestDir 'driver-updates.log'

# what the task runs (Windows PowerShell 5.1 as SYSTEM). __LOG__ is filled in below.
$body = @'
$ErrorActionPreference = 'Continue'; $ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$log = '__LOG__'
function Write-Log($m) { try { Add-Content $log ('[' + (Get-Date -f 'yyyy-MM-dd HH:mm:ss') + '] ' + $m) } catch { } }
# always four parts: [version]'1.5.230.0' is greater than [version]'1.5.230', so HidHide's tag v1.5.230.0 against the
# installed 1.5.230 looked like an update on every run (2P stand-up, 2026-11-30)
function Get-Ver($s) { if ("$s" -match '(\d+(\.\d+){1,3})') { $p = @($matches[1].Split('.')); while ($p.Count -lt 4) { $p += '0' }; [version]($p -join '.') } else { [version]'0.0.0.0' } }
function Test-Signer($f, $who) { $s = Get-AuthenticodeSignature $f; ($s.Status -eq 'Valid') -and ($s.SignerCertificate.Subject -match $who) }
# never while a game runs: a driver update drops the pads for a moment
$fe = Get-CimInstance Win32_Process -Filter "Name='retrofe.exe'" | Select-Object -First 1
if ($fe -and (Get-CimInstance Win32_Process -Filter "ParentProcessId=$($fe.ProcessId)")) { Write-Log 'a game is running - not now'; return }
$dir = Join-Path $env:windir 'Temp\ArcadeMaster-drivers'
New-Item -ItemType Directory -Force $dir | Out-Null
$keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
$apps = @(Get-ItemProperty $keys -ErrorAction SilentlyContinue)
$want = @(
    @{ Name = 'ViGEmBus';  Repo = 'nefarius/ViGEmBus';  Match = 'ViGEm Bus';  Asset = '\.exe$'; Always = $true },
    @{ Name = 'DsHidMini'; Repo = 'nefarius/DsHidMini'; Match = 'DsHidMini';  Asset = '\.msi$'; Always = $true },
    @{ Name = 'HidHide';   Repo = 'nefarius/HidHide';   Match = 'HidHide';    Asset = 'x64.*\.exe$|\.exe$'; Always = $true }
)
foreach ($c in $want) {
    $have = $apps | Where-Object { "$($_.DisplayName)" -match $c.Match } | Select-Object -First 1
    if (-not $have -and -not $c.Always) { continue }
    try { $r = Invoke-RestMethod "https://api.github.com/repos/$($c.Repo)/releases/latest" -Headers @{ 'User-Agent' = 'ArcadeMaster-cabinet' } -UseBasicParsing }
    catch { Write-Log "$($c.Name): GitHub not reachable - $($_.Exception.Message)"; continue }
    $new = Get-Ver $r.tag_name
    $old = if ($have) { Get-Ver $have.DisplayVersion } else { [version]'0.0' }
    if ($new -le $old) { Write-Log "$($c.Name) $old is the latest"; continue }
    $a = $r.assets | Where-Object { $_.name -match $c.Asset -and $_.name -notmatch 'arm64[^_]*\.|x86\.exe$' } | Select-Object -First 1
    if (-not $a) { $a = $r.assets | Where-Object { $_.name -match $c.Asset } | Select-Object -First 1 }
    if (-not $a) { Write-Log "$($c.Name) $($r.tag_name): no installer in the release"; continue }
    if ($c.Name -eq 'DsHidMini' -and -not (Get-ChildItem "$env:ProgramFiles\dotnet\shared\Microsoft.WindowsDesktop.App" -Directory -ErrorAction SilentlyContinue | Where-Object Name -like '10.*')) {
        $nf = Join-Path $dir 'windowsdesktop-runtime-10-x64.exe'
        try {
            Invoke-WebRequest 'https://aka.ms/dotnet/10.0/windowsdesktop-runtime-win-x64.exe' -OutFile $nf -UseBasicParsing
            if (Test-Signer $nf 'O=Microsoft Corporation') { $p = Start-Process $nf '/install /quiet /norestart' -Wait -PassThru; Write-Log ".NET 10 Desktop Runtime (for DsHidMini): exit $($p.ExitCode)" }
            else { Write-Log '.NET 10 Desktop Runtime download is not signed by Microsoft - skipped' }
        } catch { Write-Log ".NET 10 Desktop Runtime: $($_.Exception.Message)" }
    }
    $f = Join-Path $dir $a.name
    try { Invoke-WebRequest $a.browser_download_url -OutFile $f -UseBasicParsing } catch { Write-Log "$($c.Name): download failed - $($_.Exception.Message)"; continue }
    if (-not (Test-Signer $f 'Nefarius Software Solutions')) { Write-Log "$($c.Name) $($a.name) is not signed by Nefarius - not installed"; Remove-Item $f -Force; continue }
    if ($f -like '*.msi') { $p = Start-Process msiexec.exe "/i `"$f`" /qn /norestart /l*v `"$f.log`"" -Wait -PassThru }
    else { $p = Start-Process $f '/qn /norestart' -Wait -PassThru }
    $note = if ($p.ExitCode -eq 3010) { ' (finishes at the next restart)' } elseif ($p.ExitCode -ne 0) { ' (FAILED)' } else { '' }
    Write-Log "$($c.Name) $old -> $new$(if ($have) { '' } else { ' installed' }): exit $($p.ExitCode)$note"
    Remove-Item $f -Force -ErrorAction SilentlyContinue
}
# HidHide: the programs that still see hidden pads (AmPads reads them; AmPanel and PowerShell count them), cloaking on
$cli = Join-Path $env:ProgramFiles 'Nefarius Software Solutions\HidHide\x64\HidHideCLI.exe'
if (Test-Path $cli) {
    $reg = (& $cli --app-list 2>&1 | Out-String)
    foreach ($a in @((Join-Path '__AMROOT__' 'AmPads.exe'), (Join-Path '__AMROOT__' 'AmPanel.exe'), (Join-Path $env:windir 'System32\WindowsPowerShell\v1.0\powershell.exe'))) {
        if ((Test-Path $a) -and $reg.IndexOf("`"$a`"", [StringComparison]::OrdinalIgnoreCase) -lt 0) { & $cli --app-reg "$a" | Out-Null; Write-Log "HidHide: $a may see hidden pads" }
    }
    & $cli --cloak-on | Out-Null
}
'@
$amRoot = Split-Path $ManifestDir
$cmd = $body.Replace('__LOG__', $log.Replace("'", "''")).Replace('__AMROOT__', $amRoot.Replace("'", "''"))
$enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd))
$def = $svc.NewTask(0)
$def.RegistrationInfo.Description = 'Keeps the Nefarius pad drivers (ViGEmBus, DsHidMini, HidHide) at their latest signed release (ArcadeMaster).'
$def.Settings.ExecutionTimeLimit = 'PT30M'; $def.Settings.AllowDemandStart = $true; $def.Settings.DisallowStartIfOnBatteries = $false
$def.Settings.StartWhenAvailable = $true; $def.Settings.RunOnlyIfNetworkAvailable = $true
$def.Principal.UserId = 'S-1-5-18'; $def.Principal.LogonType = 5; $def.Principal.RunLevel = 1   # SYSTEM, highest
$boot = $def.Triggers.Create(8); $boot.Delay = 'PT3M'                                             # at start-up, once the network is up
$week = $def.Triggers.Create(3); $week.StartBoundary = '2026-01-04T04:30:00'; $week.DaysOfWeek = 1; $week.WeeksInterval = 1   # Sundays 04:30
$act = $def.Actions.Create(0); $act.Path = 'powershell.exe'; $act.Arguments = "-NoProfile -WindowStyle Hidden -EncodedCommand $enc"
# SDDL: SYSTEM and Administrators full; Authenticated Users read + run (Update-Cabinet, not elevated, may start it)
[void]$folder.RegisterTaskDefinition($name, $def, 6, 'SYSTEM', $null, 5, 'D:(A;;FA;;;SY)(A;;FA;;;BA)(A;;GRGX;;;AU)')
Write-Host "task '$name' registered (SYSTEM: at start-up and Sundays 04:30; any signed-in user may start it)"
& schtasks.exe /run /tn $name | Out-Null   # the drivers now, not at the next start-up
if ($RunNow) {
    $t0 = Get-Date
    do { Start-Sleep 3; $st = (Get-ScheduledTask -TaskName $name).State } while ($st -eq 'Running' -and ((Get-Date) - $t0).TotalMinutes -lt 20)
    if (Test-Path $log) { Get-Content $log -Tail 5 }
}
