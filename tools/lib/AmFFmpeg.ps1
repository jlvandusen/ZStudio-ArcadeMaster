# Finds ffmpeg.exe the same way in every tool (the Surface's portability audit, 2026-11-29): a release install that
# had ffmpeg just put in by winget has no PATH entry for it until the next logon, so recording and preview clips were
# skipped without a word; two Python tools even carried another PC's user folder as their fallback.
# Order: PATH; winget's Links folder; winget's package folder (Gyan.FFmpeg, newest build first); C:\Program Files\
# ffmpeg\bin; <install root>\_tools\ffmpeg (and its bin\). tools/am_ffmpeg.py is the same lookup for Python.
# Dot-source this file, then: Find-AmFFmpeg [-Root <ArcadeMaster install root>]  -> full path, or $null
function Find-AmFFmpeg([string]$Root) {
  $hit = Get-Command ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($hit) { return $hit.Source }
  $cands = @(
    (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\ffmpeg.exe')
  )
  $cands += @(Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages') -Directory -Filter '*FFmpeg*' -ErrorAction SilentlyContinue |
              ForEach-Object { Get-ChildItem $_.FullName -Directory -ErrorAction SilentlyContinue } |
              ForEach-Object { Join-Path $_.FullName 'bin\ffmpeg.exe' } | Where-Object { Test-Path $_ } |
              Sort-Object { (Get-Item $_).LastWriteTime } -Descending)
  $cands += (Join-Path $env:ProgramFiles 'ffmpeg\bin\ffmpeg.exe')
  foreach ($r in @($Root) | Where-Object { $_ }) {
    $cands += (Join-Path $r '_tools\ffmpeg\ffmpeg.exe'); $cands += (Join-Path $r '_tools\ffmpeg\bin\ffmpeg.exe')
  }
  foreach ($c in $cands) { if ($c -and (Test-Path -LiteralPath $c)) { return $c } }
  return $null
}
