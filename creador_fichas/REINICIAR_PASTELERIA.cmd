@echo off
rem Reinicia el servidor local (8765) y el portal (8766) sin tocar el tunel: el enlace compartido sigue igual
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8765,8766 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"
timeout /t 2 /nobreak >nul
start "Portal Pasteleria" "%~dp0INICIAR_PORTAL_COMPARTIDO.cmd"
