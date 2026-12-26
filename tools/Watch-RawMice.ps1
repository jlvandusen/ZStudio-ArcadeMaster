<#
.SYNOPSIS
  Listens to every mouse-type device for a few seconds and says which ones sent anything: moves, button presses,
  absolute (gun) positions. Light guns (AimTrak, GUN4IR, Sinden ...) are mice to Windows, and TeknoParrot's RawInput
  games read them exactly this way, matched by the device path printed here. Read-only.
  2P stand-up, 2026-12-06: House of the Dead 4 took no gun input although its profile named both AimTraks at their
  right device paths; this tells "the gun sends nothing" apart from "the game does not read it".
.EXAMPLE
  tools\Watch-RawMice.ps1 -Seconds 20      # then aim and pull the trigger on each gun
#>
param([int]$Seconds = 20)
Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Collections.Generic; using System.Windows.Forms;
public class AmRawMice : NativeWindow {
  [StructLayout(LayoutKind.Sequential)] struct RID { public ushort page, usage; public uint flags; public IntPtr hwnd; }
  [DllImport("user32.dll", SetLastError = true)] static extern bool RegisterRawInputDevices(RID[] r, uint n, uint s);
  [DllImport("user32.dll")] static extern uint GetRawInputData(IntPtr h, uint c, byte[] d, ref uint s, uint hs);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern uint GetRawInputDeviceInfo(IntPtr h, uint c, System.Text.StringBuilder d, ref uint s);
  public Dictionary<string, int[]> Seen = new Dictionary<string, int[]>();
  public bool Ok;
  public AmRawMice() {
    CreateHandle(new CreateParams());
    // usage page 1 / usage 2 = mice; RIDEV_INPUTSINK (0x100): heard while another window (the game) is in front
    var r = new RID[] { new RID { page = 1, usage = 2, flags = 0x100, hwnd = Handle } };
    Ok = RegisterRawInputDevices(r, 1, (uint)Marshal.SizeOf(typeof(RID)));
  }
  protected override void WndProc(ref Message m) {
    if (m.Msg == 0xFF) {   // WM_INPUT
      uint sz = 0, hs = (uint)(8 + 2 * IntPtr.Size);
      GetRawInputData(m.LParam, 0x10000003, null, ref sz, hs);
      var b = new byte[sz]; GetRawInputData(m.LParam, 0x10000003, b, ref sz, hs);
      IntPtr dev = IntPtr.Size == 8 ? (IntPtr)BitConverter.ToInt64(b, 8) : (IntPtr)BitConverter.ToInt32(b, 8);
      uint z = 0; GetRawInputDeviceInfo(dev, 0x20000007, null, ref z);
      var sb = new System.Text.StringBuilder((int)z + 1); GetRawInputDeviceInfo(dev, 0x20000007, sb, ref z);
      string k = sb.Length > 0 ? sb.ToString() : "(made by a program, no device)";
      int o = (int)hs; ushort flags = BitConverter.ToUInt16(b, o); ushort buttons = BitConverter.ToUInt16(b, o + 4);
      if (!Seen.ContainsKey(k)) Seen[k] = new int[3];
      Seen[k][0]++; if (buttons != 0) Seen[k][1]++; if ((flags & 1) != 0) Seen[k][2]++;   // MOUSE_MOVE_ABSOLUTE
    }
    base.WndProc(ref m);
  }
}
'@
$spy = New-Object AmRawMice
if (-not $spy.Ok) { Write-Warning 'could not listen to raw mouse input'; return }
# the guns this cabinet knows (tools\Set-GunControls.py -> <manifest>\guns.json), to name them in the report
$names = @{}
$gf = Get-ChildItem -Path ([IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'Fixed' } | ForEach-Object { Join-Path $_.RootDirectory 'ArcadeMaster\manifest\guns.json' }) -ErrorAction SilentlyContinue | Select-Object -First 1
if ($gf) { foreach ($g in @((Get-Content $gf.FullName -Raw | ConvertFrom-Json).guns)) { if ($g.raw_name) { $names[[string]$g.raw_name] = "gun $($g.player) ($($g.kind))" } } }
Write-Host "Listening for $Seconds s - aim and pull the trigger on each gun now ..."
$end = (Get-Date).AddSeconds($Seconds)
while ((Get-Date) -lt $end) { [System.Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 5 }
if (-not $spy.Seen.Count) { Write-Host 'Nothing at all: no mouse or gun sent anything while listening.'; return }
foreach ($k in $spy.Seen.Keys) {
  $c = $spy.Seen[$k]
  $who = if ($names.ContainsKey($k)) { $names[$k] } else { '' }
  Write-Host ('{0,6} reports  {1,4} with buttons  {2,6} absolute  {3}  {4}' -f $c[0], $c[1], $c[2], $who, $k)
}
foreach ($k in $names.Keys) { if (-not $spy.Seen.ContainsKey($k)) { Write-Host "  $($names[$k]) sent nothing: $k" } }
