"""Finds ffmpeg.exe the same way in every tool - the Python twin of tools/lib/AmFFmpeg.ps1 (Find-AmFFmpeg).

Order: PATH; winget's Links folder; winget's package folder (Gyan.FFmpeg, newest build first); C:\\Program Files\\
ffmpeg\\bin; <install root>\\_tools\\ffmpeg (and its bin\\). A release install that had ffmpeg just put in by winget has
no PATH entry for it until the next logon (the Surface's portability audit, 2026-11-29).

    from am_ffmpeg import find_ffmpeg
    ff = find_ffmpeg(root)   # full path or None
"""
import glob
import os
import shutil


def find_ffmpeg(root=None):
    hit = shutil.which("ffmpeg")
    if hit:
        return hit
    la = os.environ.get("LOCALAPPDATA", "")
    cands = [os.path.join(la, "Microsoft", "WinGet", "Links", "ffmpeg.exe")]
    pk = glob.glob(os.path.join(la, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "*", "bin", "ffmpeg.exe"))
    cands += sorted(pk, key=lambda p: os.path.getmtime(p), reverse=True)
    cands.append(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "ffmpeg", "bin", "ffmpeg.exe"))
    for r in [x for x in (root,) if x]:
        cands += [os.path.join(r, "_tools", "ffmpeg", "ffmpeg.exe"), os.path.join(r, "_tools", "ffmpeg", "bin", "ffmpeg.exe")]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None
