@echo off
setlocal
title Pasteleria 2.0
rem Arranca el servidor si no esta activo y abre el catalogo en el navegador.
powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8765)).Close(); exit 0 } catch { exit 1 }"
if errorlevel 1 (
    start "Pasteleria 2.0 - SERVIDOR (no cierres esta ventana)" /min cmd /c "%~dp0creador_fichas\INICIAR_CREADOR.cmd"
    powershell -NoProfile -Command "$t=0; while($t -lt 30){ try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8765)).Close(); break } catch { Start-Sleep 1; $t++ } }"
)
start "" "http://127.0.0.1:8765/catalogo"
