<#
.SYNOPSIS
  ArcadeMaster - install from the release zip. Unzip the release anywhere (for example D:\ArcadeMaster), then run:
    powershell -ExecutionPolicy Bypass -File D:\ArcadeMaster\Install.ps1
  It runs repo\tools\Install-ArcadeMaster.ps1 for this folder: Windows runtimes, every emulator (downloaded at its
  tested version), a folder per system for your games with a guide, BIOS checks, your controls set up, the game lists,
  lights and the health check. INSTALL-REPORT.md in this folder says what is ready and what is left.
  (Get-ArcadeMaster.ps1 does the download and unzip too: it is the only file a new PC needs.)
  ArcadeMaster never ships or downloads ROMs or BIOS files: you bring your own (GAMES-AND-BIOS in this folder).
  GPL-3.0: source and licence at https://github.com/jlvandusen/ZStudio-ArcadeMaster (frontend:
  https://github.com/jlvandusen/ZStudio-retrofe, based on RetroFE; thanks to the RetroFE and CoinOPS teams).
  Any parameter of Install-ArcadeMaster.ps1 works here too (-Cabinet racing, -BiosFrom <folder>, -Check ...).
#>
param(
  [switch]$Startup,              # kept for older instructions: starting with Windows is now the default (-NoStartup turns it off)
  [switch]$SkipPrerequisites,    # skip the runtimes and tools steps
  [switch]$NoWizard,             # kept for older instructions: the installer does what the wizard did
  [Parameter(ValueFromRemainingArguments)]$Rest
)
$ErrorActionPreference = 'Stop'
$inst = Join-Path $PSScriptRoot 'repo\tools\Install-ArcadeMaster.ps1'
$argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $inst, '-Root', $PSScriptRoot)
if ($SkipPrerequisites) { $argv += @('-Skip', 'runtimes,tools') }
$argv += @($Rest)
& powershell @argv
exit $LASTEXITCODE
