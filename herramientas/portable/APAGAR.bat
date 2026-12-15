@echo off
setlocal
cd /d "%~dp0"

set "RAIZ=%~dp0"
set "RAIZ=%RAIZ:~0,-1%"

echo Buscando el servidor prendido en esta carpeta...
set "PID="
for /f "usebackq delims=" %%p in (`powershell -NoProfile -Command "$r=$env:RAIZ; $x=Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'java.exe' -and $_.CommandLine -like ('*'+$r+'*') } | Select-Object -First 1; if ($x) { $x.ProcessId }"`) do set "PID=%%p"

if "%PID%"=="" (
  echo No hay ningun servidor prendido desde esta carpeta.
  goto :tunel
)

echo Pidiendo apagado ordenado al pid %PID% ...
"%~dp0java-parada\bin\java.exe" --add-modules jdk.attach -cp "%~dp0parada" Cargador %PID% "%~dp0parada\agente.jar"
if errorlevel 1 (
  echo No pude entregar el agente de parada.
  echo Si el servidor esta en otra ventana, escribi stop ahi.
  pause
  exit /b 1
)

echo Esperando que guarde el mundo...
set "VIVO="
for /l %%i in (1,1,45) do (
  if not defined VIVO (
    tasklist /FI "PID eq %PID%" 2>nul | find "%PID%" >nul
    if errorlevel 1 (
      set "VIVO=no"
    ) else (
      timeout /t 2 >nul
    )
  )
)
if not defined VIVO (
  echo.
  echo El servidor sigue vivo despues de 90 s.
  echo Mira Servidor\logs\latest.log y avisame que dice.
  pause
  exit /b 1
)
echo Servidor apagado y mundo guardado.

:tunel
taskkill /IM playitd.exe /F >nul 2>&1
echo Tunel cerrado.

echo.
echo Listo. Recien ahora podes apagar la PC.
pause
