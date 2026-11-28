@echo off
setlocal
chcp 65001 >nul
title Pasteleria 2.0 - Sala VR por internet
cd /d "%~dp0"
echo.
echo  PASTELERIA 2.0 · SALA VR PARA INVITADOS POR INTERNET
echo  ----------------------------------------------------
echo  1. Se abre la puerta de la sala en este PC (otra ventana: ahi sale tu CLAVE DE ORGANIZADOR).
echo  2. Aqui aparecera una direccion https://....trycloudflare.com : es el enlace publico.
echo  3. Abre esa direccion + /vr en tu navegador o en las gafas, pulsa "Soy el organizador",
echo     escribe la clave y "Crear sala". Pasa a tus invitados el enlace que te muestra.
echo  El enlace funciona mientras estas dos ventanas sigan abiertas. Por internet no se ofrece
echo  el profesor virtual ni nada que no sea ver la experiencia y entrar en la sala.
echo.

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

set "TUNNEL=%~dp0creador_fichas\tools\cloudflared.exe"
if not exist "%TUNNEL%" (
  echo Falta creador_fichas\tools\cloudflared.exe
  pause
  exit /b 1
)

rem --- Servidor de Pasteleria 2.0, si no esta activo ---
powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8765)).Close(); exit 0 } catch { exit 1 }"
if errorlevel 1 (
  echo Arrancando el servidor de Pastelería 2.0...
  start "Pasteleria 2.0 - SERVIDOR (no cierres esta ventana)" /min cmd /c "%~dp0creador_fichas\INICIAR_CREADOR.cmd"
  powershell -NoProfile -Command "$t=0; while($t -lt 30){ try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8765)).Close(); break } catch { Start-Sleep 1; $t++ } }"
)

rem --- Puerta HTTPS con las salas, en su propia ventana (si ya estaba abierta, esta se cierra sola) ---
powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8443)).Close(); exit 0 } catch { exit 1 }"
if errorlevel 1 (
  start "Pasteleria 2.0 - PUERTA VR Y SALAS (no cierres esta ventana)" "%PYTHON_EXE%" -B "%~dp0creador_fichas\vr\servidor_red.py"
  powershell -NoProfile -Command "$t=0; while($t -lt 15){ try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8443)).Close(); break } catch { Start-Sleep 1; $t++ } }"
)

rem --- Tunel publico de Cloudflare hacia la puerta (certificado propio: se acepta solo en el tramo local) ---
"%TUNNEL%" tunnel --no-autoupdate --no-tls-verify --url https://127.0.0.1:8443
pause
