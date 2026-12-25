@echo off
setlocal
cd /d "%~dp0.."

rem Arma el instalador NSIS de Vespera para jugadores.
rem Requisitos en esta PC Windows:
rem   Python 3.12+ (solo para empaquetar; el jugador no lo necesita)
rem   Rust + Visual Studio Build Tools
rem   Node.js (CLI de Tauri)
rem
rem Uso:
rem   herramientas\construir-instalador.bat

echo [1/4] Empaquetando el backend sin Python para el jugador...
python -m pip install --upgrade pyinstaller
if errorlevel 1 goto :fallo
python -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller vespera-backend.spec
if errorlevel 1 goto :fallo
if not exist "dist\vespera-backend.exe" (
  echo No se genero dist\vespera-backend.exe
  goto :fallo
)

if exist "cliente_ms.txt" (
  copy /Y "cliente_ms.txt" "dist\cliente_ms.txt" >nul
) else (
  copy /Y "cliente_ms.example.txt" "dist\cliente_ms.txt" >nul
)

echo [2/4] Preparando la ventana Tauri...
cd escritorio
if not exist "node_modules\@tauri-apps\cli" (
  call npm install
  if errorlevel 1 goto :fallo
)

echo [3/4] Compilando Vespera.exe y el instalador NSIS...
call npx tauri build --config tauri.instalador.conf.json
if errorlevel 1 goto :fallo
cd ..

echo [4/4] Copiando artefactos a dist\
if not exist dist mkdir dist
if exist "escritorio\target\release\Vespera.exe" copy /Y "escritorio\target\release\Vespera.exe" "dist\Vespera.exe" >nul
if exist "escritorio\target\release\vespera-escritorio.exe" copy /Y "escritorio\target\release\vespera-escritorio.exe" "dist\vespera-escritorio.exe" >nul
if exist "escritorio\target\release\vespera-backend.exe" copy /Y "escritorio\target\release\vespera-backend.exe" "dist\vespera-backend.exe" >nul
for %%F in ("escritorio\target\release\bundle\nsis\*.exe") do (
  copy /Y "%%F" "dist\" >nul
  echo Instalador: dist\%%~nxF
)

echo.
echo Listo. El jugador instala el .exe de dist\ y no necesita Python.
echo Los datos quedan en %%APPDATA%%\Vespera
goto :fin

:fallo
echo.
echo La construccion fallo. Revisa el error de arriba.
exit /b 1

:fin
endlocal
