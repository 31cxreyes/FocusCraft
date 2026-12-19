@echo off
setlocal
cd /d "%~dp0"

rem Arranca FocusCraft desde la carpeta extraida del zip.
rem El ejecutable vive en la raiz, junto a este bat.

if exist "%~dp0FocusCraft.exe" (
  start "" "%~dp0FocusCraft.exe" %*
  exit /b 0
)

call "%~dp0escritorio\iniciar-pc.bat" %*
