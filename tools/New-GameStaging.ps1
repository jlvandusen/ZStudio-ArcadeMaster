<#
.SYNOPSIS
  Makes the places a cabinet's games and BIOS go, from catalog\staging.json (docs/25-games-and-bios.md):
    <root>\library\roms\<system>\_README.txt  one folder per system the cabinet supports (the live pedestal's folder
                                              names), each with what goes there: file types, an example, the BIOS
    <root>\bios\BIOS-CHECKLIST.txt            every BIOS / firmware / key file: name, MD5, needed or not, where it ends up
    <root>\saves                              (and saves\xbox for the Xbox hard disk image)
    <root>\GAMES-AND-BIOS.html                the guide: where everything goes, three ways to bring games in, what to run
  -BiosFrom <kit> fills <root>\bios (and saves\xbox) from a BIOS kit (tools\Export-BiosKit.ps1), copying only files that
  are not there yet.
  Safe to run again: it never changes or deletes a file that is not its own. Its own files (the READMEs, the checklist,
  the guide) carry a "made by New-GameStaging" line and are rewritten when the list changes; a file of the same name
  without that line is left alone.
  Then: tools\Set-EmulatorBios.ps1 -Root <root> -Apply (the emulators' own copies), tools\Test-Bios.ps1 -Root <root>.
.EXAMPLE
  tools\New-GameStaging.ps1 -Root C:\ArcadeMaster
  tools\New-GameStaging.ps1 -Root C:\ArcadeMaster -BiosFrom \\nas\share\ArcadeMaster\installer\bios-kit
#>
param(
  [Parameter(Mandatory)][string]$Root,   # <ArcadeMaster>
  [string]$BiosFrom,                     # a BIOS kit folder (has bios\ and kit-manifest.json)
  [string]$RetroFE                       # the frontend folder, named in the READMEs (found under <root>\frontend when not given)
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmStaging.ps1')
$st = Get-AmStaging
New-Item -ItemType Directory -Force $Root | Out-Null
$Root = (Resolve-Path -LiteralPath $Root).Path.TrimEnd('\')
$repo = Split-Path $PSScriptRoot
$MARK = 'made by ArcadeMaster tools\New-GameStaging.ps1 from catalog\staging.json'
$utf8 = New-Object Text.UTF8Encoding($false)
$made = 0; $kept = 0; $same = 0; $dirs = 0
if (-not $RetroFE) {
  $RetroFE = @(Get-ChildItem -LiteralPath (Join-Path $Root 'frontend') -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'collections') } | Select-Object -First 1 | ForEach-Object { $_.FullName })[0]
  if (-not $RetroFE) { $RetroFE = Join-Path $Root 'frontend\<build>' }
}
$refresh = "powershell -ExecutionPolicy Bypass -File `"$repo\tools\Invoke-FirstRun.ps1`" -RetroFE `"$RetroFE`" -ManifestDir `"$Root\manifest`" -Apply"

function New-StagingDir([string]$p) { if (-not (Test-Path -LiteralPath $p)) { New-Item -ItemType Directory -Force $p | Out-Null; $script:dirs++ } }
# writes one of our own files: a new one, or ours with other text; never a file of the same name that is not ours
function Own([string]$path, [string]$text) {
  if (Test-Path -LiteralPath $path) {
    $old = [IO.File]::ReadAllText($path)
    if ($old -eq $text) { $script:same++; return }
    if ($old -notmatch [regex]::Escape($MARK)) { Write-Host "  left alone (not ours): $path"; $script:kept++; return }
  }
  [IO.File]::WriteAllText($path, $text, $utf8); $script:made++
}
function Rel([string]$p) { ($p -replace '/', '\') }
function GroupFiles($g) {
  @($g.files | ForEach-Object {
      if ($_.kind -eq 'match') { 'any PS2 BIOS dump (scph*.bin / ps2-*.bin, 4 MB) in bios' }
      elseif ($_.kind -eq 'folder') { (Rel $_.path) + '\ (folder)' }
      else { Rel $_.path } })
}

# ---- folders
New-StagingDir (Join-Path $Root 'library\roms'); New-StagingDir (Join-Path $Root 'bios'); New-StagingDir (Join-Path $Root 'saves'); New-StagingDir (Join-Path $Root 'manifest')
foreach ($gid in (Get-AmBiosGroupIds $st)) {
  foreach ($f in (Get-AmBiosGroup $st $gid).files) {
    if ($f.kind -eq 'match') { continue }
    $p = ConvertTo-AmOsPath $Root $f.path
    if ($f.kind -eq 'folder' -and $f.path -like 'bios/switch/*') { New-StagingDir $p } else { New-StagingDir (Split-Path $p) }
  }
}

# ---- one folder + README per system
$nl = "`r`n"
foreach ($s in $st.systems) {
  $d = Join-Path $Root ('library\roms\' + $s.folder); New-StagingDir $d
  $req = @($s.bios | ForEach-Object { Get-AmBiosGroup $st $_ } | Where-Object { $_.need -eq 'required' })
  $opt = @($s.bios | ForEach-Object { Get-AmBiosGroup $st $_ } | Where-Object { $_.need -ne 'required' })
  $L = New-Object Collections.Generic.List[string]
  $L.Add("$($s.name) games go here."); $L.Add("($MARK - rewritten each run; your own notes belong in another file)"); $L.Add('')
  $L.Add("Folder:      $d")
  $L.Add("List:        " + $(if (@($s.lists).Count) { @($s.lists) -join ', ' } else { "(made when the first games are here)" }))
  $alt = if ($s.alternatives) { " (also runs on: $(@($s.alternatives) -join ', '))" } else { '' }
  $L.Add("Emulator:    $($s.emulator)$alt")
  $L.Add("File types:  " + ((@($s.extensions) | ForEach-Object { ".$_" }) -join ' '))
  $L.Add("Example:     $d\$($s.example)")
  if ($s.m3u) { $L.Add("Multi-disc:  keep each disc here and add one <game>.m3u that lists the disc file names, one per line, so the list shows the game once.") }
  if (-not $req.Count -and -not $opt.Count) { $L.Add('BIOS:        none needed') }
  foreach ($g in $req) {
    $gf = @(GroupFiles $g)
    $w = if ($g.rule -ne 'any') { $gf -join ' + ' } elseif ($gf.Count -le 4) { $gf -join ' or ' } else { (($gf | Select-Object -First 3) -join ' or ') + " (or one of $($gf.Count - 3) more: bios\BIOS-CHECKLIST.txt)" }
    $L.Add("BIOS:        NEEDED - $($g.title): $w, in $Root")
  }
  foreach ($g in $opt) { $L.Add("BIOS:        optional - $($g.title): " + ((GroupFiles $g) -join ', ')) }
  if ($s.note) { $L.Add("Note:        $($s.note)") }
  $L.Add('')
  $L.Add('After adding games, make the lists, art and controls: Set up this PC (tray icon > Set up this PC... > 2. SET IT UP), or')
  $L.Add("  $refresh")
  $L.Add("Check the BIOS: powershell -ExecutionPolicy Bypass -File `"$repo\tools\Test-Bios.ps1`" -Root `"$Root`"")
  $L.Add("The full guide: $Root\GAMES-AND-BIOS.html")
  Own (Join-Path $d '_README.txt') (($L -join $nl) + $nl)
}

# ---- BIOS checklist
$users = @{}
foreach ($s in $st.systems) { foreach ($g in @($s.bios)) { if (-not $users.ContainsKey($g)) { $users[$g] = @() }; $users[$g] += $s.name } }
$C = New-Object Collections.Generic.List[string]
$C.Add('ArcadeMaster BIOS checklist'); $C.Add("($MARK)"); $C.Add('')
$C.Add("Put each file in $Root\bios exactly as named below (subfolders too). RetroArch reads this folder directly; the")
$C.Add('standalone emulators get their copies from it (tools\Set-EmulatorBios.ps1). MD5 = the standard known-good dump')
$C.Add('(libretro System.dat, Batocera''s BIOS list). Check everything with:')
$C.Add("  powershell -ExecutionPolicy Bypass -File `"$repo\tools\Test-Bios.ps1`" -Root `"$Root`"")
$C.Add('BIOS files are copyrighted: dump them from hardware you own. Never download them.'); $C.Add('')
foreach ($gid in (Get-AmBiosGroupIds $st)) {
  if (-not $users.ContainsKey($gid)) { continue }
  $g = Get-AmBiosGroup $st $gid
  $how = if ($g.rule -eq 'any') { 'ONE of these is enough' } else { 'all of these' }
  $C.Add("[$($g.need.ToUpper())] $($g.title)  -  for: $($users[$gid] -join ', ')  ($how)")
  foreach ($f in $g.files) {
    if ($f.kind -eq 'match') { $C.Add("    bios\<any>.bin    any real PS2 BIOS, 4 MB ($(@($f.md5).Count) known-good dumps on the list)") }
    elseif ($f.kind -eq 'folder') { $C.Add("    $(Rel $f.path)\    folder") }
    else {
      $h = if ($f.md5) { 'md5 ' + (@($f.md5 | ForEach-Object { $_.md5 }) -join ' or ') } else { 'no standard hash: only checked that it is there' }
      $C.Add("    $(Rel $f.path)    $h")
    }
    foreach ($t in @($f.to)) { $C.Add("        -> $t") }
  }
  if ($g.note) { $C.Add("    $($g.note)") }
  $C.Add('')
}
Own (Join-Path $Root 'bios\BIOS-CHECKLIST.txt') (($C -join $nl) + $nl)

# ---- the guide
function Enc([string]$t) { [Net.WebUtility]::HtmlEncode($t) }
$sb = New-Object Text.StringBuilder
function A([string]$t) { [void]$sb.Append($t).Append("`n") }
A '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
A "<!-- $MARK -->"
A '<title>Games and BIOS</title><style>'
A ':root{--bg:#fff;--fg:#1d1d1f;--mute:#5f6368;--line:#d9d9de;--head:#f3f3f6;--ok:#137333;--warn:#a05a00;--code:#f5f5f7}'
A '@media (prefers-color-scheme:dark){:root{--bg:#151517;--fg:#ececf0;--mute:#a0a0aa;--line:#34343a;--head:#222226;--ok:#81c995;--warn:#f0b35a;--code:#232327}}'
A 'body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,Segoe UI,sans-serif}main{max-width:1100px;margin:0 auto;padding:24px 16px}'
A 'h1{font-size:26px;margin:0 0 4px}h2{margin-top:32px;font-size:20px;border-bottom:1px solid var(--line);padding-bottom:4px}p.sub{color:var(--mute);margin-top:0}'
A 'code,pre{background:var(--code);border-radius:4px;font:13px/1.45 Consolas,monospace}code{padding:1px 4px}pre{padding:10px 12px;overflow-x:auto;white-space:pre-wrap;word-break:break-all}'
A '.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13.5px}th,td{border:1px solid var(--line);padding:5px 7px;text-align:left;vertical-align:top}th{background:var(--head);position:sticky;top:0}'
A '.need{color:var(--warn);font-weight:600}.none{color:var(--ok)}.mute{color:var(--mute)}li{margin:4px 0}'
A '</style></head><body><main>'
A '<h1>Games and BIOS</h1>'
A ("<p class=`"sub`">Where every game and BIOS file goes on this cabinet ($(Enc $Root)). Made from catalog\staging.json. The same guide, with more detail: docs\25-games-and-bios.md.</p>")
A '<h2>Where everything goes</h2><div class="wrap"><table><tr><th>Folder</th><th>What goes there</th></tr>'
A "<tr><td><code>$(Enc $Root)\library\roms\&lt;system&gt;</code></td><td>The games, one folder per system (the table below). Each folder has a _README.txt saying what it takes.</td></tr>"
A "<tr><td><code>$(Enc $Root)\bios</code></td><td>BIOS, firmware and keys, named exactly as in the table and in bios\BIOS-CHECKLIST.txt. RetroArch reads this folder; the other emulators get their copies from it.</td></tr>"
A "<tr><td><code>$(Enc $Root)\saves</code></td><td>Game saves. <code>saves\xbox</code> holds the Xbox hard disk image.</td></tr>"
A "<tr><td><code>$(Enc $Root)\emulators</code></td><td>The emulators. Set up this PC downloads them; you do not put files here.</td></tr></table></div>"
A '<h2>Bringing games in: three ways</h2><ol>'
A "<li><b>Copy them in.</b> Put each system's games in its folder, for example <code>$(Enc $Root)\library\roms\snes\Super Mario World (USA).sfc</code>. Keep arcade set names (<code>sf2.zip</code>) exactly as they are. Multi-disc games: one <code>.m3u</code> file that lists the discs.</li>"
A "<li><b>Import a game pack</b> (a list's games, art and emulator in one folder, docs\24-game-packs.md). Dry run first, then <code>--apply</code>:<pre>python `"$(Enc $repo)\tools\Import-GamePack.py`" --pack `"&lt;packs&gt;\Sega Genesis`" --retrofe `"$(Enc $RetroFE)`" --manifest `"$(Enc $Root)\manifest`" --apply</pre>Use <code>--packs &lt;folder&gt;</code> for every pack in a folder, <code>--repoint</code> to point a list you already have at the pack, <code>--undo</code> to take it back out.</li>"
A "<li><b>Point at a collection on another drive.</b> Nothing is copied: the folders are linked in. Tray icon &gt; <b>Import a folder...</b> (or Tools &gt; Import Games on the cabinet) and pick the folder: one system's games, a folder of system folders, or another frontend's install. From a command line:<pre>powershell -ExecutionPolicy Bypass -File `"$(Enc $repo)\tools\Invoke-FirstRun.ps1`" -RetroFE `"$(Enc $RetroFE)`" -ManifestDir `"$(Enc $Root)\manifest`" -ImportFolder `"&lt;drive&gt;:\Games\snes`" -ImportSystem snes -Apply</pre>The links keep working when a drive changes letter: <code>tools\Update-Storage.ps1</code> repairs them by itself at every start (docs\23-storage-layout.md).</li></ol>"
A '<h2>After adding games</h2>'
A "<p>Make the lists, launchers, art, controls and lights: <b>Set up this PC</b> (tray icon &gt; Set up this PC... &gt; 2. SET IT UP). It is the same as:</p><pre>$(Enc $refresh)</pre><p>Add <code>-NoEmulatorDownloads</code> to skip the emulator downloads. It is safe to run again; your settings stay. Then restart the frontend.</p>"
A '<h2>BIOS</h2>'
A "<p>Put each file in <code>$(Enc $Root)\bios</code> under the name shown. Check them all (each file's MD5 against the standard known-good dumps):</p><pre>powershell -ExecutionPolicy Bypass -File `"$(Enc $repo)\tools\Test-Bios.ps1`" -Root `"$(Enc $Root)`"</pre>"
A "<p>It says per system <b>ready</b>, <b>missing</b> or <b>wrong file</b>, and which lists are affected, and writes <code>manifest\bios-report.json</code>. Then give the standalone emulators their copies:</p><pre>powershell -ExecutionPolicy Bypass -File `"$(Enc $repo)\tools\Set-EmulatorBios.ps1`" -Root `"$(Enc $Root)`" -Apply</pre>"
A '<p>BIOS files are copyrighted: dump them from consoles you own. ArcadeMaster never downloads BIOS or games. Switch keys and firmware, Wii U keys and 3DS keys come from your own console too.</p>'
A '<h2>Every system</h2><div class="wrap"><table><tr><th>System</th><th>Folder</th><th>File types</th><th>Emulator</th><th>BIOS</th><th>Notes</th></tr>'
foreach ($s in ($st.systems | Sort-Object { $_.maker }, { $_.name })) {
  $b = @(foreach ($gid in @($s.bios)) {
      $g = Get-AmBiosGroup $st $gid
      $cls = if ($g.need -eq 'required') { 'need' } else { 'mute' }
      $j = if ($g.rule -eq 'any') { ' or ' } else { ', ' }
      "<span class=`"$cls`">$(Enc $g.need)</span>: $(Enc ((GroupFiles $g) -join $j))"
    })
  $bt = if ($b.Count) { $b -join '<br>' } else { '<span class="none">none</span>' }
  $ext = (@($s.extensions) | ForEach-Object { ".$_" }) -join ' '
  $n = $s.note; if ($s.m3u) { $n = (($n + ' Multi-disc: one .m3u per game.').Trim()) }
  A "<tr><td>$(Enc $s.name)<div class=`"mute`">$(Enc $s.maker)</div></td><td><code>$(Enc $s.folder)</code></td><td>$(Enc $ext)</td><td>$(Enc $s.emulator)</td><td>$bt</td><td>$(Enc $n)<div class=`"mute`">e.g. $(Enc $s.example)</div></td></tr>"
}
A '</table></div></main></body></html>'
Own (Join-Path $Root 'GAMES-AND-BIOS.html') $sb.ToString()

# ---- BIOS from a kit
$kitCopied = 0; $kitHad = 0; $kitBytes = 0L
if ($BiosFrom) {
  if (-not (Test-Path -LiteralPath $BiosFrom)) { throw "no BIOS kit at $BiosFrom" }
  $kmf = Join-Path $BiosFrom 'kit-manifest.json'
  $sizes = @{}; if (Test-Path -LiteralPath $kmf) { foreach ($e in (Get-Content -LiteralPath $kmf -Raw | ConvertFrom-Json).files) { $sizes[($e.path -replace '/', '\').ToLowerInvariant()] = [long]$e.size } }
  foreach ($top in 'bios', 'saves') {
    $src = Join-Path $BiosFrom $top
    if (-not (Test-Path -LiteralPath $src)) { continue }
    $srcFull = (Resolve-Path -LiteralPath $src).Path.TrimEnd('\')
    foreach ($x in @(Get-ChildItem -LiteralPath $srcFull -Recurse -File -Force)) {
      $rel = $top + '\' + $x.FullName.Substring($srcFull.Length + 1)
      $dst = Join-Path $Root $rel
      if (Test-Path -LiteralPath $dst) { $kitHad++; continue }
      New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
      Copy-Item -LiteralPath $x.FullName -Destination $dst
      $want = $sizes[$rel.ToLowerInvariant()]
      if ($want -and (Get-Item -LiteralPath $dst).Length -ne $want) { throw "copy from the kit came out the wrong size: $dst" }
      $kitCopied++; $kitBytes += $x.Length
    }
  }
}

Write-Host ("game staging {0}: {1} systems; {2} folder(s) made, {3} file(s) written, {4} unchanged, {5} left alone" -f $Root, @($st.systems).Count, $dirs, $made, $same, $kept)
if ($BiosFrom) { Write-Host ("BIOS kit {0}: {1} file(s) copied ({2} MB), {3} already there" -f $BiosFrom, $kitCopied, [math]::Round($kitBytes / 1MB, 1), $kitHad) }
Write-Host "guide: $Root\GAMES-AND-BIOS.html"
