@echo off
setlocal
chcp 65001 >nul
title Pasteleria 2.0 - VR por Wi-Fi
cd /d "%~dp0"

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

rem --- Arrancar el servidor de Pasteleria 2.0 si no esta activo ---
powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8765)).Close(); exit 0 } catch { exit 1 }"
if errorlevel 1 (
  echo Arrancando el servidor de Pastelería 2.0...
  start "Pasteleria 2.0 - SERVIDOR (no cierres esta ventana)" /min cmd /c "%~dp0creador_fichas\INICIAR_CREADOR.cmd"
  powershell -NoProfile -Command "$t=0; while($t -lt 30){ try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8765)).Close(); break } catch { Start-Sleep 1; $t++ } }"
)

rem --- Puerta HTTPS de solo lectura para las gafas en la red local ---
"%PYTHON_EXE%" -B "%~dp0creador_fichas\vr\servidor_red.py"
pause
