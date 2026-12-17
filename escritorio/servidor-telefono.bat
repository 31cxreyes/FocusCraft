@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0.."

rem Backend de FocusCraft para la red local: el telefono entra con la clave
rem que se imprime abajo (o con la que quedo en datos\token-telefono.txt).
rem Si Windows pregunta por el firewall, permitir en redes privadas.

python servidor.py --host 0.0.0.0 --puerto 8765
if errorlevel 1 (
  echo.
  echo No pude iniciar el servidor del telefono.
  pause
  exit /b 1
)
