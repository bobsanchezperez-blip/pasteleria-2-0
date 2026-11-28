@echo off
setlocal
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" set "PY=python.exe"
start "Bobmoulds privado" /min "%PY%" -B "%~dp0servidor_codex.py"
timeout /t 1 /nobreak >nul
echo Portal protegido: http://127.0.0.1:8766/
echo La clave inicial se guarda localmente en private\ADMIN_INICIAL.txt y se elimina tras el primer acceso.
"%PY%" -B "%~dp0portal_compartido.py"
pause
