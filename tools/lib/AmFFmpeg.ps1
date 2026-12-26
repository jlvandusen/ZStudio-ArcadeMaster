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

# Does this ffmpeg's NVIDIA encoder (h264_nvenc) really work here? A test encode, not the encoder list: every ffmpeg
# build lists h264_nvenc, but a driver older than the build needs rejects it ("Driver does not support the required
# nvenc API version", DESKTOP-RACE2's GTX 1060 on 582.78 with ffmpeg 9.1, 2026-12-26) - every game recording there
# failed in its first second. The answer is kept for the session (one test encode, ~0.5 s).
function Test-AmNvenc([string]$FFmpeg) {
  if (-not $FFmpeg) { return $false }
  if (-not $script:AmNvencOk) { $script:AmNvencOk = @{} }
  if ($script:AmNvencOk.ContainsKey($FFmpeg)) { return $script:AmNvencOk[$FFmpeg] }
  $ok = $false
  if ((& $FFmpeg -hide_banner -encoders 2>$null) -match 'h264_nvenc') {
    $probe = Join-Path $env:TEMP "am-nvenc-$PID.mp4"
    # the "driver too old" message goes to stderr, which PowerShell 5.1 under 'Stop' would turn into a terminating error
    $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & cmd /c "`"$FFmpeg`" -hide_banner -v error -y -f lavfi -i testsrc2=s=320x240:d=0.5 -c:v h264_nvenc -preset p4 `"$probe`" 2>nul" | Out-Null
    $ErrorActionPreference = $eap
    $ok = ($LASTEXITCODE -eq 0) -and (Test-Path $probe) -and ((Get-Item $probe).Length -gt 0)
    Remove-Item $probe -ErrorAction SilentlyContinue
  }
  $script:AmNvencOk[$FFmpeg] = $ok
  $ok
}
