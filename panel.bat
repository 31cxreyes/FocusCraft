@echo off
setlocal
cd /d "%~dp0"

rem Panel chico: prender, apagar y mirar el servidor.
rem Busca pythonw (sin consola) y si no, python normal.
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "panel.py"
    exit /b 0
)

where python >nul 2>&1
if %errorlevel%==0 (
    start "" python "panel.py"
    exit /b 0
)

echo No encontre Python en el PATH.
echo Instala Python 3.12 o superior y vuelve a intentar.
pause
exit /b 1
