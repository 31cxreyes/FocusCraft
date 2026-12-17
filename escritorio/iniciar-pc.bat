@echo off
setlocal
cd /d "%~dp0"

rem Launcher de PC con ventana Tauri (WebView2).
rem El backend Python lo arranca y lo apaga el propio ejecutable.

set "EXE=%~dp0target\release\focuscraft-escritorio.exe"
if not exist "%EXE%" set "EXE=%~dp0target\debug\focuscraft-escritorio.exe"

if not exist "%EXE%" (
  echo Falta compilar la ventana Tauri.
  echo Ejecuta compilar.bat una vez.
  pause
  exit /b 1
)

start "" "%EXE%"
