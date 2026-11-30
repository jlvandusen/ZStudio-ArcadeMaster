# System Health entries written between health checks (James 2026-11-29: "every repair shows in System Health").
#
# The health check (Repair-ArcadeHealth.ps1) writes <manifest>\health.json as a whole. The tools that heal on the fly -
# the hot-plug refresh (Update-Controllers), the drive refresh (Update-Storage), the after-game heal (Repair-AfterGame),
# the deferred half of the boot check - put their own line into the same file with this, so System Health always shows
# the latest repair, not only what the last full check saw.
#
# Dot-source this file, then:
#   Set-AmHealthEntry -ManifestDir <dir> -Id devices -Label 'Controllers and devices' -State FIXED -Detail '...'
#   Merge-AmHealthResults -ManifestDir <dir> -Results <list of @{id; label; state; detail}> [-Part deferred]
# An entry with the same id is replaced; the ok / fixed / warn totals are counted again. The write goes to a temporary
# file first and is then swapped in, so the frontend never reads half a file.
function Write-AmHealthFile([string]$ManifestDir, $summary) {
  $f = Join-Path $ManifestDir 'health.json'; $tmp = "$f.$PID.tmp"
  $summary.ok = @($summary.checks | Where-Object { $_.state -eq 'OK' }).Count
  $summary.fixed = @($summary.checks | Where-Object { $_.state -eq 'FIXED' }).Count
  $summary.warn = @($summary.checks | Where-Object { $_.state -eq 'WARN' }).Count
  [IO.File]::WriteAllText($tmp, ($summary | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding $false))
  for ($i = 0; $i -lt 5; $i++) {
    try { if (Test-Path -LiteralPath $f) { [IO.File]::Replace($tmp, $f, $null) } else { [IO.File]::Move($tmp, $f) }; return }
    catch { Start-Sleep -Milliseconds 200 }
  }
  Remove-Item -LiteralPath $tmp -ErrorAction SilentlyContinue
}
function Read-AmHealthFile([string]$ManifestDir) {
  $f = Join-Path $ManifestDir 'health.json'
  $h = $null; if (Test-Path -LiteralPath $f) { try { $h = Get-Content -LiteralPath $f -Raw | ConvertFrom-Json } catch { } }
  $checks = New-Object Collections.Generic.List[object]
  if ($h -and $h.checks) { foreach ($c in @($h.checks)) { $o = [ordered]@{}; foreach ($p in $c.PSObject.Properties) { $o[$p.Name] = $p.Value }; $checks.Add($o) } }
  $s = [ordered]@{ at = $(if ($h -and $h.at) { [string]$h.at } else { (Get-Date).ToString('s') }); ok = 0; fixed = 0; warn = 0; checks = $checks; lkg = $(if ($h) { $h.lkg } else { $null }) }
  if ($h -and $h.parts) { $s.parts = $h.parts }
  $s
}
function Merge-AmHealthResults([string]$ManifestDir, $Results, [string]$Part) {
  $s = Read-AmHealthFile $ManifestDir
  foreach ($r in $Results) {   # not @($Results): a List of ordered tables inside @() fails in PowerShell 5.1 ("Argument types do not match")
    $r2 = [ordered]@{ id = $r.id; label = $r.label; state = $r.state; detail = $r.detail; at = $(if ($r.at) { $r.at } else { (Get-Date).ToString('s') }) }
    $i = -1; for ($k = 0; $k -lt $s.checks.Count; $k++) { if ($s.checks[$k].id -eq $r2.id) { $i = $k; break } }
    if ($i -ge 0) { $s.checks[$i] = $r2 } else { $s.checks.Add($r2) }
  }
  if ($Part) { $pp = [ordered]@{}; if ($s.parts) { foreach ($p in $s.parts.PSObject.Properties) { $pp[$p.Name] = $p.Value } }; $pp[$Part] = (Get-Date).ToString('s'); $s.parts = $pp }
  Write-AmHealthFile $ManifestDir $s
}
function Set-AmHealthEntry([string]$ManifestDir, [string]$Id, [string]$Label, [ValidateSet('OK', 'FIXED', 'WARN')][string]$State, [string]$Detail) {
  try { Merge-AmHealthResults $ManifestDir @([ordered]@{ id = $Id; label = $Label; state = $State; detail = $Detail }) } catch { }
}
