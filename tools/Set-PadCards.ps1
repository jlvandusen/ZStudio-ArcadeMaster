<#
.SYNOPSIS
  Show the right controls card on the console lists for the hand-held controller that is plugged in.
  A PS4 pad is plugged in: every console list (SNES, Genesis, N64 ...) shows that pad with the console's buttons on
  it. No pad: the control panel's cards are back. Which pad: the controller scan (tools\wheelmap, tools\pads\pads.json).
  Run at start and when a controller is plugged in or pulled. Only the lists' default card is changed
  (<collection>\medium_artwork\am_controls\default.png; the panel's card is kept beside it); a game's own card stays.
.EXAMPLE
  tools\Set-PadCards.ps1 -RetroFE D:\ArcadeMaster\frontend\LEGENDS-am            # from the pad that is plugged in
  tools\Set-PadCards.ps1 -RetroFE <frontend> -Family snes                        # as if an SNES-style pad were
  tools\Set-PadCards.ps1 -RetroFE <frontend> -Panel                              # the panel's cards back
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [string]$Family,                  # skip the scan: ps3 ps4 ps5 psx xbox n64 snes snespro nes genesis gamecube switch (several: n64,genesis - player 1 first)
  [switch]$Panel,
  [int]$CommandPort = 47802
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmPython.ps1'); $py = Find-AmPython
if (-not $py) { Write-Host 'pad cards: no Python found - nothing changed'; return }
$label = ''
if (-not $Panel -and -not $Family) {
  . (Join-Path $PSScriptRoot 'wheelmap\lib\Common.ps1')
  # every hand-held pad plugged in, player 1's (the first in Windows' order) first: each console list shows its own kind
  # of pad when one is plugged in (the N64 pad on the N64 list ...), else player 1's (New-PadCards.py HOME)
  $pads = @((Get-WMDevices).directInput | Where-Object { $_.pad })
  if ($pads) { $Family = (@($pads | ForEach-Object { $_.pad.family } | Select-Object -Unique)) -join ','; $label = $pads[0].productName.Trim() } else { $Panel = $true }
}
$mark = Join-Path $RetroFE 'am-pad-cards.txt'      # what the lists show now, so a second run with the same pad is quick
$want = $(if ($Panel) { 'panel' } else { $Family })
if ((Test-Path -LiteralPath $mark) -and ([IO.File]::ReadAllText($mark).Trim() -eq $want)) { Write-Host "pad cards: already showing $want"; return }
$a = @((Join-Path $PSScriptRoot 'pads\New-PadCards.py'), '--retrofe', $RetroFE) + $(if ($Panel) { @('--panel') } else { @('--family', $Family) })
$o = & $py @a 2>&1 | Out-String
Write-Host (($o.Trim() -split "`r?`n") | Select-Object -Last 1) $(if ($label) { "(player 1: $label)" })
if ($LASTEXITCODE -eq 0) { [IO.File]::WriteAllText($mark, $want) }
# the open page takes the new card at once (the frontend ignores this when it is not running)
try { $udp = New-Object Net.Sockets.UdpClient; $b = [Text.Encoding]::UTF8.GetBytes('reload'); [void]$udp.Send($b, $b.Length, '127.0.0.1', $CommandPort); $udp.Close() } catch { }