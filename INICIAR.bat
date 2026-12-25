@echo off
setlocal
cd /d "%~dp0"

rem Arranca Vespera desde la carpeta extraida del zip.
rem El ejecutable vive en la raiz, junto a este bat.

if exist "%~dp0Vespera.exe" (
  start "" "%~dp0Vespera.exe" %*
  exit /b 0
)

if exist "%~dp0FocusCraft.exe" (
  start "" "%~dp0FocusCraft.exe" %*
  exit /b 0
)

call "%~dp0escritorio\iniciar-pc.bat" %*
