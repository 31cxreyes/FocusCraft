@echo off
rem Prende el servidor dedicado solo para probar el launcher en esta PC.
rem Ctrl+C cierra el servidor guardando el mundo. No toca playit.
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Falta Python 3.10 o mas nuevo en el PATH.
  echo Instalalo desde python.org y marca "Add python.exe to PATH".
  pause
  exit /b 1
)

python "%~dp0herramientas\jugar-servidor.py" %*
set "CODIGO=%ERRORLEVEL%"
if not "%CODIGO%"=="0" (
  echo.
  echo El servidor no quedo arriba ^(codigo %CODIGO%^). Revisa el mensaje de arriba.
  pause
)
exit /b %CODIGO%
