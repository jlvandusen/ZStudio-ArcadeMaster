@echo off
rem ArcadeMaster: starts a Wii U game in this Cemu with the FULL path of its .rpx (Cemu 2.x reads a relative -g path
rem from the folder it was started in; the old per-game .bat files gave "..\..\collections\..." and 2.0-88 answered
rem "Unable to launch game", 2026-11-28). Sits next to Cemu.exe: the frontend copy's emulators\Cemu, or ArcadeMaster's
rem own Cemu (<ArcadeMaster>\emulators\cemu-am, our fork jlvandusen/Cemu). The game can be given as:
rem   a name       am-wiiu.bat "Donkey Kong Country Tropical Freeze"  -> <Wii U list>\roms\<name>\code\*.rpx
rem   a folder     am-wiiu.bat "F:\...\wiiu\Bayonetta"                -> <folder>\code\*.rpx
rem   a .zip       am-wiiu.bat "F:\...\wiiu\Bayonetta.zip"            -> the unpacked folder of the same name beside it
rem                (a LaunchBox Wii U folder keeps a .zip copy of each game, which Cemu cannot open - 2026-11-29)
rem   a game file  am-wiiu.bat "...\Game.wua" (.wux / .wud / .rpx)    -> as it is
rem Folder or file is told by its attributes ("if exist x.zip\" is true for a file too in cmd).
setlocal
set "CEMU=%~dp0"
set "RPX="
set "ATTR=%~a1"
if not defined ATTR goto byname
if /i "%ATTR:~0,1%"=="d" (set "DIR=%~f1") else if /i "%~x1"==".zip" (set "DIR=%~dpn1") else (set "RPX=%~f1")
if defined RPX goto start
for %%f in ("%DIR%\code\*.rpx") do set "RPX=%%~ff"
goto start

:byname
rem the frontend's Wii U list: beside a frontend copy's Cemu, else in the frontend next to ArcadeMaster's own Cemu
set "ROMS="
for %%r in ("%CEMU%..\..\collections\Nintendo Wii U\roms") do if exist "%%~fr\*" set "ROMS=%%~fr"
if not defined ROMS for /d %%d in ("%CEMU%..\..\frontend\*") do if exist "%%~fd\collections\Nintendo Wii U\roms\*" set "ROMS=%%~fd\collections\Nintendo Wii U\roms"
if defined ROMS for %%f in ("%ROMS%\%~1\code\*.rpx") do set "RPX=%%~ff"

:start
if not defined RPX (
  echo no Wii U game found for "%~1": a folder with code\*.rpx, a .wua / .wux / .wud / .rpx, or a .zip with its unpacked folder beside it
  exit /b 1
)
cd /d "%CEMU%"
rem Player 1 follows what is plugged in right now, for this game (James 2026-12-06: "detect and auto configure ... if
rem its not seen then default to keyboard"): a Wii Remote that answers and a game that takes one -> the Wii Remote +
rem Nunchuk; otherwise the GamePad on the panel + pad. Also undoes a change saved from Cemu's own input window.
rem am-wiiu.cfg (python= tool= manifest=) is written beside this file by tools\New-DirectLaunchers.py.
set "AM_python=" & set "AM_tool=" & set "AM_manifest="
if exist "%CEMU%am-wiiu.cfg" for /f "usebackq tokens=1,* delims==" %%a in ("%CEMU%am-wiiu.cfg") do set "AM_%%a=%%b"
if not defined AM_python goto run
if not exist "%AM_tool%" goto run
"%AM_python%" "%AM_tool%" --cemu "%CEMU%." --manifest "%AM_manifest%" --game "%RPX%" --live > "%CEMU%am-wiiu-controls.log" 2>&1
rem what the tool decided for this game's environment: AM_WIIMOTE_MOUSE=1 when a light gun aims Wii Remote 1 (our Cemu
rem then reads the gun / mouse as the remote's pointer and trigger). Read only after the tool ran, so an old file never
rem switches it on.
set "AM_WIIMOTE_MOUSE="
if exist "%CEMU%am-wiiu.env" for /f "usebackq tokens=1,* delims==" %%a in ("%CEMU%am-wiiu.env") do if /i "%%a"=="AM_WIIMOTE_MOUSE" set "AM_WIIMOTE_MOUSE=%%b"
:run
start "" /wait "%CEMU%Cemu.exe" -f -g "%RPX%"
