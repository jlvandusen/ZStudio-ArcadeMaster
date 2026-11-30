<#
.SYNOPSIS
  Builds dist\AmPanel.exe (ArcadeMaster's panel service, docs/13-panel-service.md) from src\panel\*.cs as an x86
  WinForms exe - x86 because Ultimarc's PacDrive32.dll / UltraStik32.dll are 32-bit. Same compilers as
  Build-Launcher.ps1: Roslyn when Visual Studio Build Tools are there, else the .NET Framework's own csc (C# 5).
.EXAMPLE
  tools\Build-AmPanel.ps1
  tools\Build-AmPanel.ps1 -InstallTo R:\ArcadeMaster
#>
param([string]$InstallTo)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
# Roslyn through vswhere (see Build-Launcher.ps1: the tree search took minutes once the C++ build tools were in)
$csc = @()
$vswhere = 'C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe'
if (Test-Path $vswhere) { foreach ($vsp in @(& $vswhere -products * -property installationPath 2>$null)) { $r = [IO.Path]::Combine($vsp, 'MSBuild\Current\Bin\Roslyn\csc.exe'); if ($vsp -and (Test-Path $r)) { $csc = @(Get-Item $r); break } } }
if (-not $csc) { $csc = @(Get-ChildItem 'D:\VS', 'C:\Program Files\Microsoft Visual Studio', 'C:\Program Files (x86)\Microsoft Visual Studio' -Recurse -Filter csc.exe -ErrorAction SilentlyContinue | Where-Object { $_.FullName -match '\\Roslyn\\csc\.exe$' } | Select-Object -First 1) }
$fw = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319'      # 32-bit framework folder: same reference assemblies
if (-not $csc) { $csc = @(Get-Item (Join-Path $fw 'csc.exe') -ErrorAction SilentlyContinue) }
if (-not $csc) { throw 'no C# compiler found (Visual Studio Build Tools Roslyn or the .NET Framework csc.exe)' }
Write-Host "compiler: $($csc[0].FullName)"
$refs = 'System.dll', 'System.Core.dll', 'System.Drawing.dll', 'System.Windows.Forms.dll', 'System.Web.Extensions.dll', 'System.Management.dll', 'System.Xml.dll', 'WPF\System.Speech.dll' | ForEach-Object { "/reference:$(Join-Path $fw $_)" }   # System.Speech lives in the WPF subfolder
$dist = Join-Path $repo 'dist'; New-Item -ItemType Directory -Force $dist | Out-Null
$out = Join-Path $dist 'AmPanel.exe'
$srcs = @(Get-ChildItem (Join-Path $repo 'src\panel') -Filter *.cs | ForEach-Object { $_.FullName })
$icoArg = @(); $ico = Join-Path $dist 'ArcadeMaster.ico'; if (Test-Path $ico) { $icoArg = @("/win32icon:$ico") }   # made by Build-Launcher.ps1
$msg = & $csc[0].FullName /nologo /target:winexe /platform:x86 /optimize+ @icoArg "/out:$out" @refs @srcs 2>&1; $msg | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE) { throw "compile failed ($LASTEXITCODE)" }
Write-Host ("built {0} ({1:N0} KB)" -f $out, ((Get-Item $out).Length / 1KB))
Copy-Item (Join-Path $PSScriptRoot 'panel-rules.json') (Join-Path $dist 'panel-rules.json') -Force   # the default trigger rules ship next to the exe
Copy-Item (Join-Path $PSScriptRoot 'exit-rules.json') (Join-Path $dist 'exit-rules.json') -Force     # how each emulator is ended (exit guard)
Copy-Item (Join-Path $PSScriptRoot 'light-guns.json') (Join-Path $dist 'light-guns.json') -Force     # every light gun ArcadeMaster knows (Guns.cs)
# AmPads.exe (src\pads): plain USB pads as Xbox pads through ViGEmBus. It needs Nefarius' client library from nuget.org,
# pinned by version and file hash (the repo keeps no DLLs). Without it AmPads is skipped - AmPanel is built anyway.
$padsOut = $null
. (Join-Path $PSScriptRoot 'lib\AmFs.ps1')   # Remove-AmTree: deletes never follow folder links
try {
  $vgVer = '1.21.256'; $vgHash = '4458301000B732D115521E99F9936F4EDB70D6CEB3036EF158715E0E6B8902E0'
  $vgDll = Join-Path $dist 'Nefarius.ViGEm.Client.dll'
  if (-not (Test-Path $vgDll) -or (Get-FileHash $vgDll -Algorithm SHA256).Hash -ne $vgHash) {
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("am-vigem-" + [guid]::NewGuid().ToString('n')); New-Item -ItemType Directory -Force $tmp | Out-Null
    try {
      [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
      Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/nefarius.vigem.client/$vgVer/nefarius.vigem.client.$vgVer.nupkg" -OutFile (Join-Path $tmp 'p.zip') -UseBasicParsing
      Add-Type -AssemblyName System.IO.Compression.FileSystem
      $zip = [IO.Compression.ZipFile]::OpenRead((Join-Path $tmp 'p.zip'))
      try { $e = $zip.Entries | Where-Object { $_.FullName -eq 'lib/netstandard2.0/Nefarius.ViGEm.Client.dll' } | Select-Object -First 1; [IO.Compression.ZipFileExtensions]::ExtractToFile($e, (Join-Path $tmp 'c.dll'), $true) } finally { $zip.Dispose() }
      if ((Get-FileHash (Join-Path $tmp 'c.dll') -Algorithm SHA256).Hash -ne $vgHash) { throw "Nefarius.ViGEm.Client $vgVer from nuget.org does not match its known hash" }
      Copy-Item (Join-Path $tmp 'c.dll') $vgDll -Force
    } finally { try { Remove-AmTree $tmp } catch { } }
  }
  $padsOut = Join-Path $dist 'AmPads.exe'
  $prefs = 'System.dll', 'System.Core.dll', 'System.Web.Extensions.dll', 'netstandard.dll' | ForEach-Object { "/reference:$(Join-Path $fw $_)" }
  $psrc = @(Get-ChildItem (Join-Path $repo 'src\pads') -Filter *.cs | ForEach-Object { $_.FullName })
  $msg = & $csc[0].FullName /nologo /target:winexe /platform:anycpu /optimize+ @icoArg "/out:$padsOut" @prefs "/reference:$vgDll" @psrc 2>&1; $msg | ForEach-Object { Write-Host $_ }
  if ($LASTEXITCODE) { throw "AmPads compile failed ($LASTEXITCODE)" }
  Copy-Item (Join-Path $PSScriptRoot 'pad-profiles.json') (Join-Path $dist 'pad-profiles.json') -Force
  Write-Host ("built {0} ({1:N0} KB)" -f $padsOut, ((Get-Item $padsOut).Length / 1KB))
}
catch { Write-Warning "AmPads (Xbox pads for plain USB pads) not built: $($_.Exception.Message)"; $padsOut = $null }
if ($InstallTo) {
  New-Item -ItemType Directory -Force $InstallTo | Out-Null
  $dst = Join-Path $InstallTo 'AmPanel.exe'
  if (Get-Process AmPanel -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $dst }) { Write-Warning "AmPanel is running from $dst - quit it from the tray first"; return }
  # the LEDBlinky.exe shim (Set-ButtonLights) is a copy of AmPanel that RetroFE calls - and it becomes the tray when
  # none runs: an old copy there served old code (2026-11-26). Refresh it with every install.
  $shimExe = Join-Path $InstallTo 'ampanel-shim\LEDBlinky.exe'
  if (Test-Path $shimExe) {
    if (Get-Process LEDBlinky -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $shimExe }) { Write-Warning "the shim $shimExe is running as the tray - close it first"; return }
    Copy-Item $out $shimExe -Force; Write-Host "shim refreshed -> $shimExe"
  }
  Copy-Item $out $dst -Force; Copy-Item (Join-Path $dist 'panel-rules.json') (Join-Path $InstallTo 'panel-rules.json') -Force; Copy-Item (Join-Path $dist 'light-guns.json') (Join-Path $InstallTo 'light-guns.json') -Force; Copy-Item (Join-Path $dist 'exit-rules.json') (Join-Path $InstallTo 'exit-rules.json') -Force; Write-Host "installed -> $dst"
  if ($padsOut) {
    # AmPads holds the virtual pads; AmPanel (PadKeeper) starts it again within seconds
    $padsDst = Join-Path $InstallTo 'AmPads.exe'
    Get-Process AmPads -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $padsDst } | ForEach-Object { $_.Kill(); $_.WaitForExit(5000) | Out-Null }
    Copy-Item $padsOut $padsDst -Force; Copy-Item (Join-Path $dist 'Nefarius.ViGEm.Client.dll') (Join-Path $InstallTo 'Nefarius.ViGEm.Client.dll') -Force
    Copy-Item (Join-Path $dist 'pad-profiles.json') (Join-Path $InstallTo 'pad-profiles.json') -Force; Write-Host "installed -> $padsDst"
  }
}
