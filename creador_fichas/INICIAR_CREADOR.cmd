@echo off
setlocal
set "BUNDLED_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%BUNDLED_PY%" (
  set "PYTHON_EXE=%BUNDLED_PY%"
) else (
  where python.exe >nul 2>nul
  if errorlevel 1 (
    echo No se encontro Python 3. Instala Python o usa el runtime de Codex.
    pause
    exit /b 1
  )
  set "PYTHON_EXE=python.exe"
)
echo Abre http://127.0.0.1:8765/ en el navegador de este equipo.
echo Pulsa Ctrl+C para detener el servidor.
"%PYTHON_EXE%" -B "%~dp0servidor_codex.py"
pause
