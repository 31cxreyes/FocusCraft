@echo off
rem Prende el servidor dedicado y el tunel de playit. Cerrar esta ventana apaga el mundo.
setlocal
cd /d "%~dp0"

tasklist /fi "imagename eq playitd.exe" 2>nul | find /i "playitd.exe" >nul
if errorlevel 1 (
  echo [1/2] agente de playit
  start "" "%~dp0datos\playit\playitd.exe" --secret-path "%LOCALAPPDATA%\playit_gg\playit.toml" --log-path "%~dp0datos\playit\daemon.log"
  timeout /t 4 /nobreak >nul
) else (
  echo [1/2] agente de playit ya estaba
)

echo [2/2] servidor Forge 1.20.1 en el puerto 25565
echo.
cd /d "%~dp0datos\servidor-create"
"%~dp0datos\java\jdk-17\bin\java.exe" @user_jvm_args.txt @libraries\net\minecraftforge\forge\1.20.1-47.4.28\win_args.txt nogui
pause