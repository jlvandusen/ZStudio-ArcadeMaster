# Deleting folders that may hold folder links (junctions / symbolic links), without ever touching what a link points to.
#
# Windows PowerShell 5.1's `Remove-Item -Recurse` can walk THROUGH a junction and delete the files it points to, and
# `Get-ChildItem -Recurse` can enumerate through one too. ArcadeMaster links other programs' folders into its own tree
# (Move-OffRetroBat: a user's RetroBat emulators, BIOS, saves and games; New-MenuHeroArt: theme art), so a plain
# recursive delete of one of our folders could delete a user's games. James's rule: never delete game data.
#
# Dot-source this file, then:  Remove-AmTree <path>
#   - a link (the path itself or anything inside it) is removed as a link: its target is left as it is;
#   - every other file and folder is deleted (read-only ones too);
#   - a path that does not exist is fine (nothing to do).
function Remove-AmTree([Parameter(Mandatory)][string]$Path) {
  if (-not (Test-Path -LiteralPath $Path)) { return }
  $rp = [IO.FileAttributes]::ReparsePoint
  $attr = [IO.File]::GetAttributes($Path)
  if ($attr -band $rp) {
    # the path itself is a link: remove the link only
    if ($attr -band [IO.FileAttributes]::Directory) { [IO.Directory]::Delete($Path, $false) } else { [IO.File]::Delete($Path) }
    return
  }
  if (-not ($attr -band [IO.FileAttributes]::Directory)) {
    [IO.File]::SetAttributes($Path, [IO.FileAttributes]::Normal); [IO.File]::Delete($Path); return
  }
  foreach ($e in [IO.Directory]::GetFileSystemEntries($Path)) {
    $a = [IO.File]::GetAttributes($e)
    if ($a -band $rp) {
      if ($a -band [IO.FileAttributes]::Directory) { [IO.Directory]::Delete($e, $false) } else { [IO.File]::Delete($e) }
    } elseif ($a -band [IO.FileAttributes]::Directory) {
      Remove-AmTree $e
    } else {
      if ($a -band [IO.FileAttributes]::ReadOnly) { [IO.File]::SetAttributes($e, [IO.FileAttributes]::Normal) }
      [IO.File]::Delete($e)
    }
  }
  if ([IO.File]::GetAttributes($Path) -band [IO.FileAttributes]::ReadOnly) { [IO.File]::SetAttributes($Path, [IO.FileAttributes]::Directory) }
  [IO.Directory]::Delete($Path, $false)
}
