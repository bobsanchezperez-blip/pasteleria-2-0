@echo off
setlocal
title Pasteleria 2.0 - reiniciar
rem Cierra el servidor de Pasteleria 2.0 (puerto 8765) y lo vuelve a abrir con el codigo actualizado.
echo Cerrando el servidor anterior...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }"
timeout /t 2 /nobreak >nul
call "%~dp0ABRIR_PASTELERIA.cmd"
