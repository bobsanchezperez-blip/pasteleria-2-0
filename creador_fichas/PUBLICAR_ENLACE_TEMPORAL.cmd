@echo off
setlocal
set "TUNNEL=%~dp0tools\cloudflared.exe"
if not exist "%TUNNEL%" (
  echo Falta tools\cloudflared.exe
  pause
  exit /b 1
)
echo El portal protegido debe estar activo en http://127.0.0.1:8766/
echo El enlace HTTPS que aparezca funciona mientras esta ventana siga abierta.
"%TUNNEL%" tunnel --no-autoupdate --url http://127.0.0.1:8766
pause
