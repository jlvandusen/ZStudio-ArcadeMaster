<#
.SYNOPSIS
  Tools > Help: a full-screen Help page in the tool-screen style, read from the Markdown pages in docs\wiki.
    list page   one card per topic this cabinet can use (no light-gun help without a gun ...), plus CLOSE HELP
    topic page  the topic's sections as cards, its bullets inside
  Content: docs\wiki\Help-<Topic>.md (format in tools\lib\AmHelp.ps1). Which topics show: tools\lib\AmHelp.ps1, from
  manifest\cabinet.json like the Tools menu; without it every topic shows.

  Moving around (every way out always works):
    stick / wheel / d-pad / arrows   move between topics; on a topic page left / right = previous / next topic
    any button, Enter, P1 button 1   open the topic; on a topic page back to the list
    Esc, Backspace, P1 button 2      back to the list; on the list close Help
    touch / mouse                    tap a topic, tap CLOSE HELP; on a topic page the buttons along the bottom
    F8                               closes at once; no input for -IdleCloseSec closes it too
  -Topic <id>                      opens on that topic; Esc / Back then closes Help (back to the game list)
  Started by Show-ToolScreen.ps1 -Tool Help (the Tools menu item), or on its own.
.EXAMPLE
  tools\Show-HelpScreen.ps1 -HelpDir tools\tests\help-fixtures -RenderDir $env:TEMP\help-png -RenderSize 1280x720
  Draws the list and every topic page to PNG files and exits: no window, nothing on screen.
#>
param(
  [string]$RetroFE,
  [string]$ManifestDir = 'D:\ArcadeMaster\manifest',
  # the Help pages; defaults to <repo>\docs\wiki
  [string]$HelpDir = (Join-Path (Split-Path $PSScriptRoot) 'docs\wiki'),
  # stand in for the cabinet's hardware (e.g. -Have wheel,touch); -ShowAll lists every topic
  [string[]]$Have,
  [switch]$ShowAll,
  # display to cover: -1 = the one RetroFE's screenNum0 points at
  [int]$Screen = -1,
  [int]$IdleCloseSec = 300,
  # draw to PNG files instead of opening a window
  [string]$RenderDir,
  [string]$RenderSize = '1920x1080',
  [int]$RenderSelect = 0,
  # open straight on one topic (its id: Controls-Nintendo, the Help-<id>.md name). AmPanel's game menu passes the
  # highlighted game's system's controls page (tools/New-ControlsHelp.py --topic-of); Back then closes Help at once
  [string]$Topic
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmVisual.ps1')
. (Join-Path $PSScriptRoot 'lib\AmHelp.ps1')
Add-Type -AssemblyName System.Windows.Forms
$amWinSrc = @'
using System; using System.Runtime.InteropServices;
public static class AmWin {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  public static void DoubleBuffer(System.Windows.Forms.Control c) {
    typeof(System.Windows.Forms.Control).GetProperty("DoubleBuffered", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).SetValue(c, true, null);
  }
}
public class AmFeed {
  public readonly System.Collections.Concurrent.ConcurrentQueue<string> Lines = new System.Collections.Concurrent.ConcurrentQueue<string>();
  public void Attach(System.Diagnostics.Process p) {
    p.OutputDataReceived += (s, e) => { if (e.Data != null) Lines.Enqueue(e.Data); };
    p.ErrorDataReceived += (s, e) => { if (e.Data != null) Lines.Enqueue("!ERR " + e.Data); };
  }
}
'@
# the same source as Show-ToolScreen's, so both share one cached DLL
. (Join-Path $PSScriptRoot 'lib\AmTypeCache.ps1'); Add-AmCachedType -Source $amWinSrc -References System.Windows.Forms, System.Drawing -ProbeType AmWin

$render = [bool]$RenderDir
if ($render) {
  if ($RenderSize -notmatch '^(\d+)x(\d+)$') { throw "-RenderSize wants WIDTHxHEIGHT, e.g. 1920x1080" }
  $SW = [float]$Matches[1]; $SH = [float]$Matches[2]; $SB = New-Object Drawing.Rectangle 0, 0, ([int]$SW), ([int]$SH)
} else {
  [void][AmWin]::SetProcessDPIAware()
  if ($Screen -lt 0) {
    $m = if ($RetroFE -and (Test-Path -LiteralPath (Join-Path $RetroFE 'settings.conf'))) { Select-String -Path (Join-Path $RetroFE 'settings.conf') -Pattern '^\s*screenNum0\s*=\s*(\d+)' -ErrorAction SilentlyContinue | Select-Object -Last 1 }
    $Screen = if ($m) { [int]$m.Matches[0].Groups[1].Value } else { 0 }
  }
  $screens = [Windows.Forms.Screen]::AllScreens
  $scr = if ($Screen -lt $screens.Count) { $screens[$Screen] } else { [Windows.Forms.Screen]::PrimaryScreen }
  $SB = $scr.Bounds; $SW = [float]$SB.Width; $SH = [float]$SB.Height
}

function F([string]$family, [double]$div, [Drawing.FontStyle]$style = 'Regular') { New-Object Drawing.Font($family, [float][Math]::Max(10, $SH / $div), $style, [Drawing.GraphicsUnit]::Pixel) }
$fnt = @{ sub = F 'Segoe UI Semibold' 40; title = F 'Segoe UI Black' 30; small = F 'Segoe UI' 44; label = F 'Segoe UI Semibold' 46; chip = F 'Segoe UI Semibold' 56
  foot = F 'Segoe UI Semibold' 30; btn = F 'Segoe UI Black' 34; head = F 'Segoe UI Black' 32; head2 = F 'Segoe UI Black' 37; head3 = F 'Segoe UI Black' 43 }
# bullet text: the largest of these that fits every card of the topic
$bulletFonts = @(foreach ($d in 28, 31, 35, 40, 46, 52) { F 'Segoe UI' $d })
$minBullet = $bulletFonts[3].Size - 0.01      # smaller than this: the topic gets two screens
$ffTitle = New-Object Drawing.FontFamily 'Segoe UI Black'
function Rect([double]$x, [double]$y, [double]$w, [double]$h) { New-Object Drawing.RectangleF([float]$x, [float]$y, [float]$w, [float]$h) }
function Brush($c) { New-Object Drawing.SolidBrush $c }
function Fit-Font($g, [string]$s, $fonts, [float]$maxW) { foreach ($f in $fonts) { if ($g.MeasureString($s, $f).Width -le $maxW) { return $f } }; return $fonts[-1] }
$pad = $SW * 0.04
$accent = [AmPal]::Green
$topicColors = @([AmPal]::Cyan, [AmPal]::Magenta, [AmPal]::Amber, [AmPal]::Violet, [AmPal]::Green, [AmPal]::Hex('9be7ff'))
$areaY = $SH * 0.2; $areaH = $SH * 0.65

# ---------------- model ----------------
$topics = @(Get-AmHelpTopics -Dir $HelpDir -ManifestDir $ManifestDir -Have $Have -ShowAll:$ShowAll)
$S = @{ page = 'list'; idx = 0; screen = 0; scroll = 0; shownAt = Get-Date; lastInput = Get-Date; dirX = 0; dirY = 0; moveAt = [datetime]::MinValue
  rest = @{}; joy = $null; joyAt = [datetime]::MinValue; rawPrev = [long]-1; stable = [long]0; prevButtons = [long]0; lastPoll = [long]0; noisy = [long]0; flips = @{}; downAt = @{}; closing = $false }
$nItems = $topics.Count + 1          # the topics + CLOSE HELP
$S.paintAt = Get-Date

# ---------------- painting ----------------
function Paint-Header($g, [string]$title, [string]$icon, $color, [string]$right) {
  [AmDraw]::Text($g, 'ARCADEMASTER HELP', $fnt.sub, [AmPal]::Magenta, (Rect ($pad + $SH * 0.14) ($SH * 0.03) ($SW * 0.6) ($SH * 0.035)), 'Near', 'Center')
  if ($right) { [AmDraw]::Text($g, $right, $fnt.sub, [AmPal]::Dim, (Rect ($SW * 0.5) ($SH * 0.03) ($SW * 0.5 - $pad) ($SH * 0.035)), 'Far', 'Center') }
  [AmDraw]::Icon($g, $icon, (Rect $pad ($SH * 0.035) ($SH * 0.115) ($SH * 0.115)), $color, 0)
  # the neon title, smaller when a long topic name would run off the screen
  $tw = $SW - 2 * $pad - $SH * 0.135; $px = [float]($SH / 11.5)
  $probe = New-Object Drawing.Font($ffTitle, $px, [Drawing.FontStyle]::Italic, [Drawing.GraphicsUnit]::Pixel); $w = $g.MeasureString($title, $probe).Width; $probe.Dispose()
  if ($w -gt $tw) { $px = [float]($px * $tw / $w * 0.97) }
  [AmDraw]::Neon($g, $title, $ffTitle, [Drawing.FontStyle]::Italic, $px, [AmPal]::Cyan, (Rect ($pad + $SH * 0.135) ($SH * 0.06) $tw ($SH * 0.1)), 'Near')
  $g.FillRectangle((Brush ([AmPal]::A([AmPal]::Magenta, 220))), (Rect $pad ($SH * 0.172) ($SW - 2 * $pad) ([Math]::Max(2, $SH / 360))))
}

# list grid: 3 columns, 4 rows on screen, scrolled so the selected card stays in view
function Get-ListRects {
  $cols = 3; $rowsVis = 4; $gap = $SW * 0.012
  $cw = ($SW - 2 * $pad - ($cols - 1) * $gap) / $cols; $ch = ($areaH - ($rowsVis - 1) * $gap) / $rowsVis
  $rows = [Math]::Ceiling($nItems / $cols); $selRow = [Math]::Floor($S.idx / $cols)
  if ($selRow -lt $S.scroll) { $S.scroll = $selRow }
  if ($selRow -ge $S.scroll + $rowsVis) { $S.scroll = $selRow - $rowsVis + 1 }
  $S.scroll = [Math]::Max(0, [Math]::Min($S.scroll, $rows - $rowsVis))
  for ($i = $S.scroll * $cols; $i -lt [Math]::Min($nItems, ($S.scroll + $rowsVis) * $cols); $i++) {
    $r = [Math]::Floor($i / $cols) - $S.scroll
    @{ i = $i; rect = (Rect ($pad + ($i % $cols) * ($cw + $gap)) ($areaY + $r * ($ch + $gap)) $cw $ch) }
  }
}
function Paint-List($g) {
  if (-not $topics.Count) {
    [AmDraw]::Text($g, "No help pages found in $HelpDir", $fnt.label, [AmPal]::Amber, (Rect $pad ($areaY + $areaH * 0.4) ($SW - 2 * $pad) ($SH * 0.08)), 'Center', 'Center')
  }
  foreach ($c in @(Get-ListRects)) {
    $i = $c.i; $r = $c.rect; $sel = $i -eq $S.idx; $close = $i -ge $topics.Count
    $col = if ($close) { [AmPal]::Red } else { $topicColors[$i % $topicColors.Count] }
    if ($sel) { $r = [Drawing.RectangleF]::Inflate($r, $SH * 0.004, $SH * 0.004) }
    [AmDraw]::Card($g, $r, $(if ($sel) { $col } else { [AmPal]::Faint }), $r.Height * 0.14, $sel)
    $ic = $r.Height * 0.5; $ir = Rect ($r.X + $r.Height * 0.2) ($r.Y + ($r.Height - $ic) / 2) $ic $ic
    if ($close) { [AmDraw]::Check($g, $ir, 3, 0) } else { [AmDraw]::Icon($g, $topics[$i].icon, $ir, $(if ($sel) { $col } else { [AmPal]::A($col, 170) }), 0) }
    $tx = $ir.Right + $r.Height * 0.2; $tw = $r.Right - $tx - $r.Height * 0.12
    $title = if ($close) { 'CLOSE HELP' } else { $topics[$i].title.ToUpper() }
    $sub = if ($close) { 'Back to the Tools menu' } else { (@($topics[$i].sections | ForEach-Object { $_.heading }) -join '  -  ') }
    [AmDraw]::Text($g, $title, (Fit-Font $g $title @($fnt.title, $fnt.head, $fnt.label, $fnt.chip) $tw), $(if ($sel) { [AmPal]::Text } else { [AmPal]::A([AmPal]::Text, 200) }), (Rect $tx ($r.Y + $r.Height * 0.1) $tw ($r.Height * 0.36)), 'Near', 'Center')
    [AmDraw]::Text($g, $sub, $fnt.small, $(if ($sel) { $col } else { [AmPal]::Dim }), (Rect $tx ($r.Y + $r.Height * 0.48) $tw ($r.Height * 0.44)), 'Near', 'Near')
  }
  # a scroll mark when there are more cards than fit
  $rows = [Math]::Ceiling($nItems / 3)
  if ($rows -gt 4) {
    $bx = $SW - $pad * 0.5; $g.FillRectangle((Brush ([AmPal]::A([AmPal]::Faint, 160))), (Rect $bx $areaY ($SH * 0.006) $areaH))
    $g.FillRectangle((Brush ([AmPal]::A($accent, 220))), (Rect $bx ($areaY + $areaH * $S.scroll / $rows) ($SH * 0.006) ($areaH * 4 / $rows)))
  }
}

# topic screens: the sections as cards in 1-3 columns, the bullets in the largest font that fits every card. A topic
# that would need a font smaller than $minBullet to fit on one screen is split over two (PAGE 1 OF 2).
function Get-SectionRects([int]$n) {
  $cols = if ($n -le 3) { [Math]::Max(1, $n) } elseif ($n -eq 4) { 2 } else { 3 }; $rows = [Math]::Ceiling($n / $cols); $gap = $SW * 0.012
  $cw = ($SW - 2 * $pad - ($cols - 1) * $gap) / $cols; $ch = ($areaH - ($rows - 1) * $gap) / $rows
  for ($i = 0; $i -lt $n; $i++) { Rect ($pad + ($i % $cols) * ($cw + $gap)) ($areaY + [Math]::Floor($i / $cols) * ($ch + $gap)) $cw $ch }
}
function Get-CardInner($r) { $m = $SH * 0.022; @{ head = (Rect ($r.X + $m) ($r.Y + $m * 0.7) ($r.Width - 2 * $m) ($SH * 0.05)); body = (Rect ($r.X + $m) ($r.Y + $m * 0.7 + $SH * 0.065) ($r.Width - 2 * $m) ($r.Height - $m * 1.5 - $SH * 0.065)) } }
# the largest bullet font with which these sections fit their cards, or $null
function Get-FitFont($g, $secs) {
  $rects = @(Get-SectionRects @($secs).Count)
  foreach ($f in $bulletFonts) {
    $ok = $true
    for ($i = 0; $i -lt $rects.Count -and $ok; $i++) {
      $in = Get-CardInner $rects[$i]; $dot = $f.Size * 1.1; $need = 0
      foreach ($b in $secs[$i].bullets) { $need += $g.MeasureString($b, $f, [int]($in.body.Width - $dot)).Height + $f.Size * 0.35 }
      if ($need -gt $in.body.Height) { $ok = $false }
    }
    if ($ok) { return $f }
  }
  return $null
}
function Get-Screens($g) {
  $list = New-Object Collections.ArrayList
  for ($t = 0; $t -lt $topics.Count; $t++) {
    $secs = @($topics[$t].sections); $n = $secs.Count; $chunks = New-Object Collections.ArrayList
    $f = Get-FitFont $g $secs
    if ($n -lt 2 -or ($f -and $f.Size -ge $minBullet)) { [void]$chunks.Add(@(0..($n - 1))) }
    else { $h = [int][Math]::Ceiling($n / 2); [void]$chunks.Add(@(0..($h - 1))); [void]$chunks.Add(@($h..($n - 1))) }
    $k = 0
    foreach ($c in $chunks) {
      $cs = @($c | ForEach-Object { $secs[$_] }); $cf = Get-FitFont $g $cs; if (-not $cf) { $cf = $bulletFonts[-1] }
      $k++; [void]$list.Add(@{ topic = $t; secs = $cs; font = $cf; page = $k; pages = $chunks.Count })
    }
  }
  return $list
}
function Paint-Topic($g) {
  $sc = $screens[$S.screen]; $col = $topicColors[$sc.topic % $topicColors.Count]
  $rects = @(Get-SectionRects $sc.secs.Count); $f = $sc.font
  # one heading size for every card on the screen: the largest that fits the longest heading
  $hf = $fnt.head; if ($rects.Count) { $hw = (Get-CardInner $rects[0]).head.Width
    foreach ($sec in $sc.secs) { $c = Fit-Font $g $sec.heading.ToUpper() @($fnt.head, $fnt.head2, $fnt.head3, $fnt.chip) $hw; if ($c.Size -lt $hf.Size) { $hf = $c } } }
  $sf = New-Object Drawing.StringFormat; $sf.Trimming = 'EllipsisWord'
  for ($i = 0; $i -lt $rects.Count; $i++) {
    $r = $rects[$i]; $sec = $sc.secs[$i]; $in = Get-CardInner $r
    [AmDraw]::Card($g, $r, [AmPal]::A($col, 150), $SH * 0.018, $false)
    [AmDraw]::Text($g, $sec.heading.ToUpper(), $hf, $col, $in.head, 'Near', 'Center')
    $g.FillRectangle((Brush ([AmPal]::A($col, 110))), (Rect $in.head.X ($in.head.Bottom + $SH * 0.006) $in.head.Width ([Math]::Max(2, $SH / 400))))
    $y = $in.body.Y; $dot = $f.Size * 1.1
    foreach ($b in $sec.bullets) {
      $bh = $g.MeasureString($b, $f, [int]($in.body.Width - $dot)).Height
      $bh = [Math]::Min($bh, $in.body.Bottom - $y); if ($bh -lt $f.Size) { break }
      $d = $f.Size * 0.32; $g.FillEllipse((Brush $col), (Rect ($in.body.X + $d * 0.3) ($y + $f.Size * 0.62 - $d / 2) $d $d))
      $g.DrawString($b, $f, (Brush ([AmPal]::Text)), (Rect ($in.body.X + $dot) $y ($in.body.Width - $dot) $bh), $sf)
      $y += $bh + $f.Size * 0.35
    }
  }
}
$topicButtons = @(@{ label = '< PREVIOUS'; act = 'prev' }, @{ label = 'ALL TOPICS'; act = 'list' }, @{ label = 'NEXT >'; act = 'next' }, @{ label = 'CLOSE'; act = 'close' })
function Get-ButtonRects {
  $n = $topicButtons.Count; $gap = $SW * 0.015; $bw = [Math]::Min($SW * 0.18, ($SW - 2 * $pad - ($n - 1) * $gap) / $n); $bh = $SH * 0.075
  $x0 = ($SW - ($n * $bw + ($n - 1) * $gap)) / 2
  for ($i = 0; $i -lt $n; $i++) { Rect ($x0 + $i * ($bw + $gap)) ($SH * 0.875) $bw $bh }
}
function Paint-Footer($g) {
  $hint = Rect $pad ($SH * 0.955) ($SW - 2 * $pad) ($SH * 0.035)
  if ($S.page -eq 'list') {
    [AmDraw]::Text($g, 'MOVE TO PICK A TOPIC   -   PRESS A BUTTON OR TAP TO OPEN   -   BACK TO CLOSE', $fnt.foot, [AmPal]::Amber, (Rect $pad ($SH * 0.875) ($SW - 2 * $pad) ($SH * 0.075)), 'Center', 'Center')
    $txt = if ($topics.Count -eq 1) { '1 topic for this cabinet' } else { "$($topics.Count) topics for this cabinet" }
  } else {
    $rects = @(Get-ButtonRects)
    for ($i = 0; $i -lt $rects.Count; $i++) {
      $c = @([AmPal]::Cyan, [AmPal]::Amber, [AmPal]::Cyan, [AmPal]::Red)[$i]
      [AmDraw]::Card($g, $rects[$i], $c, $rects[$i].Height * 0.3, $false); [AmDraw]::Text($g, $topicButtons[$i].label, (Fit-Font $g $topicButtons[$i].label @($fnt.btn, $fnt.label, $fnt.chip) ($rects[$i].Width * 0.92)), $c, $rects[$i], 'Center', 'Center')
    }
    $txt = if ($S.direct) { 'STICK LEFT / RIGHT: PREVIOUS / NEXT TOPIC   -   A BUTTON: ALL TOPICS   -   BACK: BACK TO THE GAMES' } else { 'STICK LEFT / RIGHT: PREVIOUS / NEXT TOPIC   -   A BUTTON OR BACK: ALL TOPICS' }
  }
  $left = $IdleCloseSec - ((Get-Date) - $S.lastInput).TotalSeconds
  if (-not $render -and $left -lt 20) { $txt = "Nothing pressed for a while: Help closes in $([Math]::Max(0, [int][Math]::Ceiling($left))) s" }
  [AmDraw]::Text($g, $txt, $fnt.chip, [AmPal]::Dim, $hint, 'Center', 'Center')
}
function Paint-All($g) {
  [AmDraw]::Hq($g); $g.Clear([AmPal]::Bg)
  $gp = New-Object Drawing.Drawing2D.GraphicsPath; $gp.AddEllipse((Rect (-$SW * 0.2) (-$SH * 0.6) ($SW * 0.9) ($SH * 1.2)))
  $pb = New-Object Drawing.Drawing2D.PathGradientBrush $gp; $pb.CenterColor = [AmPal]::A($accent, 28); $pb.SurroundColors = @([AmPal]::A($accent, 0)); $g.FillPath($pb, $gp)
  if ($S.page -eq 'topic' -and $screens.Count) {
    $sc = $screens[$S.screen]; $t = $topics[$sc.topic]
    $where = "TOPIC {0} OF {1}" -f ($sc.topic + 1), $topics.Count; if ($sc.pages -gt 1) { $where += "  -  PAGE {0} OF {1}" -f $sc.page, $sc.pages }
    Paint-Header $g $t.title.ToUpper() $t.icon $topicColors[$sc.topic % $topicColors.Count] $where
    Paint-Topic $g
  } else {
    Paint-Header $g 'HELP' 'help' $accent ''
    Paint-List $g
  }
  Paint-Footer $g
}

# the topic screens, measured once
$mBmp = New-Object Drawing.Bitmap 8, 8; $mG = [Drawing.Graphics]::FromImage($mBmp); [AmDraw]::Hq($mG)
$screens = @(Get-Screens $mG); $mG.Dispose(); $mBmp.Dispose()

# -Topic: start on that topic's first screen (an unknown id, or a topic this cabinet does not list: the list as usual)
$S.direct = $false
if ($Topic) {
  for ($t = 0; $t -lt $topics.Count; $t++) {
    if ($topics[$t].id -eq $Topic) {
      $S.idx = $t; $S.page = 'topic'; $S.direct = $true
      for ($i = 0; $i -lt $screens.Count; $i++) { if ($screens[$i].topic -eq $t) { $S.screen = $i; break } }
      break
    }
  }
}

# ---------------- render to files ----------------
if ($render) {
  New-Item -ItemType Directory -Force $RenderDir | Out-Null
  $out = @()
  $save = { param([string]$name)
    $bmp = New-Object Drawing.Bitmap ([int]$SW), ([int]$SH); $g = [Drawing.Graphics]::FromImage($bmp)
    try { Paint-All $g } finally { $g.Dispose() }
    $p = Join-Path $RenderDir $name; $bmp.Save($p, [Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose(); $p }
  if ($S.direct) { $out += & $save ("help-start-{0}.png" -f $Topic); $S.page = 'list' }
  $S.idx = [Math]::Max(0, [Math]::Min($nItems - 1, $RenderSelect)); $out += & $save 'help-list.png'
  for ($i = 0; $i -lt $screens.Count; $i++) { $S.page = 'topic'; $S.screen = $i; $sc = $screens[$i]
    $out += & $save ("help-topic-{0}{1}.png" -f $topics[$sc.topic].id, $(if ($sc.pages -gt 1) { "-page$($sc.page)" })) }
  $out | ForEach-Object { Write-Host $_ }
  return
}

# ---------------- actions ----------------
# an error in a handler is logged, never shown as a dialog: a dialog would keep the page from closing
function Write-HelpError($er) { try { [IO.File]::AppendAllText((Join-Path $env:TEMP 'am-toolscreen-errors.txt'), "$(Get-Date -f s) Help: $($er.Exception.Message) @ $($er.InvocationInfo.ScriptLineNumber)`r`n") } catch { } }
function Close-Help([string]$why) {
  if ($S.closing) { return }; $S.closing = $true; $timer.Stop()
  try { [IO.File]::AppendAllText((Join-Path $env:TEMP 'am-toolscreen.log'), ("{0:s} Help closed: {1} ({2:0}s)`r`n" -f (Get-Date), $why, ((Get-Date) - $S.shownAt).TotalSeconds)) } catch { }
  $form.Close()
}
function Open-Selected {
  if ($S.idx -ge $topics.Count) { Close-Help 'CLOSE HELP'; return }
  for ($i = 0; $i -lt $screens.Count; $i++) { if ($screens[$i].topic -eq $S.idx) { $S.screen = $i; break } }
  $S.page = 'topic'
}
function Show-List { $S.idx = $screens[$S.screen].topic; $S.page = 'list'; $S.direct = $false }
# previous / next screen: the next page of a split topic, then the next topic (round)
function Step-Topic([int]$d) { if ($screens.Count) { $S.screen = ($S.screen + $d + $screens.Count) % $screens.Count } }
# one move: dx = -1 / +1 (left / right, also the wheel), dy = -1 / +1 (up / down)
function Move-Sel([int]$dx, [int]$dy) {
  if ($S.page -eq 'topic') { if ($dx) { Step-Topic $dx } elseif ($dy) { Step-Topic $dy }; return }
  if ($dx) { $S.idx = ($S.idx + $dx + $nItems) % $nItems }
  elseif ($dy) { $j = $S.idx + 3 * $dy; if ($j -ge 0 -and $j -lt $nItems) { $S.idx = $j } elseif ($dy -gt 0) { $S.idx = $nItems - 1 } else { $S.idx = [Math]::Min($S.idx, 0) } }
}
function Do-Choose { if ($S.page -eq 'list') { Open-Selected } else { Show-List } }
function Do-Back { if ($S.page -eq 'list' -or $S.direct) { Close-Help 'back' } else { Show-List } }
function Get-LiveJoys {
  if (((Get-Date) - $S.joyAt).TotalSeconds -gt 3) { $S.joy = [AmJoyLive]::List(); $S.joyAt = Get-Date } else { foreach ($d in $S.joy) { [void][AmJoyLive]::Read($d) } }
  return $S.joy
}

# ---------------- window ----------------
$form = New-Object Windows.Forms.Form
$form.FormBorderStyle = 'None'; $form.StartPosition = 'Manual'; $form.Bounds = $SB; $form.TopMost = $true
$form.BackColor = [AmPal]::Bg; $form.KeyPreview = $true; $form.ShowInTaskbar = $false; $form.Text = 'ArcadeMaster Help'
[AmWin]::DoubleBuffer($form)
$form.Add_Paint({ param($sender_, $e) try { Paint-All $e.Graphics } catch { try { [IO.File]::AppendAllText((Join-Path $env:TEMP 'am-toolscreen-errors.txt'), "$(Get-Date -f s) Help paint: $($_.Exception.Message) @ $($_.InvocationInfo.ScriptLineNumber)`r`n") } catch { } } })

$timer = New-Object Windows.Forms.Timer; $timer.Interval = 33
$timer.Add_Tick({ try {
  $now = Get-Date; $changed = $false
  if (($now - $S.lastInput).TotalSeconds -gt $IdleCloseSec) { Close-Help 'no input'; return }
  # stick / wheel / hat, relative to where each axis rested when first seen (pedals rest at an end and are left out)
  $dx = 0; $dy = 0
  foreach ($d in @(Get-LiveJoys)) {
    foreach ($a in 0, 1) {
      $k = "$($d.Id)/$a"; if (-not $S.rest.ContainsKey($k)) { $S.rest[$k] = $d.Axis[$a] }
      if ($a -ge $d.Axes -or [Math]::Abs($S.rest[$k]) -ge 0.5) { continue }
      $v = $d.Axis[$a] - $S.rest[$k]; $dir = if ($v -gt 0.35) { 1 } elseif ($v -lt -0.35) { -1 } else { 0 }
      if ($a -eq 0 -and $dir) { $dx = $dir } elseif ($a -eq 1 -and $dir) { $dy = $dir }
    }
    if ($d.Pov -ge 0) { $p = $d.Pov
      if ($p -ge 4500 -and $p -le 13500) { $dx = 1 } elseif ($p -ge 22500 -and $p -le 31500) { $dx = -1 }
      elseif ($p -le 4500 -or $p -ge 31500) { $dy = -1 } elseif ($p -ge 13500 -and $p -le 22500) { $dy = 1 } }
  }
  if (($dx -or $dy) -and ($dx -ne $S.dirX -or $dy -ne $S.dirY -or ($now - $S.moveAt).TotalMilliseconds -gt 450)) { Move-Sel $dx $(if ($dx) { 0 } else { $dy }); $S.moveAt = $now; $S.lastInput = $now; $changed = $true }
  $S.dirX = $dx; $S.dirY = $dy
  # buttons: a short press-and-release that started after Help opened (the press that opened it does not count);
  # chattering buttons (4 flips in 2 s) and latching ones (an H-shifter in gear) never count
  $raw = [AmJoyLive]::AnyButtons(); if ($raw -eq $S.rawPrev) { $S.stable = $raw }; $S.rawPrev = $raw
  $btn = [long]$S.stable; $flip = $btn -bxor $S.prevButtons
  if ($flip) { for ($b = 0; $b -lt 32; $b++) { if ($flip -band ([long]1 -shl $b)) {
    $q = $S.flips[$b]; if (-not $q) { $q = New-Object Collections.Generic.Queue[datetime]; $S.flips[$b] = $q }
    $q.Enqueue($now); while ($q.Count -and ($now - $q.Peek()).TotalSeconds -gt 2) { [void]$q.Dequeue() }
    if ($q.Count -ge 4) { $S.noisy = $S.noisy -bor ([long]1 -shl $b) } } } }
  $S.prevButtons = $btn
  for ($b = 0; $b -lt 32; $b++) { $bit = [long]1 -shl $b; if (($btn -band $bit) -and -not ($S.lastPoll -band $bit)) { $S.downAt[$b] = $now } }
  $released = $S.lastPoll -band (-bnot $btn) -band (-bnot $S.noisy)
  for ($b = 0; $b -lt 32 -and $released; $b++) { $bit = [long]1 -shl $b
    if (($released -band $bit) -and $S.downAt[$b] -and $S.downAt[$b] -ge $S.shownAt -and ($now - $S.downAt[$b]).TotalSeconds -lt 1.5) { $S.lastInput = $now; Do-Choose; $changed = $true; break } }
  $S.lastPoll = $btn
  if ($S.closing) { return }
  # repaint on a change, and a few times a second for the glow and the idle countdown
  if ($changed -or ($now - $S.paintAt).TotalMilliseconds -gt 120) { $S.paintAt = $now; $form.Invalidate() }
  } catch { Write-HelpError $_ }
})
$form.Add_KeyDown({ param($sender_, $e) try {
  $k = "$($e.KeyCode)"
  if ($k -eq 'F8') { Close-Help 'F8'; return }
  if (((Get-Date) - $S.shownAt).TotalMilliseconds -lt 400) { return }   # the key that opened Help, still repeating
  $S.lastInput = Get-Date
  # the panel's buttons work like Enter / Esc: P1 button 1 (LCtrl) and P1 Start (1) choose, P1 button 2 (LAlt) goes back
  if ($k -in 'ControlKey', 'LControlKey', 'D1', 'Return', 'Space') { Do-Choose }
  elseif ($k -in 'Menu', 'LMenu', 'Escape', 'Back') { $e.Handled = $true; $e.SuppressKeyPress = $true; Do-Back }
  elseif ($k -eq 'Left') { Move-Sel -1 0 } elseif ($k -eq 'Right') { Move-Sel 1 0 }
  elseif ($k -eq 'Up') { Move-Sel 0 -1 } elseif ($k -eq 'Down') { Move-Sel 0 1 }
  elseif ($k -in 'PageUp', 'Z') { if ($S.page -eq 'topic') { Step-Topic -1 } } elseif ($k -in 'PageDown', 'X') { if ($S.page -eq 'topic') { Step-Topic 1 } }
  if (-not $S.closing) { $form.Invalidate() }
  } catch { Write-HelpError $_ }
})
$form.Add_MouseDown({ param($sender_, $e) try {
  $S.lastInput = Get-Date; $pt = New-Object Drawing.PointF ([float]$e.X), ([float]$e.Y)
  if ($S.page -eq 'list') {
    foreach ($c in @(Get-ListRects)) { if ($c.rect.Contains($pt)) { $S.idx = $c.i; Open-Selected; break } }
  } else {
    $rects = @(Get-ButtonRects)
    for ($i = 0; $i -lt $rects.Count; $i++) { if ($rects[$i].Contains($pt)) { switch ($topicButtons[$i].act) { 'prev' { Step-Topic -1 } 'next' { Step-Topic 1 } 'list' { Show-List } 'close' { Close-Help 'tap CLOSE' } }; break } }
  }
  if (-not $S.closing) { $form.Invalidate() }
  } catch { Write-HelpError $_ }
})
$form.Add_Shown({ $form.Activate(); [void][AmWin]::SetForegroundWindow($form.Handle); $S.shownAt = Get-Date; $S.lastInput = Get-Date; $timer.Start() })
[void]$form.ShowDialog()
$form.Dispose()
