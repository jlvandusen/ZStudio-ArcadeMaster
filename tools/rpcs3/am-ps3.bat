@echo off
rem ArcadeMaster: starts a PlayStation 3 game in this RPCS3 with the FULL path of its EBOOT.BIN. Sits next to rpcs3.exe
rem (tools/New-DirectLaunchers.py copies it there; ArcadeMaster's own RPCS3 is <ArcadeMaster>\emulators\rpcs3).
rem A PS3 game is a folder (<Game>\PS3_GAME\USRDIR\EBOOT.BIN), and the frontend only lists files, so the PlayStation 3
rem list names its game folders in include.txt and gives this helper the folder (tools/lib/am_folder_games.py).
rem The game can be given as:
rem   a folder     am-ps3.bat "R:\ArcadeMaster\library\roms\ps3\Dante's Inferno (USA)"  -> <folder>\PS3_GAME\USRDIR\EBOOT.BIN
rem                (or <folder>\USRDIR\EBOOT.BIN; a "<Game>.ps3" folder is found from "<Game>" too)
rem   a name       am-ps3.bat "Dante's Inferno (USA)"  -> <ArcadeMaster>\library\roms\ps3\<name>
rem   a file       am-ps3.bat "...\EBOOT.BIN" (or another file RPCS3 opens)  -> as it is
rem RPCS3's command line (RPCS3/rpcs3, rpcs3/rpcs3.cpp): --no-gui = no main window, the game only; --fullscreen = full
rem screen (only together with --no-gui); the first plain argument is the game to boot.
rem AM_PS3_DRYRUN=1: print the command line instead of starting RPCS3 (tests).
setlocal
set "RPCS3=%~dp0"
set "EBOOT="
set "DIR="
if "%~1"=="" goto start
set "ATTR=%~a1"
if not defined ATTR goto nofile
if /i "%ATTR:~0,1%"=="d" (set "DIR=%~f1") else (set "EBOOT=%~f1")
goto folder

:nofile
if exist "%~f1.ps3\*" set "DIR=%~f1.ps3"
if defined DIR goto folder
rem a name: ArcadeMaster's game library, two folders above emulators\rpcs3
for %%r in ("%RPCS3%..\..\library\roms\ps3") do (
  if exist "%%~fr\%~1\*" set "DIR=%%~fr\%~1"
  if exist "%%~fr\%~1.ps3\*" set "DIR=%%~fr\%~1.ps3"
)

:folder
if defined EBOOT goto start
if not defined DIR goto start
if exist "%DIR%\PS3_GAME\USRDIR\EBOOT.BIN" (set "EBOOT=%DIR%\PS3_GAME\USRDIR\EBOOT.BIN") else if exist "%DIR%\USRDIR\EBOOT.BIN" (set "EBOOT=%DIR%\USRDIR\EBOOT.BIN")

:start
if not defined EBOOT (
  echo no PlayStation 3 game found for "%~1": a folder with PS3_GAME\USRDIR\EBOOT.BIN, its name, or the EBOOT.BIN itself
  exit /b 1
)
if defined AM_PS3_DRYRUN (
  echo "%RPCS3%rpcs3.exe" --no-gui --fullscreen "%EBOOT%"
  exit /b 0
)
cd /d "%RPCS3%"
start "" /wait "%RPCS3%rpcs3.exe" --no-gui --fullscreen "%EBOOT%"
