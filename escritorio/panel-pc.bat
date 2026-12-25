@echo off
setlocal
cd /d "%~dp0"

rem Panel chico del servidor con ventana Tauri (WebView2).
rem El backend Python lo arranca y lo apaga el propio ejecutable.

set "EXE=%~dp0target\release\Vespera.exe"
if not exist "%EXE%" set "EXE=%~dp0target\debug\Vespera.exe"
if not exist "%EXE%" set "EXE=%~dp0target\release\focuscraft-escritorio.exe"
if not exist "%EXE%" set "EXE=%~dp0target\debug\focuscraft-escritorio.exe"
if not exist "%EXE%" set "EXE=%~dp0..\Vespera.exe"
if not exist "%EXE%" set "EXE=%~dp0..\FocusCraft.exe"

if not exist "%EXE%" (
  echo Falta Vespera.exe o compilar la ventana Tauri.
  echo Si tienes el zip, ejecuta Vespera.exe o INICIAR.bat de la raiz.
  pause
  exit /b 1
)

start "" "%EXE%" --panel
