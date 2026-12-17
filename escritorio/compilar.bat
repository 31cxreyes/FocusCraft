@echo off
setlocal
cd /d "%~dp0"

rem Compila la ventana Tauri en modo release (sin consola).
rem La primera vez descarga crates y tarda unos minutos.
cargo build --release --manifest-path "%~dp0Cargo.toml"
if errorlevel 1 (
  echo.
  echo La compilacion fallo. Revisa el error de arriba.
  pause
  exit /b 1
)

echo.
echo Listo: target\release\focuscraft-escritorio.exe
echo Abrilo con iniciar-pc.bat o panel-pc.bat.
pause
