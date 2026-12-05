<#
.SYNOPSIS
  Sets up every control on a cabinet by itself: detects what is plugged in, recognises each device's family
  (catalog\input-families.json), decides which player uses what, writes <Manifest>\panel.json and every emulator's
  input config under <Root>\emulators (RetroArch, MAME, the standalone emulators, Switch, Demul, Redream,
  TeknoParrot, Supermodel guns). A device it cannot recognise is named, with the guided capture to use instead
  (AmPanel, Tools > Panel Test).
.DESCRIPTION
  Detection reuses tools\wheelmap\WheelMap.ps1 -Detect (DirectInput, raw-input mice, XInput) and the PnP list
  (keyboards, mice, HID functions), read-only. The engine is tools\Set-CabinetInput.py (tools\lib\am_input.py).
  Learned keys in an existing <Manifest>\panel.json (LEDBlinky import, Panel Test) are kept. Refuses the configured
  live install unless -Live is given (the installer passes it for the install it is setting up).
.EXAMPLE
  tools\Set-CabinetInput.ps1 -Root E:\AM-InstallTest -Manifest E:\AM-InstallTest\manifest -DryRun
  tools\Set-CabinetInput.ps1 -Root E:\AM-InstallTest -Manifest E:\AM-InstallTest\manifest
  tools\Set-CabinetInput.ps1 -Root E:\AM-InstallTest -Manifest E:\AM-InstallTest\manifest -Snapshot tools\tests\input-fixtures\race1.json
#>
param(
  [Parameter(Mandatory)][string]$Root,
  [Parameter(Mandatory)][string]$Manifest,
  [switch]$DryRun,
  [string]$Snapshot,          # a recorded snapshot instead of detecting (tests, another cabinet's devices)
  [string]$SaveSnapshot,      # also keep what was detected here (a real run keeps it as <Manifest>\input-devices.json anyway)
  [string]$Hint,              # the cabinet's hand-made panel file; default tools\panels\<COMPUTERNAME>.json when there is one
  [ValidateSet('auto', 'ryujinx', 'yuzu-family')][string]$Switch = 'auto',
  [string]$Only,              # e.g. 'retroarch,mame'
  [switch]$Fresh,             # ignore the existing panel.json's learned keys
  [switch]$Live
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmPython.ps1')
$py = Find-AmPython
if (-not $py) { throw 'Python 3 was not found (Install-Prerequisites.ps1 installs it)' }

if (-not $Snapshot) {
  # ---- detect (read-only): DirectInput / raw-input mice / XInput from WheelMap, the rest from the PnP list
  $di = & (Join-Path $PSScriptRoot 'wheelmap\WheelMap.ps1') -Detect *>&1 | Out-String
  . (Join-Path $PSScriptRoot 'lib\AmPnp.ps1')
  $pnp = @(Get-AmPnpDevices | Where-Object { $_.InstanceId -match '^(HID|USB)\\VID_' } | ForEach-Object {
      [ordered]@{ class = $_.Class; id = $_.InstanceId; name = $_.FriendlyName; status = $_.Status } })
  # the Xbox pads AmPads makes on Nefarius' ViGEm bus are the same pads again
  $virtual = 0
  try {
    $bus = @(Get-PnpDevice -PresentOnly -ErrorAction Stop | Where-Object { $_.FriendlyName -match 'Virtual Gamepad Emulation Bus' } | ForEach-Object { $_.InstanceId })
    if ($bus) {
      $virtual = @(Get-PnpDevice -PresentOnly -ErrorAction Stop | Where-Object { $_.InstanceId -match '^USB\\VID_(045E&PID_028E|054C&PID_05C4)\\' } | Where-Object {
          $bus -contains [string](Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_Parent -ErrorAction SilentlyContinue).Data }).Count
    }
  } catch { }
  $snap = [ordered]@{ machine = $env:COMPUTERNAME; taken = (Get-Date).ToString('s'); directinput = $di; pnp = $pnp; virtualPads = $virtual }
  $json = $snap | ConvertTo-Json -Depth 5
  if ($SaveSnapshot) {
    New-Item -ItemType Directory -Force (Split-Path $SaveSnapshot) | Out-Null
    [IO.File]::WriteAllText($SaveSnapshot, $json, (New-Object Text.UTF8Encoding $false))
    $Snapshot = $SaveSnapshot
  } else {
    $Snapshot = Join-Path ([IO.Path]::GetTempPath()) ("am-input-devices-{0}.json" -f $PID)
    [IO.File]::WriteAllText($Snapshot, $json, (New-Object Text.UTF8Encoding $false))
    $tempSnap = $true
  }
}
if (-not $Hint) { $h = Join-Path $PSScriptRoot "panels\$env:COMPUTERNAME.json"; if (Test-Path $h) { $Hint = $h } }

$pyArgs = @((Join-Path $PSScriptRoot 'Set-CabinetInput.py'), '--snapshot', $Snapshot, '--root', $Root, '--manifest', $Manifest, '--switch', $Switch)
if ($DryRun) { $pyArgs += '--dry-run' }
if ($Hint) { $pyArgs += @('--hint', $Hint) }
if ($Only) { $pyArgs += @('--only', $Only) }
if ($Fresh) { $pyArgs += '--fresh' }
if ($Live) { $pyArgs += '--live' }
try {
  & $py @pyArgs
  $code = $LASTEXITCODE
} finally {
  if ($tempSnap) { Remove-Item $Snapshot -ErrorAction SilentlyContinue }
}
exit $code
