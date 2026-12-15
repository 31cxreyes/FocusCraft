@echo off
setlocal
cd /d "%~dp0"

set "RAIZ=%~dp0"
set "RAIZ=%RAIZ:~0,-1%"

echo ==========================================================
echo   FocusCraft - Create 1.20.1   (Forge 47.4.28)
echo   servidor dedicado en este equipo
echo ==========================================================
echo.

if not exist "Servidor\libraries\net\minecraftforge\forge\1.20.1-47.4.28\win_args.txt" (
  echo No encuentro la carpeta Servidor completa.
  echo Descomprimi el zip entero, no solo algunos archivos.
  pause
  exit /b 1
)

echo [1/3] revisando que no haya otro servidor prendido...
set "OTRO="
for /f "usebackq delims=" %%p in (`powershell -NoProfile -Command "$r=$env:RAIZ; $x=Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'java.exe' -and $_.CommandLine -like ('*'+$r+'*') } | Select-Object -First 1; if ($x) { $x.ProcessId }"`) do set "OTRO=%%p"
if not "%OTRO%"=="" (
  echo Ya hay un servidor prendido con pid %OTRO%.
  echo Si no ves su ventana, corre APAGAR.bat y volve a intentar.
  pause
  exit /b 1
)

echo [2/3] tunel playit...
tasklist /FI "IMAGENAME eq playitd.exe" 2>nul | find /I "playitd.exe" >nul
if errorlevel 1 (
  start "playit" /min "%~dp0playit\playitd.exe" --secret-path "%~dp0playit\playit.toml" --log-path "%~dp0playit\daemon.log"
  echo       playitd arrancado
) else (
  echo       playitd ya estaba prendido
)

echo [3/3] servidor (la primera vez tarda unos 40 s)...
echo.
echo   direccion para tus amigos: cried-opening.tun.ply.gg
echo   para apagarlo bien: escribi stop en esta ventana y Enter
echo.
cd /d "%~dp0Servidor"
"%~dp0java\bin\java.exe" @user_jvm_args.txt @libraries\net\minecraftforge\forge\1.20.1-47.4.28\win_args.txt nogui

echo.
echo Servidor apagado. El mundo quedo guardado.
echo El tunel puede seguir prendido; APAGAR.bat lo cierra.
pause
