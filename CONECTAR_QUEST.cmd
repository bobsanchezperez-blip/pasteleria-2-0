@echo off
setlocal
chcp 65001 >nul
title Pasteleria 2.0 - Conectar Oculus Quest
cd /d "%~dp0"
echo.
echo  PASTELERIA 2.0 EN LAS OCULUS QUEST (cable USB)
echo  ------------------------------------------------
echo  1. Gafas encendidas, conectadas por USB y con el modo desarrollador activo.
echo  2. Dentro de las gafas, acepta "Permitir depuracion USB" si aparece.
echo.

rem --- Buscar adb ---
set "ADB="
where adb >nul 2>nul && set "ADB=adb"
if not defined ADB if exist "%~dp0creador_fichas\tools\platform-tools\adb.exe" set "ADB=%~dp0creador_fichas\tools\platform-tools\adb.exe"
if not defined ADB if exist "%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe" set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
if not defined ADB (
  echo  No encuentro adb ^(Android Platform Tools^), que es lo que comunica el PC con las gafas.
  choice /c SN /m "  Descargarlo ahora desde Google en la carpeta creador_fichas\tools (unos 7 MB)"
  if errorlevel 2 goto :sin_adb
  powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip' -OutFile '%TEMP%\platform-tools.zip'; Expand-Archive -Force '%TEMP%\platform-tools.zip' '%~dp0creador_fichas\tools'"
  if exist "%~dp0creador_fichas\tools\platform-tools\adb.exe" (set "ADB=%~dp0creador_fichas\tools\platform-tools\adb.exe") else goto :sin_adb
)

rem --- Arrancar el servidor si no esta activo ---
powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8765)).Close(); exit 0 } catch { exit 1 }"
if errorlevel 1 (
  echo  Arrancando el servidor de Pastelería 2.0...
  start "Pasteleria 2.0 - SERVIDOR (no cierres esta ventana)" /min cmd /c "%~dp0creador_fichas\INICIAR_CREADOR.cmd"
  powershell -NoProfile -Command "$t=0; while($t -lt 30){ try { (New-Object Net.Sockets.TcpClient('127.0.0.1',8765)).Close(); break } catch { Start-Sleep 1; $t++ } }"
)

rem --- Puente USB: en las gafas, localhost:8765 es el servidor de este PC ---
"%ADB%" start-server >nul 2>nul
"%ADB%" wait-for-device
"%ADB%" reverse tcp:8765 tcp:8765
if errorlevel 1 (
  echo.
  echo  No se pudo crear el puente. Revisa el cable y acepta la depuracion USB dentro de las gafas.
  pause
  exit /b 1
)
"%ADB%" shell am start -a android.intent.action.VIEW -d "http://localhost:8765/vr" com.oculus.browser >nul 2>nul
echo.
echo  Listo. En las gafas se abre el navegador en:  http://localhost:8765/vr
echo  Si no se abre solo, escribe esa direccion en el navegador de las Quest.
echo  Deja el cable conectado mientras uses la experiencia.
echo.
pause
exit /b 0

:sin_adb
echo.
echo  Sin adb no puedo conectar por cable. Alternativa sin cable:
echo  abre el portal compartido y creador_fichas\PUBLICAR_ENLACE_TEMPORAL.cmd, y en las gafas
echo  entra en el enlace https que aparezca, seguido de /vr
pause
exit /b 1
